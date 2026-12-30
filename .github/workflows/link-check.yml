#!/usr/bin/env python3
"""Check owned page URLs and API source URLs.

Hard-dead responses (404/410/451) fail the run. Bot protection, rate limits,
timeouts and server errors are reported as blocked/unverified, never as dead.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
DEAD = {404, 410, 451}
BLOCKED = {401, 402, 403, 406, 418, 429, 999}


def fetch(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"})
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as r:
            status = r.status
            final = r.geturl()
            try:
                r.read(512)
            except Exception:
                pass
        return status, final, None
    except urllib.error.HTTPError as e:
        return e.code, e.geturl() if hasattr(e, "geturl") else url, None
    except (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError, OSError) as e:
        return None, url, type(e).__name__ + ": " + str(e)[:160]
    except Exception as e:
        return None, url, type(e).__name__ + ": " + str(e)[:160]


def classify(status, err):
    if err or status is None:
        return "unverified"
    if 200 <= status < 300:
        return "ok"
    if status in DEAD:
        return "dead"
    if status in BLOCKED:
        return "blocked"
    return "unverified"


def check(item):
    kind, url = item
    status, final, err = fetch(url)
    if (err or status in (429, 503)) and kind != "website":
        time.sleep(1.5)
        status, final, err = fetch(url)
    return {"kind": kind, "url": url, "status": status, "final": final, "error": err, "state": classify(status, err)}


def owned_urls():
    template = (ROOT / "src" / "index.template.html").read_text(encoding="utf-8")
    found = set(re.findall(r"https://(?:www\.)?shenouda\.nl[^\s\"'<>)]*", template))
    found |= {
        "https://www.shenouda.nl/api-directory/",
        "https://www.shenouda.nl/api-discovery/",
        "https://github.com/joe-shenouda/api-discovery",
        "https://joe-shenouda.github.io/api-discovery/",
    }
    return sorted(u.rstrip(".,;") for u in found if u)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", default="link-report.json")
    ap.add_argument("--kinds", default="owned,spec,website", help="comma separated: owned,spec,website")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    kinds = set(k.strip() for k in args.kinds.split(",") if k.strip())
    data = json.loads((ROOT / "data" / "apis.json").read_text(encoding="utf-8"))
    items = []
    if "owned" in kinds:
        items += [("owned", u) for u in owned_urls()]
    if "spec" in kinds:
        items += [("spec", a["swaggerUrl"]) for a in data if a.get("swaggerUrl")]
    if "website" in kinds:
        items += [("website", u) for u in sorted({a["url"] for a in data if a.get("url")})]
    print("checking %d URLs (owned=%d spec=%d website=%d)" % (
        len(items), sum(1 for k,_ in items if k == "owned"), sum(1 for k,_ in items if k == "spec"), sum(1 for k,_ in items if k == "website")))
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(check, it) for it in items]
        for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            results.append(fut.result())
            if i % 500 == 0:
                print("  checked %d/%d" % (i, len(items)), flush=True)
    results.sort(key=lambda r: (r["kind"], r["url"]))
    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "counts": {}, "results": results}
    summary = Counter((r["kind"], r["state"]) for r in results)
    report["counts"] = {"%s_%s" % k: v for k, v in sorted(summary.items())}
    Path(args.output).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("SUMMARY", dict(sorted(summary.items())))
    dead = [r for r in results if r["state"] == "dead"]
    required = [r for r in dead if r["kind"] in ("owned", "spec")]
    for r in dead:
        print("  DEAD [%s] %s HTTP %s" % (r["kind"], r["url"], r["status"]))
    print("dead total=%d required-dead=%d report=%s" % (len(dead), len(required), args.output))
    return 1 if required else 0


if __name__ == "__main__":
    sys.exit(main())
