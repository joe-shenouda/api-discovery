#!/usr/bin/env python3
"""Repository checks for API Discovery: the APIs.guru OpenAPI directory."""
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build

errors = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        errors.append(msg)


def extract_literal(text, marker):
    start = text.find(marker)
    if start < 0:
        return None
    start += len(marker)
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[start:])
        return obj
    except ValueError:
        return None


def sha(path):
    # Hash canonical LF bytes so Windows and Linux checkouts agree.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    data = json.loads((ROOT / "data" / "apis.json").read_text(encoding="utf-8"))
    insights = json.loads((ROOT / "data" / "spec_insights.json").read_text(encoding="utf-8"))
    snapshot = json.loads((ROOT / "data" / "spec_snapshot.json").read_text(encoding="utf-8"))
    guides = json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    template = (ROOT / "src" / "index.template.html").read_text(encoding="utf-8")

    total = len(data)
    keys = ["key", "name", "desc", "version", "category", "email", "url", "swaggerUrl", "updated"]
    cats = Counter((a.get("category") or "").strip() for a in data)
    ncat = len([c for c in cats if c])
    desc = sum(1 for a in data if (a.get("desc") or "").strip())
    email = sum(1 for a in data if (a.get("email") or "").strip())
    url = sum(1 for a in data if (a.get("url") or "").strip())

    check(build.render_index() == index, "index.html matches src/ + data/ build output")
    check(isinstance(data, list) and total > 0, f"apis.json holds {total:,} entries")
    check(all(list(a.keys()) == keys for a in data), "every entry carries the 9 schema fields in order")
    check(len({a["key"] for a in data}) == total, "API keys are unique")
    check(all(str(a.get("swaggerUrl", "")).startswith("https://") for a in data), "every entry links an HTTPS specification")
    check(all(a.get("name") for a in data), "every entry has a name")
    check(all(not a.get("url") or re.match(r"^https?://", a["url"]) for a in data), "every website URL carries a scheme")
    check(ncat > 0, f"category count is {ncat}")
    check(desc > 0, f"entries with descriptions total {desc:,}")
    check(email > 0, f"entries with contact email total {email}")
    check(url > 0, f"entries with a website URL total {url}")

    # Specification insights and snapshot manifest invariants.
    meta = insights.get("meta", {})
    entries = insights.get("entries", {})
    dataset_sha = sha(ROOT / "data" / "apis.json")
    check(meta.get("schema") == 1 and meta.get("snapshot") == "2026-12-30", "spec_insights.json is schema 1, snapshot 2026-12-30")
    check(meta.get("datasetSha256") == dataset_sha and snapshot.get("datasetSha256") == dataset_sha,
          "insights meta and snapshot manifest pin the current data/apis.json SHA-256")
    check(list(entries.keys()) == [a["key"] for a in data], "spec insights cover every API key in dataset order")
    ok_entries = [v for v in entries.values() if v.get("ok")]
    failed_entries = [(k, v) for k, v in entries.items() if not v.get("ok")]
    check(meta.get("specCount") == total and meta.get("okCount") == len(ok_entries) and meta.get("failedCount") == len(failed_entries),
          "insights counts cover every dataset entry")
    check(meta.get("okCount", 0) + meta.get("failedCount", 0) == total, "parsed plus failed specs equal the dataset total")
    check(all(v.get("v") == a["version"] and v.get("u") == a["swaggerUrl"] for a, (_, v) in zip(data, entries.items())),
          "every insight record pins the API version and specification URL")
    failure_reasons = Counter(v.get("err", "unknown") for _, v in failed_entries)
    check(dict(sorted(failure_reasons.items())) == meta.get("failureReasons") and
          snapshot.get("failureReasons") == meta.get("failureReasons"),
          "failure reasons are recorded explicitly and match the manifest")
    check(all(v.get("err") for _, v in failed_entries), "every failed spec carries an explicit error code")
    bounded_ok = True
    for v in ok_entries:
        if not (isinstance(v.get("e"), int) and v.get("e") >= 0 and isinstance(v.get("o"), int) and v.get("o") >= 0):
            bounded_ok = False
        if not isinstance(v.get("auth"), list) or len(v["auth"]) > 6 or not isinstance(v.get("tags"), list) or len(v["tags"]) > 6:
            bounded_ok = False
        if any(len(str(x)) > 32 for x in v.get("tags", [])) or len(str(v.get("srv", ""))) > 120 or len(str(v.get("lic", ""))) > 80:
            bounded_ok = False
        if not re.fullmatch(r"[0-9a-f]{16}", str(v.get("sha", ""))):
            bounded_ok = False
    check(bounded_ok, "parsed insight fields are bounded and well typed")
    digest = hashlib.sha256()
    raw_total = 0
    for key, item in entries.items():
        if item.get("ok"):
            digest.update(("%s|%s|%s|%s\n" % (key, item.get("v", ""), item.get("u", ""), item.get("sha", ""))).encode("utf-8"))
            raw_total += int(item.get("b") or 0)
        else:
            digest.update(("%s|%s|%s|ERR:%s\n" % (key, item.get("v", ""), item.get("u", ""), item.get("err", "unknown"))).encode("utf-8"))
    check(digest.hexdigest() == meta.get("specDigest") == snapshot.get("specDigest"), "spec digest recomputes from the committed insights")
    check(raw_total == meta.get("totalRawBytes") == snapshot.get("totalRawBytes"), "total processed spec bytes recompute from the insights")
    check(snapshot.get("schema") == 1 and snapshot.get("snapshot") == "2026-12-30" and
          snapshot.get("specCount") == total and snapshot.get("okCount") == meta.get("okCount") and
          snapshot.get("failedCount") == meta.get("failedCount"),
          "spec_snapshot.json manifest agrees with insights counts and date")
    check("enrich_specs.py --check" in snapshot.get("method", "") or "raw specs are cached" in snapshot.get("method", ""),
          "snapshot manifest documents the cache and method")

    # Editorial outputs.
    check(guides.get("schema") == 1 and guides.get("snapshot") == "2026-12-30", "guides.json is schema 1, snapshot 2026-12-30")
    gf = guides.get("generatedFrom", {})
    check(gf.get("datasetSha256") == dataset_sha and gf.get("insightsSha256") == sha(ROOT / "data" / "spec_insights.json") and
          gf.get("snapshotSha256") == sha(ROOT / "data" / "spec_snapshot.json"),
          "guides.json input hashes match the current dataset, insights and snapshot manifest")
    collections = guides.get("collections", [])
    check(len(collections) == 10, f"guides.json carries 10 curated collections (got {len(collections)})")
    all_keys = {a["key"] for a in data}
    check(all(c.get("criteria") and 1 <= c.get("count", 0) <= 12 and len(c.get("apiKeys", [])) == c.get("count") and
              all(k in all_keys for k in c.get("apiKeys", [])) for c in collections),
          "every collection discloses criteria and resolves 1 to 12 API keys")
    guide_cats = guides.get("categories", [])
    check(len(guide_cats) == ncat and {r.get("category") for r in guide_cats} == {c for c in cats if c},
          "category guides cover every dataset category exactly once")
    check(sum(r.get("apiCount", 0) for r in guide_cats) == total and
          sum(r.get("insightsOk", 0) for r in guide_cats) == meta.get("okCount"),
          "category guide totals add up to the dataset and parsed insight counts")
    check(all(r.get("guide") and len(r.get("examples", [])) <= 3 and
              all(e.get("key") in all_keys for e in r.get("examples", [])) for r in guide_cats),
          "every category guide has generated text and up to three valid examples")
    check("Collections" in guides.get("criteria", {}).get("collections", "") or "collection" in guides.get("criteria", {}).get("collections", "").lower(),
          "collection selection criteria are disclosed")

    check(extract_literal(index, "var DATA = ") == data, "embedded DATA equals data/apis.json")
    check(extract_literal(index, "var INSIGHTS = ") == insights, "embedded INSIGHTS equals data/spec_insights.json")
    check(extract_literal(index, "var GUIDES = ") == guides, "embedded GUIDES equals data/guides.json")

    check(index.count("<h1") == 1, "index.html has exactly one <h1>")
    check("{2529" not in index and "2.529" not in index and "2.217" not in index,
          "no stale dotted formatting or literal hero braces")
    needles = [
        '<link rel="canonical" href="https://www.shenouda.nl/api-directory/">',
        f"API Discovery: Browse {total:,} OpenAPIs",
        f"{total:,} machine-readable OpenAPI specifications",
        f"{total:,} OpenAPIs",
        f"{desc:,}",
        f"{email}",
        f"{ncat} categories",
        f'id="search"', f'id="search2"', f'id="catGrid"', f'id="grid"', f'id="modal"', f'id="count"', f'id="sort"',
        f'id="authFilter"', f'id="insightOnly"', f'id="collectionBanner"', f'id="collections"', f'id="collectionList"', f'id="categoryGuides"',
        'role="dialog"', 'aria-modal="true"',
        "G-DYDFW7EL6L", "Also published on shenouda.nl", "All 213 projects",
    ]
    for needle in needles:
        check(needle in index, "index.html contains " + needle)
    check("@@DATA@@" not in index and "@@STYLES@@" not in index and "@@SCRIPT@@" not in index,
          "no template placeholders left")
    check("\u2014" not in index and "\u2013" not in index, "no em/en dash characters in the built page")

    # static category cards must agree with the dataset
    m_all = re.search(r'cat-card-all[^>]*>.*?<div class="cat-card-count">([\d,]+)</div>', template, re.S)
    check(bool(m_all) and m_all.group(1) == format(total, ","), "All APIs card shows the current total")
    cards_ok = True
    for cat, n in cats.items():
        if not cat:
            continue
        card = re.search(r'<div class="cat-card" data-cat="' + re.escape(cat) + r'">.*?<div class="cat-card-count">([\d,]+)</div>', template, re.S)
        if not card or card.group(1) != format(n, ","):
            cards_ok = False
            errors.append(f"category card mismatch for {cat}: expected {n:,}")
    check(cards_ok, "every category card shows its current data count")

    for required_file in ["data/spec_snapshot.json", "docs/CATEGORY-GUIDES.md", "docs/CHANGES-2026-12-30.md",
                          "docs/REFRESH-CHECKLIST.md", "scripts/enrich_specs.py", "scripts/editorial.py", "scripts/make_change_report.py"]:
        check((ROOT / required_file).exists(), required_file + " exists")
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "editorial.py"), "--check"],
                          cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    check(proc.returncode == 0, "scripts/editorial.py --check exits 0")
    if proc.returncode != 0:
        print(proc.stdout[-500:])
        print(proc.stderr[-300:])

    print(f"apis={total} categories={ncat} described={desc} contacts={email} urls={url} specs_ok={meta.get('okCount')} specs_failed={meta.get('failedCount')} collections={len(collections)}")
    print("ERRORS:", len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
