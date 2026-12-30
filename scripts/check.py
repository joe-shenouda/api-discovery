#!/usr/bin/env python3
"""Repository checks for API Discovery: the APIs.guru OpenAPI directory."""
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

    m = re.search(r"var DATA = (\[.*?\]);\n", index, re.S)
    check(bool(m), "embedded DATA literal present in index.html")
    if m:
        embedded = json.loads(m.group(1))
        check(embedded == data, "embedded DATA equals data/apis.json")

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
        f'id="search"', f'id="catGrid"', f'id="grid"', f'id="modal"', f'id="count"', f'id="sort"',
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

    print(f"apis={total} categories={ncat} described={desc} contacts={email} urls={url}")
    print("ERRORS:", len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
