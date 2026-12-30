#!/usr/bin/env python3
"""Repository checks for API Discovery — the APIs.guru OpenAPI directory."""
import json
import re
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


def main():
    data = json.loads((ROOT / "data" / "apis.json").read_text(encoding="utf-8"))
    index = (ROOT / "index.html").read_text(encoding="utf-8")

    check(build.render_index() == index, "index.html matches src/ + data/ build output")
    check(isinstance(data, list) and len(data) == 2529, "apis.json holds 2,529 entries")
    keys = ["key", "name", "desc", "version", "category", "email", "url", "swaggerUrl", "updated"]
    check(all(keys == list(a.keys()) or set(keys) == set(a.keys()) for a in data), "every entry carries the 9 schema fields")
    check(len({a["key"] for a in data}) == 2529, "API keys are unique")
    check(all(str(a.get("swaggerUrl", "")).startswith("https://") for a in data), "every entry links an HTTPS specification")
    check(all(a.get("name") for a in data), "every entry has a name")
    cats = Counter(a.get("category", "").strip() for a in data)
    desc = sum(1 for a in data if a.get("desc"))
    email = sum(1 for a in data if a.get("email"))
    url = sum(1 for a in data if a.get("url"))
    check(len(cats) == 38, f"category count is 38 (got {len(cats)})")
    check(desc == 2217, f"entries with descriptions total 2,217 (got {desc})")
    check(email == 685, f"entries with contact email total 685 (got {email})")
    check(url == 970, f"entries with a website URL total 970 (got {url})")

    m = re.search(r"var DATA = (\[.*?\]);\n", index, re.S)
    check(bool(m), "embedded DATA literal present in index.html")
    if m:
        embedded = json.loads(m.group(1))
        check(embedded == data, "embedded DATA equals data/apis.json")

    check(index.count("<h1") == 1, "index.html has exactly one <h1>")
    for needle in [
        '<link rel="canonical" href="https://www.shenouda.nl/api-directory/">',
        "API Discovery — Browse 2529 OpenAPIs",
        "2,529 machine-readable OpenAPI specifications",
        "2.529", "2.217", "685", "38 categories",
        'id="search"', 'id="catGrid"', 'id="grid"', 'id="modal"', 'id="count"', 'id="sort"',
        "G-DYDFW7EL6L", "Also published on shenouda.nl", "All 213 projects",
    ]:
        check(needle in index, "index.html contains " + needle)
    check("@@DATA@@" not in index and "@@STYLES@@" not in index and "@@SCRIPT@@" not in index, "no template placeholders left")

    print(f"apis={len(data)} categories={len(cats)} described={desc} contacts={email} urls={url}")
    print("ERRORS:", len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
