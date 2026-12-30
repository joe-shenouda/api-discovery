#!/usr/bin/env python3
"""Assemble index.html from src/ and data/apis.json (Python standard library only)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def data_literal(dataset) -> str:
    # Compact JSON with HTML-significant angle brackets escaped, matching the deployed page.
    return (
        json.dumps(dataset, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


def render_index() -> str:
    template = (ROOT / "src" / "index.template.html").read_text(encoding="utf-8")
    styles = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
    app_js = (ROOT / "src" / "app.js").read_text(encoding="utf-8")
    dataset = json.loads((ROOT / "data" / "apis.json").read_text(encoding="utf-8"))
    insights = json.loads((ROOT / "data" / "spec_insights.json").read_text(encoding="utf-8"))
    guides = json.loads((ROOT / "data" / "guides.json").read_text(encoding="utf-8"))
    script = ("\nvar DATA = " + data_literal(dataset) + ";\nvar INSIGHTS = " + data_literal(insights) +
              ";\nvar GUIDES = " + data_literal(guides) + ";\n" + app_js)
    out = template.replace("@@STYLES@@", styles).replace("@@SCRIPT@@", script)
    if "@@STYLES@@" in out or "@@SCRIPT@@" in out:
        raise SystemExit("placeholder left in output")
    return out


def main() -> None:
    out = ROOT / "index.html"
    out.write_text(render_index(), encoding="utf-8", newline="\n")
    print("built", out.name, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
