# API Discovery refresh checklist

Use this checklist for the next snapshot refresh. The current live snapshot is dated 30 December 2026 and contains 2,529 APIs, 2,528 parsed specification summaries and 1 explicit `too_large` failure record (`microsoft.com:graph-beta`). Raw specifications are never committed.

## 1. Refresh the directory snapshot

1. Run `python scripts/refresh.py` for a read-only drift check against `https://api.apis.guru/v2/list.json`.
2. If the drift is intended, run `python scripts/refresh.py --write`. Review the changed/added/removed keys and the regenerated counts.
3. Never hand-edit `data/apis.json`.

## 2. Refresh the specification summaries

1. Download the pinned specification set into the local cache outside git: `python scripts/enrich_specs.py --cache .cache/specs --refresh --workers 8`.
2. Run `python scripts/enrich_specs.py --cache .cache/specs --check` to confirm the committed `data/spec_insights.json` and `data/spec_snapshot.json` match the cache byte for byte.
3. Inspect every failure record. HTTP failures, timeouts and size-cap failures stay explicit in `meta.failureReasons` and in the per-key entry; never silently drop a spec or replace a failure with guessed fields.
4. Update the `SNAPSHOT_DATE` constant in `scripts/enrich_specs.py` (and the dated output names used by `scripts/build.py`, `scripts/check.py` and `scripts/editorial.py`) only when starting a new snapshot edition.
5. Do not commit `.cache/` or raw specification files.

## 3. Regenerate editorial outputs and checks

1. Run `python scripts/editorial.py` to rebuild `data/guides.json` and `docs/CATEGORY-GUIDES.md`. Selection criteria must remain disclosed in both the JSON and Markdown.
2. Run `python scripts/build.py`, `python scripts/check.py` and `node --check src/app.js`.
3. Confirm `scripts/check.py` fails when an insight record is missing, stale against `data/apis.json`, or when the guides JSON/Markdown differs from the generator output.
4. Generate a two-snapshot change report with `scripts/make_change_report.py` against the previous committed `data/apis.json` and publish it under `docs/`.
5. Run `python scripts/link_check.py` and review dead, blocked and unverified counts.

## 4. Publish

1. Update `README.md`, the project page, any changed inventory metadata and `screenshot.png`.
2. Deploy atomically with a backup, verify remote SHA-256 and check the live page at desktop and mobile widths through the Cloudflare edge.
3. Confirm the modal shows spec insights (version, operations, paths, auth schemes, server, licence, tags) and that a failed spec shows its explicit failure reason instead of fabricated data.
