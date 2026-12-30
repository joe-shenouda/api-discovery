#!/usr/bin/env python3
"""Refresh the APIs.guru snapshot and derived static counts.

Default mode is a read-only drift check against https://api.apis.guru/v2/list.json.
With --write, data/apis.json, src/index.template.html, README.md and index.html
are regenerated from the upstream list, then scripts/check.py runs.

Selection rule: each API uses its upstream `preferred` version. Text fields are
stripped of HTML, entities are decoded and dash punctuation is normalised to
keep the page free of em/en dashes. Website URLs without a scheme get https://.
Records missing an upstream category keep their previous category; brand-new
records without a category fall back to "Other".
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_URL = "https://api.apis.guru/v2/list.json"
DATA = ROOT / "data" / "apis.json"
TEMPLATE = ROOT / "src" / "index.template.html"
README = ROOT / "README.md"

CATEGORY_LABELS = {
    "analytics": "Analytics", "backend": "Backend", "cloud": "Cloud",
    "collaboration": "Collaboration", "customer_relation": "Customer Relation",
    "developer_tools": "Developer Tools", "ecommerce": "Ecommerce",
    "education": "Education", "email": "Email", "enterprise": "Enterprise",
    "entertainment": "Entertainment", "financial": "Financial", "forms": "Forms",
    "hosting": "Hosting", "iot": "IoT", "location": "Location",
    "machine_learning": "Machine Learning", "marketing": "Marketing",
    "media": "Media", "messaging": "Messaging", "monitoring": "Monitoring",
    "open_data": "Open Data", "payment": "Payment", "search": "Search",
    "security": "Security", "social": "Social", "storage": "Storage",
    "support": "Support", "telecom": "Telecom", "text": "Text",
    "time_management": "Time Management", "tools": "Tools",
    "transport": "Transport", "travel": "Travel",
}


def fetch_upstream(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "User-Agent": "api-discovery-refresh/1.0",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def clean_text(raw: str) -> str:
    s = re.sub(r"<[^>]+>", " ", raw or "")
    s = html.unescape(s).replace("\xa0", " ")
    # Keep authored output free of em/en dashes: spaced dashes become commas,
    # unspaced dashes become plain hyphens (ranges like 2019-2020).
    s = re.sub(r"\s+[\u2014\u2013]\s+", ", ", s)
    s = s.replace("\u2014", "-").replace("\u2013", "-")
    s = re.sub(r",\s*,", ",", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_name(raw: str) -> str:
    s = html.unescape(raw or "")
    s = re.sub(r"\s+[\u2014\u2013]\s+", ", ", s)
    s = s.replace("\u2014", "-").replace("\u2013", "-")
    return re.sub(r"\s+", " ", s).strip()


def normalise_url(raw: str) -> str:
    u = html.unescape((raw or "").strip())
    if u and not re.match(r"^https?://", u):
        u = "https://" + u.lstrip("/")
    return u


def category_for(raw, old_category):
    if isinstance(raw, str):
        values = [raw]
    elif isinstance(raw, list):
        values = raw
    else:
        values = []
    # APIs.guru occasionally encodes a category as a list of single characters
    # (for example ["s","e","c","u","r","i","t","y"]). Join that back first.
    if len(values) > 1 and all(isinstance(v, str) and len(v) == 1 for v in values):
        slug = "".join(values).strip().lower()
    else:
        slug = str(values[0]).strip().lower() if values else ""
    if slug:
        if slug in CATEGORY_LABELS:
            return CATEGORY_LABELS[slug]
        return slug.replace("_", " ").title()
    return old_category or "Other"


def transform(upstream: dict, existing: list) -> list:
    old_by_key = {a["key"]: a for a in existing}
    order = [a["key"] for a in existing if a["key"] in upstream]
    order += sorted(k for k in upstream if k not in old_by_key)
    out = []
    for key in order:
        entry = upstream[key]
        versions = entry.get("versions") or {}
        preferred = entry.get("preferred")
        version_obj = versions.get(preferred) or next(iter(versions.values()), {})
        info = version_obj.get("info") or {}
        contact = info.get("contact") or {}
        old = old_by_key.get(key) or {}
        out.append({
            "key": key,
            "name": clean_name(info.get("title") or "") or key,
            "desc": clean_text(info.get("description") or ""),
            "version": str(info.get("version") or preferred or "").strip(),
            "category": category_for(info.get("x-apisguru-categories"), old.get("category")),
            "email": str(contact.get("email") or "").strip(),
            "url": normalise_url(contact.get("url") or ""),
            "swaggerUrl": str(version_obj.get("swaggerUrl") or "").strip(),
            "updated": str(version_obj.get("updated") or "").strip(),
        })
    return out


def stats(data: list) -> dict:
    counts = Counter((a.get("category") or "").strip() for a in data)
    return {
        "total": len(data),
        "categories": counts,
        "category_count": len([c for c in counts if c]),
        "described": sum(1 for a in data if (a.get("desc") or "").strip()),
        "emails": sum(1 for a in data if (a.get("email") or "").strip()),
        "urls": sum(1 for a in data if (a.get("url") or "").strip()),
        "top": counts.most_common(6),
    }


def fmt(n: int) -> str:
    return format(int(n), ",")


def diff_summary(old: list, new: list) -> list:
    old_by_key = {a["key"]: a for a in old}
    new_by_key = {a["key"]: a for a in new}
    lines = []
    added = sorted(set(new_by_key) - set(old_by_key))
    removed = sorted(set(old_by_key) - set(new_by_key))
    if added:
        lines.append("added keys: %d (%s)" % (len(added), ", ".join(added[:5])))
    if removed:
        lines.append("removed keys: %d (%s)" % (len(removed), ", ".join(removed[:5])))
    fields = ["name", "desc", "version", "category", "email", "url", "swaggerUrl", "updated"]
    for field in fields:
        changed = [k for k in old_by_key if k in new_by_key and old_by_key[k].get(field) != new_by_key[k].get(field)]
        if changed:
            lines.append("changed %s: %d" % (field, len(changed)))
    if not lines:
        lines.append("snapshot is identical")
    return lines


def update_template(doc: str, st: dict) -> str:
    total = st["total"]
    cats = st["categories"]
    ncat = st["category_count"]
    # icons from existing category cards
    icons = {}
    for cat, icon in re.findall(
        r'<div class="cat-card" data-cat="([^"]*)">\s*<div class="cat-card-icon">(.*?)</div>', doc, re.S
    ):
        icons[cat] = icon
    doc = re.sub(r"[\d,]+ OpenAPIs", fmt(total) + " OpenAPIs", doc)
    doc = re.sub(r"directory of [\d,]+ machine-readable", "directory of " + fmt(total) + " machine-readable", doc)
    doc = re.sub(r"Search [\d,]+ machine-readable", "Search " + fmt(total) + " machine-readable", doc)
    doc = re.sub(r"Search through [\d,]+ APIs", "Search through " + fmt(total) + " APIs", doc)
    doc = re.sub(r"Filter through [\d,]+ APIs", "Filter through " + fmt(total) + " APIs", doc)
    doc = re.sub(r'(<span class="count-badge" id="count">)[\d,]+ APIs(</span>)', r'\g<1>' + fmt(total) + r' APIs\g<2>', doc)
    doc = re.sub(r"(Total APIs</h5><p>)[\d,]+( specifications)", r'\g<1>' + fmt(total) + r'\g<2>', doc)
    doc = re.sub(r"(Categories</h5><p>)[\d,]+( distinct groups)", r'\g<1>' + str(ncat) + r'\g<2>', doc)
    cats_sorted = sorted(c for c in cats if c)
    if cats_sorted:
        doc = re.sub(
            r"[\d,]+ categories from [^.]+\. Click a card to filter\.",
            "%d categories from %s to %s. Click a card to filter." % (ncat, cats_sorted[0], cats_sorted[-1]),
            doc,
        )
    def comp(label: str, value: str, cls: str = "") -> None:
        nonlocal doc
        pat = re.compile(r'(<h4>' + re.escape(label) + r'</h4><span class="comp-label">[^<]*</span></div><div class="comp-val' + (' secondary' if cls else '') + r'">)[\d,]+(</div>)')
        doc, n = pat.subn(r'\g<1>' + value + r'\g<2>', doc, count=1)
        if n != 1:
            raise SystemExit("template comp-card not found: " + label)
    comp("APIs in Directory", fmt(total))
    comp("Categories", str(ncat), "secondary")
    comp("With Descriptions", fmt(st["described"]))
    comp("With Contact Info", fmt(st["emails"]), "secondary")
    # rebuild category grid
    all_card = ('<div class="cat-card cat-card-all active" data-cat="">\n'
                '        <div class="cat-card-icon">◆</div>\n'
                '        <div class="cat-card-name">All APIs</div>\n'
                '        <div class="cat-card-count">' + fmt(total) + '</div>\n'
                '      </div>')
    cards = []
    for cat in cats_sorted:
        cards.append('<div class="cat-card" data-cat="' + cat + '">\n'
                     '    <div class="cat-card-icon">' + icons.get(cat, "🔧") + '</div>\n'
                     '    <div class="cat-card-name">' + cat + '</div>\n'
                     '    <div class="cat-card-count">' + fmt(cats[cat]) + '</div>\n'
                     '  </div>')
    new_inner = "\n      " + all_card + "".join(cards)
    pat = re.compile(r'(<div class="cat-grid" id="catGrid">)(.*?)(</div>\s*\n\s*\n\s*<div class="feature-grid">)', re.S)
    doc, n = pat.subn(lambda m: m.group(1) + new_inner + m.group(3), doc, count=1)
    if n != 1:
        raise SystemExit("cat-grid block not found in template")
    return doc


def update_readme(doc: str, st: dict) -> str:
    total = st["total"]
    top = ", ".join("%s %s" % (name, fmt(n)) for name, n in st["top"])
    doc = re.sub(r"Browse and search [\d,]+ machine-readable", "Browse and search " + fmt(total) + " machine-readable", doc)
    rows = [
        (r"\| OpenAPIs listed \| [^|]+ \|", "| OpenAPIs listed | %s |" % fmt(total)),
        (r"\| Categories \| [^|]+ \|", "| Categories | %d |" % st["category_count"]),
        (r"\| Entries with descriptions \| [^|]+ \|", "| Entries with descriptions | %s |" % fmt(st["described"])),
        (r"\| Entries with a contact email \| [^|]+ \|", "| Entries with a contact email | %s |" % fmt(st["emails"])),
        (r"\| Entries with a website URL \| [^|]+ \|", "| Entries with a website URL | %s |" % fmt(st["urls"])),
        (r"\| Largest categories \| [^|]+ \|", "| Largest categories | %s |" % top),
    ]
    for pat, rep in rows:
        doc, n = re.subn(pat, rep, doc, count=1)
        if n != 1:
            raise SystemExit("README snapshot row not found: " + pat)
    doc = re.sub(r"\*\*\d+ category cards\*\*", "**%d category cards**" % st["category_count"], doc)
    doc = re.sub(r"The directory snapshot \([\d,]+ records\)", "The directory snapshot (%s records)" % fmt(total), doc)
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="update data, template, README and index.html")
    ap.add_argument("--input", help="read a local list.json instead of fetching upstream")
    ap.add_argument("--url", default=LIST_URL, help="upstream list.json URL")
    args = ap.parse_args()

    current = json.loads(DATA.read_text(encoding="utf-8"))
    upstream = json.loads(Path(args.input).read_text(encoding="utf-8")) if args.input else fetch_upstream(args.url)
    if not isinstance(upstream, dict) or not upstream:
        raise SystemExit("upstream list is empty or not a JSON object")
    new = transform(upstream, current)
    changes = diff_summary(current, new)
    st = stats(new)
    print("API DISCOVERY REFRESH (" + ("check" if not args.write else "write") + ")")
    print("=" * 64)
    for line in changes:
        print("  " + line)
    print("  total=%d categories=%d described=%d emails=%d urls=%d" % (st["total"], st["category_count"], st["described"], st["emails"], st["urls"]))
    print("  largest: " + ", ".join("%s %s" % (n, fmt(c)) for n, c in st["top"]))
    if not args.write:
        return 0 if new == current else 1

    DATA.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    tpl = TEMPLATE.read_text(encoding="utf-8")
    template = update_template(tpl, st)
    TEMPLATE.write_text(template, encoding="utf-8", newline="\n")
    readme = README.read_text(encoding="utf-8")
    readme = update_readme(readme, st)
    README.write_text(readme, encoding="utf-8", newline="\n")
    sys.path.insert(0, str(ROOT / "scripts"))
    import build
    out = build.render_index()
    (ROOT / "index.html").write_text(out, encoding="utf-8", newline="\n")
    print("  rebuilt index.html (%d bytes)" % len(out))
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check.py")])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
