#!/usr/bin/env python3
"""Generate curated collections, category guides and Markdown documentation.

Reads data/apis.json and data/spec_insights.json. Selection rules are explicit
and deterministic: collections take category matches with a parsed spec
insight, rank by operation count descending then name A-Z, and cap at 12.
Category guides are descriptive statistics over the whole category and show up
to three example APIs chosen by the same operation-count ranking.

Usage:
  python scripts/editorial.py
  python scripts/editorial.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "apis.json"
INSIGHTS = ROOT / "data" / "spec_insights.json"
SNAPSHOT = ROOT / "data" / "spec_snapshot.json"
OUT_JSON = ROOT / "data" / "guides.json"
OUT_MD = ROOT / "docs" / "CATEGORY-GUIDES.md"

COLLECTION_SPECS = [
    {"id": "cloud-essentials", "title": "Cloud essentials", "categories": ["Cloud"],
     "description": "Cloud APIs with the largest documented operation surfaces in the parsed specification snapshot."},
    {"id": "open-data", "title": "Open data explorers", "categories": ["Open Data"],
     "description": "Open data APIs ranked by parsed operation count."},
    {"id": "payments-finance", "title": "Payments and finance", "categories": ["Financial", "Payment"],
     "description": "Financial and payment APIs with the deepest documented operation surfaces."},
    {"id": "developer-tools", "title": "Developer toolchain", "categories": ["Developer Tools"],
     "description": "Developer tooling APIs with the most documented operations."},
    {"id": "security-identity", "title": "Security and identity", "categories": ["Security"],
     "description": "Security APIs with the most documented operations in the parsed snapshot."},
    {"id": "analytics-reporting", "title": "Analytics and reporting", "categories": ["Analytics"],
     "description": "Analytics APIs ranked by parsed operation count."},
    {"id": "commerce-platforms", "title": "Commerce platforms", "categories": ["Ecommerce"],
     "description": "Ecommerce APIs with the deepest documented operation surfaces."},
    {"id": "messaging-email", "title": "Messaging and email", "categories": ["Messaging", "Email"],
     "description": "Messaging and email APIs with the most documented operations."},
    {"id": "maps-travel-transport", "title": "Maps, travel and transport", "categories": ["Location", "Travel", "Transport"],
     "description": "Location, travel and transport APIs ranked by parsed operation count."},
    {"id": "machine-learning", "title": "Machine learning", "categories": ["Machine Learning"],
     "description": "Machine learning APIs in the snapshot ranked by parsed operation count."},
]


def sha(path: Path) -> str:
    # Hash canonical LF bytes so Windows and Linux checkouts agree.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def pct(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 1) if whole else 0.0


def fmt(n: int) -> str:
    return format(int(n), ",")


def auth_label(auth_list: list[str]) -> str:
    return ", ".join(auth_list) if auth_list else "none declared"


def build():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    insights = json.loads(INSIGHTS.read_text(encoding="utf-8"))
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    entries = insights.get("entries", {})
    by_key = {a["key"]: a for a in data}
    by_cat = defaultdict(list)
    for api in data:
        by_cat[api.get("category") or "Uncategorised"].append(api)

    def ok_entry(api: dict) -> dict:
        item = entries.get(api["key"], {})
        return item if item.get("ok") else {}

    def ranked(apis: list[dict]) -> list[dict]:
        return sorted([a for a in apis if ok_entry(a)], key=lambda a: (-int(ok_entry(a).get("o") or 0), a["name"].lower(), a["key"]))

    # Curated collections with an explicit, reproducible rule.
    collections = []
    for spec in COLLECTION_SPECS:
        pool = [a for a in data if (a.get("category") or "Uncategorised") in spec["categories"]]
        selected = ranked(pool)[:12]
        criteria = "Categories in %s; parsed spec insight required; rank by operation count descending, then name A-Z; first 12 kept." % (", ".join(spec["categories"]))
        collections.append({
            "id": spec["id"],
            "title": spec["title"],
            "description": spec["description"],
            "categories": spec["categories"],
            "criteria": criteria,
            "count": len(selected),
            "apiKeys": [a["key"] for a in selected],
            "members": [{
                "key": a["key"],
                "name": a["name"],
                "category": a.get("category") or "",
                "operations": int(ok_entry(a).get("o") or 0),
                "paths": int(ok_entry(a).get("e") or 0),
                "auth": ok_entry(a).get("auth", []),
            } for a in selected],
        })
    collection_ids_by_cat = defaultdict(list)
    for col in collections:
        for cat in col["categories"]:
            collection_ids_by_cat[cat].append(col["id"])

    # Category guides computed from every record in the category.
    category_rows = []
    for cat in sorted(by_cat, key=lambda c: (-len(by_cat[c]), c)):
        apis = by_cat[cat]
        ok = [a for a in apis if ok_entry(a)]
        failed = [a for a in apis if entries.get(a["key"]) and not entries[a["key"]].get("ok")]
        described = sum(1 for a in apis if (a.get("desc") or "").strip())
        auth_counts = Counter()
        no_auth = 0
        for a in ok:
            auth = ok_entry(a).get("auth", [])
            if not auth:
                no_auth += 1
            for scheme in auth:
                auth_counts[scheme] += 1
        top_auth = [{"type": name, "count": count, "sharePct": pct(count, len(ok))}
                    for name, count in sorted(auth_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]
        ops = [int(ok_entry(a).get("o") or 0) for a in ok]
        median_ops = round(statistics.median(ops), 1) if ops else 0
        examples = ranked(apis)[:3]
        example_items = [{
            "key": a["key"], "name": a["name"], "version": a.get("version") or "",
            "operations": int(ok_entry(a).get("o") or 0), "paths": int(ok_entry(a).get("e") or 0),
            "auth": ok_entry(a).get("auth", []), "specVersion": ok_entry(a).get("sv", ""),
            "url": a.get("swaggerUrl") or "",
        } for a in examples]
        if top_auth:
            auth_sentence = "The most frequent declared authentication schemes are " + ", ".join(
                "%s (%d APIs)" % (item["type"], item["count"]) for item in top_auth[:3]
            ) + ("; %d APIs declare none." % no_auth if no_auth else ".")
        else:
            auth_sentence = "No authentication scheme is declared in the parsed specs."
        failure_sentence = (" %d spec%s could not be summarized (%s)." % (
            len(failed), "" if len(failed) == 1 else "s",
            ", ".join(sorted({str(entries[a["key"]].get("err")) for a in failed})))
        ) if failed else ""
        cols = collection_ids_by_cat.get(cat, [])
        summary = ("%s contains %s APIs: %s (%s%%) have a directory description and %s have parsed spec insights.%s %s "
                   "Among parsed specs the median operation count is %s and the maximum is %s.%s %s") % (
            cat, fmt(len(apis)), fmt(described), pct(described, len(apis)), fmt(len(ok)), failure_sentence, auth_sentence,
            fmt(median_ops), fmt(max(ops) if ops else 0),
            (" %d curated collection%s draw from this category." % (len(cols), "" if len(cols) == 1 else "s")) if cols else "",
            "Examples below are the three APIs with the most documented operations.")
        category_rows.append({
            "category": cat,
            "apiCount": len(apis),
            "describedCount": described,
            "describedSharePct": pct(described, len(apis)),
            "insightsOk": len(ok),
            "insightsFailed": len(failed),
            "insightsCoveragePct": pct(len(ok), len(apis)),
            "topAuth": top_auth,
            "noAuthDeclared": no_auth,
            "medianOperations": median_ops,
            "maxOperations": max(ops) if ops else 0,
            "totalOperations": sum(ops),
            "collectionIds": cols,
            "examples": example_items,
            "guide": summary,
        })

    failed_keys = [{"key": k, "error": v.get("err")} for k, v in entries.items() if not v.get("ok")]
    doc = {
        "schema": 1,
        "snapshot": insights.get("meta", {}).get("snapshot") or snapshot.get("snapshot") or "2026-12-30",
        "generatedFrom": {
            "dataset": "data/apis.json",
            "datasetSha256": sha(DATA),
            "insights": "data/spec_insights.json",
            "insightsSha256": sha(INSIGHTS),
            "snapshot": "data/spec_snapshot.json",
            "snapshotSha256": sha(SNAPSHOT),
        },
        "criteria": {
            "collections": "Each collection lists its exact rule. Collections take category matches with a parsed spec insight, rank by operation count descending then name A-Z, and cap at 12 APIs. No manual weighting is applied.",
            "categoryGuides": "Each category guide is computed from every API in the category plus the parsed spec insights: counts, description share, insight coverage, top declared authentication schemes, median and maximum operation counts, and up to three example APIs chosen by operation count then name. Guides are descriptive statistics, not endorsements.",
        },
        "summary": {
            "apis": len(data),
            "categories": len(category_rows),
            "insightsOk": insights.get("meta", {}).get("okCount"),
            "insightsFailed": insights.get("meta", {}).get("failedCount"),
            "failureReasons": insights.get("meta", {}).get("failureReasons", {}),
            "failedSpecs": failed_keys,
            "collections": len(collections),
        },
        "collections": collections,
        "categories": category_rows,
    }

    # Markdown companion.
    lines = []
    lines.append("# API Discovery: curated collections and category guides")
    lines.append("")
    lines.append("Generated by `scripts/editorial.py` from `data/apis.json`, `data/spec_insights.json` and `data/spec_snapshot.json` for the %s snapshot. Run `python scripts/editorial.py --check` to verify the committed output." % doc["snapshot"])
    lines.append("")
    lines.append("## Input provenance")
    lines.append("")
    lines.append("| Input | SHA-256 |")
    lines.append("| --- | --- |")
    lines.append("| `data/apis.json` | `%s` |" % doc["generatedFrom"]["datasetSha256"])
    lines.append("| `data/spec_insights.json` | `%s` |" % doc["generatedFrom"]["insightsSha256"])
    lines.append("| `data/spec_snapshot.json` | `%s` |" % doc["generatedFrom"]["snapshotSha256"])
    lines.append("")
    lines.append("## Selection criteria")
    lines.append("")
    lines.append("- **Collections**: %s" % doc["criteria"]["collections"])
    lines.append("- **Category guides**: %s" % doc["criteria"]["categoryGuides"])
    lines.append("- **Spec coverage**: %s of %s specifications were parsed; %s failed (%s). Failure records are explicit in `data/spec_insights.json` and raw specs are never committed." % (
        fmt(doc["summary"]["insightsOk"] or 0), fmt(doc["summary"]["apis"]), doc["summary"]["insightsFailed"],
        ", ".join("%s: %s" % (item["key"], item["error"]) for item in failed_keys) or "none"))
    lines.append("")
    lines.append("## Curated collections")
    lines.append("")
    for col in collections:
        lines.append("### %s (`%s`)" % (col["title"], col["id"]))
        lines.append("")
        lines.append("%s" % col["description"])
        lines.append("")
        lines.append("Rule: %s" % col["criteria"])
        lines.append("")
        lines.append("| API | Category | Operations | Paths | Authentication |")
        lines.append("| --- | --- | ---: | ---: | --- |")
        for member in col["members"]:
            lines.append("| %s (`%s`) | %s | %s | %s | %s |" % (
                member["name"].replace("|", "\\|"), member["key"], member["category"], fmt(member["operations"]), fmt(member["paths"]), auth_label(member["auth"])))
        lines.append("")
    lines.append("## Category guides")
    lines.append("")
    lines.append("| Category | APIs | Described | Parsed specs | Top auth schemes | Median operations | Max operations | Collections |")
    lines.append("| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |")
    for row in category_rows:
        auth_text = ", ".join("%s (%d)" % (x["type"], x["count"]) for x in row["topAuth"][:3]) or "None declared"
        lines.append("| %s | %s | %s (%s%%) | %s | %s | %s | %s | %s |" % (
            row["category"], fmt(row["apiCount"]), fmt(row["describedCount"]), row["describedSharePct"],
            fmt(row["insightsOk"]), auth_text, fmt(row["medianOperations"]), fmt(row["maxOperations"]),
            ", ".join(row["collectionIds"]) or "none"))
    lines.append("")
    lines.append("### Examples by category")
    lines.append("")
    for row in category_rows:
        ex = "; ".join("%s (%s ops, %s)" % (e["name"], fmt(e["operations"]), auth_label(e["auth"])) for e in row["examples"]) or "none"
        lines.append("- **%s**: %s" % (row["category"], ex))
    lines.append("")
    return doc, "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    doc, md = build()
    js = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        bad = []
        if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != js:
            bad.append("data/guides.json")
        if not OUT_MD.exists() or OUT_MD.read_text(encoding="utf-8") != md:
            bad.append("docs/CATEGORY-GUIDES.md")
        if bad:
            print("OUT OF DATE: " + ", ".join(bad))
            return 1
        print("guides and category documentation match the dataset and insights")
        return 0
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(js, encoding="utf-8", newline="\n")
    OUT_MD.write_text(md, encoding="utf-8", newline="\n")
    print("EDITORIAL: collections=%d categories=%d failed_specs=%d" % (
        len(doc["collections"]), len(doc["categories"]), len(doc["summary"]["failedSpecs"])))
    for col in doc["collections"]:
        print("  %-24s %d members" % (col["id"], col["count"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
