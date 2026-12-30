#!/usr/bin/env python3
"""Fetch and summarise the pinned OpenAPI specifications for API Discovery.

Reads data/apis.json and downloads each entry's swaggerUrl with bounded
concurrency, retries, timeouts and a response size cap. Raw specifications are
cached outside version control (default .cache/specs) and never committed.
Only bounded, deterministic summary fields are written to data/spec_insights.json
and data/spec_snapshot.json.

Usage:
  python scripts/enrich_specs.py --cache .cache/specs
  python scripts/enrich_specs.py --cache .cache/specs --check
  python scripts/enrich_specs.py --refresh

--check never touches the network; it regenerates both output files from the
local cache and exits non-zero when the committed files differ.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "apis.json"
INSIGHTS = ROOT / "data" / "spec_insights.json"
SNAPSHOT = ROOT / "data" / "spec_snapshot.json"
SNAPSHOT_DATE = "2026-12-30"
LIST_URL = "https://api.apis.guru/v2/list.json"
MAX_COMPRESSED = 16 * 1024 * 1024
MAX_RAW = 64 * 1024 * 1024
TIMEOUT = 30
RETRIES = 2
HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
HEADERS = {
    "User-Agent": "api-discovery-enrichment/1.0",
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
}


def sha_file(path: Path) -> str:
    # Hash canonical LF bytes so Windows and Linux checkouts agree.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def clean(value: object, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def cache_paths(cache_dir: Path, url: str) -> tuple[Path, Path]:
    stem = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return cache_dir / (stem + ".json"), cache_dir / (stem + ".err")


def fetch_one(url: str) -> tuple[bytes | None, str | None]:
    last_error = "network_error"
    for attempt in range(RETRIES + 1):
        try:
            safe_url = urllib.parse.quote(url, safe=":/?&=%+,;@!$'()*~[]")
            req = urllib.request.Request(safe_url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
                compressed = response.read(MAX_COMPRESSED + 1)
            if len(compressed) > MAX_COMPRESSED:
                return None, "too_large"
            encoding = ""
            if response.headers.get("Content-Encoding", "").lower() == "gzip" or compressed[:2] == b"\x1f\x8b":
                encoding = "gzip"
            if encoding == "gzip":
                dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
                raw = dec.decompress(compressed, MAX_RAW + 1)
                if len(raw) > MAX_RAW or dec.unconsumed_tail:
                    return None, "too_large"
            else:
                raw = compressed
                if len(raw) > MAX_RAW:
                    return None, "too_large"
            return raw, None
        except urllib.error.HTTPError as exc:
            last_error = "http_%d" % exc.code
            if exc.code in (429, 500, 502, 503, 504) and attempt < RETRIES:
                time.sleep(1.5 * (attempt + 1))
                continue
            return None, last_error
        except Exception as exc:
            last_error = "timeout" if "timed out" in str(exc).lower() else "network_error"
            if attempt < RETRIES:
                time.sleep(1.0 * (attempt + 1))
                continue
    return None, last_error


def load_cached(cache_dir: Path, url: str, allow_fetch: bool, retry_failed: bool = False) -> tuple[bytes | None, str | None]:
    ok_path, err_path = cache_paths(cache_dir, url)
    if ok_path.exists():
        return ok_path.read_bytes(), None
    if err_path.exists() and not (allow_fetch and retry_failed):
        try:
            return None, json.loads(err_path.read_text(encoding="utf-8")).get("err", "cached_error")
        except ValueError:
            return None, "cached_error"
    if not allow_fetch:
        return None, "cache_missing"
    raw, err = fetch_one(url)
    cache_dir.mkdir(parents=True, exist_ok=True)
    if raw is not None:
        if err_path.exists():
            err_path.unlink()
        ok_path.write_bytes(raw)
    else:
        err_path.write_text(json.dumps({"url": url, "err": err}, ensure_ascii=False), encoding="utf-8")
    return raw, err


def auth_types(spec: dict) -> list[str]:
    schemes = {}
    components = spec.get("components")
    if isinstance(components, dict) and isinstance(components.get("securitySchemes"), dict):
        schemes = components["securitySchemes"]
    elif isinstance(spec.get("securityDefinitions"), dict):
        schemes = spec["securityDefinitions"]
    found = set()
    for scheme in schemes.values():
        if not isinstance(scheme, dict):
            continue
        kind = str(scheme.get("type") or "").strip().lower()
        if kind == "apikey":
            found.add("apiKey")
        elif kind == "basic":
            found.add("basic")
        elif kind == "oauth2":
            found.add("oauth2")
        elif kind == "openidconnect":
            found.add("openIdConnect")
        elif kind == "mutualtls":
            found.add("mutualTLS")
        elif kind == "http":
            sub = str(scheme.get("scheme") or "").strip().lower()
            found.add({"basic": "basic", "bearer": "bearer", "digest": "digest"}.get(sub, "http"))
        elif kind:
            found.add(clean(kind, 24))
    return sorted(found)[:6]


def server_url(spec: dict) -> str:
    servers = spec.get("servers")
    if isinstance(servers, list) and servers and isinstance(servers[0], dict):
        return clean(servers[0].get("url"), 120)
    host = clean(spec.get("host"), 120)
    if host:
        schemes = spec.get("schemes")
        scheme = schemes[0] if isinstance(schemes, list) and schemes else "https"
        base = clean(spec.get("basePath"), 80)
        return clean("%s://%s%s" % (clean(scheme, 10), host, base), 120)
    return ""


def summarise(raw: bytes) -> dict:
    try:
        spec = json.loads(raw.decode("utf-8-sig", "replace"))
    except (ValueError, UnicodeError):
        return {"ok": False, "err": "invalid_json"}
    if not isinstance(spec, dict):
        return {"ok": False, "err": "not_object"}
    if "openapi" in spec:
        spec_version = "OpenAPI " + clean(spec.get("openapi"), 16)
    elif "swagger" in spec:
        spec_version = "Swagger " + clean(spec.get("swagger"), 16)
    else:
        spec_version = ""
    paths = spec.get("paths") if isinstance(spec.get("paths"), dict) else {}
    path_count = len(paths)
    operation_count = 0
    tag_names = []
    for tag in (spec.get("tags") or []):
        if isinstance(tag, dict) and tag.get("name"):
            tag_names.append(clean(tag.get("name"), 32))
    op_tags = []
    for item in paths.values():
        if not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if str(method).lower() in HTTP_METHODS and isinstance(operation, dict):
                operation_count += 1
                for tag in (operation.get("tags") or []):
                    if tag:
                        op_tags.append(clean(tag, 32))
    seen = []
    for tag in tag_names + sorted(set(op_tags)):
        if tag and tag not in seen:
            seen.append(tag)
    info = spec.get("info") if isinstance(spec.get("info"), dict) else {}
    license_obj = info.get("license") if isinstance(info.get("license"), dict) else {}
    licence = clean(license_obj.get("identifier") or license_obj.get("name"), 80)
    return {
        "ok": True,
        "sv": clean(spec_version, 32),
        "e": path_count,
        "o": operation_count,
        "auth": auth_types(spec),
        "srv": server_url(spec),
        "lic": licence,
        "tags": seen[:6],
        "sha": hashlib.sha256(raw).hexdigest()[:16],
        "b": len(raw),
    }


def build_outputs(entries: dict, dataset_sha: str) -> tuple[dict, dict]:
    ok_count = sum(1 for item in entries.values() if item.get("ok"))
    failed_count = len(entries) - ok_count
    digest = hashlib.sha256()
    total_raw = 0
    errors = {}
    for key, item in entries.items():
        if item.get("ok"):
            digest.update(("%s|%s|%s|%s\n" % (key, item.get("v", ""), item.get("u", ""), item.get("sha", ""))).encode("utf-8"))
            total_raw += int(item.get("b") or 0)
        else:
            errors[item.get("err", "unknown")] = errors.get(item.get("err", "unknown"), 0) + 1
            digest.update(("%s|%s|%s|ERR:%s\n" % (key, item.get("v", ""), item.get("u", ""), item.get("err", "unknown"))).encode("utf-8"))
    insights = {
        "meta": {
            "schema": 1,
            "snapshot": SNAPSHOT_DATE,
            "source": LIST_URL,
            "dataset": "data/apis.json",
            "datasetSha256": dataset_sha,
            "specCount": len(entries),
            "okCount": ok_count,
            "failedCount": failed_count,
            "failureReasons": dict(sorted(errors.items())),
            "totalRawBytes": total_raw,
            "specDigest": digest.hexdigest(),
        },
        "entries": entries,
    }
    snapshot = {
        "schema": 1,
        "snapshot": SNAPSHOT_DATE,
        "source": LIST_URL,
        "directory": "APIs.guru openapi-directory (CC0-1.0)",
        "dataset": "data/apis.json",
        "datasetSha256": dataset_sha,
        "insights": "data/spec_insights.json",
        "specCount": len(entries),
        "okCount": ok_count,
        "failedCount": failed_count,
        "failureReasons": dict(sorted(errors.items())),
        "totalRawBytes": total_raw,
        "specDigest": digest.hexdigest(),
        "method": "GET each swaggerUrl with 8 workers, 2 retries, 30s timeout, gzip support and 64 MiB raw cap; extract only bounded fields; raw specs are cached outside git and never committed.",
        "fields": ["spec version", "path count", "operation count", "auth types", "first server", "licence", "up to 6 tags", "raw SHA-256 prefix", "raw byte size", "explicit failure code"],
    }
    return insights, snapshot


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=str(ROOT / ".cache" / "specs"), help="local cache directory outside git")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--refresh", action="store_true", help="ignore cached results and fetch again")
    ap.add_argument("--retry-failed", action="store_true", help="retry cached failure records without refetching successes")
    ap.add_argument("--check", action="store_true", help="regenerate from cache and compare with committed outputs; no network")
    args = ap.parse_args()
    cache_dir = Path(args.cache)
    if args.cache.startswith(".") and not Path(args.cache).is_absolute():
        cache_dir = ROOT / args.cache
    data = json.loads(DATA.read_text(encoding="utf-8"))
    dataset_sha = sha_file(DATA)
    if args.refresh:
        for path in cache_dir.glob("*") if cache_dir.exists() else []:
            if path.suffix in (".json", ".err"):
                path.unlink()
    entries = {}
    urls = [(a["key"], a["version"], a["swaggerUrl"]) for a in data]
    done = 0
    lock_ok = True
    if args.check:
        for key, version, url in urls:
            raw, err = load_cached(cache_dir, url, allow_fetch=False)
            item = {"v": version, "u": url}
            if raw is None:
                item.update({"ok": False, "err": err})
            else:
                item.update(summarise(raw))
                if not item.get("ok"):
                    item["v"], item["u"] = version, url
            entries[key] = item
            done += 1
    else:
        def work(row):
            key, version, url = row
            raw, err = load_cached(cache_dir, url, allow_fetch=True, retry_failed=args.retry_failed)
            item = {"v": version, "u": url}
            if raw is None:
                item.update({"ok": False, "err": err})
            else:
                item.update(summarise(raw))
                if not item.get("ok"):
                    item["v"], item["u"] = version, url
            return key, item
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futures = [pool.submit(work, row) for row in urls]
            for fut in concurrent.futures.as_completed(futures):
                key, item = fut.result()
                entries[key] = item
                done += 1
                if done % 250 == 0:
                    ok = sum(1 for x in entries.values() if x.get("ok"))
                    print("fetched %d/%d (ok=%d)" % (done, len(urls), ok), flush=True)
    entries = {a["key"]: entries[a["key"]] for a in data}
    insights, snapshot = build_outputs(entries, dataset_sha)
    ins_text = json.dumps(insights, ensure_ascii=False, separators=(",", ":")) + "\n"
    snap_text = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    print("ENRICH SPECS: total=%d ok=%d failed=%d reasons=%s raw_bytes=%d" % (
        insights["meta"]["specCount"], insights["meta"]["okCount"], insights["meta"]["failedCount"],
        insights["meta"]["failureReasons"], insights["meta"]["totalRawBytes"]))
    if args.check:
        mismatch = []
        if not INSIGHTS.exists() or INSIGHTS.read_text(encoding="utf-8") != ins_text:
            mismatch.append("data/spec_insights.json")
        if not SNAPSHOT.exists() or SNAPSHOT.read_text(encoding="utf-8") != snap_text:
            mismatch.append("data/spec_snapshot.json")
        if mismatch:
            print("OUT OF DATE: " + ", ".join(mismatch))
            return 1
        print("spec insights match the cached source snapshot")
        return 0
    INSIGHTS.write_text(ins_text, encoding="utf-8", newline="\n")
    SNAPSHOT.write_text(snap_text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
