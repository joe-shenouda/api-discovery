# API Discovery

Browse and search 2,529 machine-readable OpenAPI specifications from APIs.guru in one fast, dependency-free directory.

**Project page:** [www.shenouda.nl/api-discovery](https://www.shenouda.nl/api-discovery/)  
**Live demo:** [www.shenouda.nl/api-directory](https://www.shenouda.nl/api-directory/)

[![CI](https://github.com/joe-shenouda/api-discovery/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/joe-shenouda/api-discovery/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Live demo](https://img.shields.io/badge/Live%20demo-online-2ea44f?style=flat-square)](https://www.shenouda.nl/api-directory/)

![API Discovery hero and category directory of OpenAPI specifications](screenshot.png)

## Snapshot

| Metric | Value |
| --- | --- |
| OpenAPIs listed | 2,529 |
| Categories | 38 |
| Entries with descriptions | 2,218 |
| Entries with a contact email | 685 |
| Entries with a website URL | 971 |
| Largest categories | Cloud 950, Open Data 292, Analytics 284, Developer Tools 150, Ecommerce 114, Financial 87 |

Each record carries `key`, `name`, `desc`, `version`, `category`, `email`, `url`, `swaggerUrl` and `updated`; every entry links to its machine-readable specification on `api.apis.guru`. A separate pinned enrichment snapshot adds bounded specification summaries without changing the 9-field directory schema.

## Features

- **Instant client-side search** across API name, description and key, from the header or directory search box.
- **38 category cards** with live counts plus an All APIs card; click a category to filter the grid.
- **A-Z / Z-A sort**, live result counter and responsive API card grid.
- **Detail modal** showing version, category, contact email, last-updated date, website, the OpenAPI specification link, parsed spec version, operations across documented paths, declared authentication schemes, first server, licence, up to six tags, raw spec size and SHA-256 prefix, plus the category guide summary. A failed spec shows its explicit failure code instead of inferred fields.
- **Spec-aware discovery**: cards show operation counts and declared auth schemes; filter by authentication scheme (including none declared) or parsed specs only; sort by most or fewest operations; search also covers spec tags, server, licence and auth schemes.
- **Curated collections (10)**: each collection card displays its exact selection rule and lets you filter the directory to its API keys, with a clear-collection banner. Rules are deterministic: category match, parsed spec required, operation count descending, name A-Z, cap of 12.
- **Category guides (38)**: generated descriptive statistics per category (API count, described share, parsed coverage, top auth schemes, median and maximum operations, collections that draw from it) with up to three example APIs and a browse-category control.
- **No runtime network calls and no account**: the dataset, insights and guides are embedded in the page as `var DATA`, `var INSIGHTS` and `var GUIDES`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/index.template.html` | Page shell with `@@STYLES@@` and `@@SCRIPT@@` placeholders |
| `src/styles.css` | Stylesheet inlined by the build |
| `src/app.js` | Search, category filter, sort, card rendering and modal code |
| `data/apis.json` | The directory snapshot (2,529 records) |
| `data/spec_insights.json` | Bounded per-spec summaries with explicit failure records (2,528 parsed, 1 too_large) |
| `data/spec_snapshot.json` | Manifest with input hash, snapshot date, counts, method and spec digest |
| `data/guides.json` | Generated curated collections and category guides with selection criteria and input hashes |
| `scripts/build.py` | Assembles `index.html` from `src/` and `data/` |
| `scripts/enrich_specs.py` | Deterministic cached spec fetch, bounded field extraction and manifest writer; `--check` verifies cached outputs |
| `scripts/editorial.py` | Deterministic collections/category guides JSON and Markdown generator; `--check` verifies outputs |
| `scripts/make_change_report.py` | Two-snapshot change report generator with input hashes |
| `scripts/check.py` | Build comparison, dataset/insight/guide invariants and HTML checks |
| `scripts/refresh.py` | Upstream drift check and full snapshot refresh |
| `scripts/link_check.py` | Owned and source URL checker used by the monthly link-check workflow |
| `docs/CATEGORY-GUIDES.md` | Generated collections, criteria disclosure and category guide tables |
| `docs/CHANGES-2026-12-30.md` | What-changed report between the initial release snapshot and the 30 December year-end snapshot |
| `docs/REFRESH-CHECKLIST.md` | Checklist for the next snapshot refresh |

## Build and test

```bash
python scripts/build.py   # writes index.html
python scripts/check.py   # must exit 0
node --check src/app.js   # syntax check
python scripts/refresh.py # read-only drift check against APIs.guru
python scripts/enrich_specs.py --cache .cache/specs --check   # requires the local raw spec cache; no network
python scripts/editorial.py --check   # collections, guides and Markdown must match the data
```

GitHub Actions runs the syntax check and `scripts/check.py` on every push and pull request. A separate monthly `Link check` workflow runs `scripts/link_check.py`.

## Data and refreshing

- `data/apis.json` is a snapshot of the [APIs.guru](https://apis.guru/) openapi-directory (CC0-1.0, https://github.com/APIs-guru/openapi-directory), refreshed and verified on 30 December 2026. Specification links point at `https://api.apis.guru/v2/specs/...`.
- `python scripts/refresh.py` compares the snapshot with the live upstream list from `https://api.apis.guru/v2/list.json`; `python scripts/refresh.py --write` fetches the list, picks each API's upstream preferred version, strips HTML and normalises dash punctuation, keeps the previous category when upstream has none, rewrites `data/apis.json`, the static counts and category cards in `src/index.template.html`, the snapshot table in this README and `index.html`, and then runs `scripts/check.py`.
- Website values in `data/apis.json` must include a scheme (`https://`), because the detail modal renders them as links. The refresh normaliser adds `https://` when upstream omits it.
- The directory reflects the snapshot date, not live changes at APIs.guru.
- The monthly `Link check` workflow runs `scripts/link_check.py` against owned URLs, all 2,529 specification URLs and the unique website URLs. Hard 404/410/451 responses fail required checks; bot blocks, rate limits and timeouts are recorded as blocked or unverified, never as dead.

## Specification enrichment

On 30 December 2026 all 2,529 specification URLs were fetched from the APIs.guru snapshot with 8 workers, 2 retries, a 30 second timeout, gzip support, a 64 MiB raw response cap and a cache outside git. Results: 2,528 specs parsed and 1 explicit failure (`microsoft.com:graph-beta`, `too_large`). The 2,528 parsed specs contain 636,424,629 raw bytes in total; raw specs are cached outside the repository and never committed. `scripts/enrich_specs.py` extracts only bounded fields: spec version, path count, operation count, up to six declared auth schemes, first server (120 characters), licence (80 characters), up to six tags (32 characters each), raw size and a 16-character raw SHA-256 prefix. `data/spec_snapshot.json` records the snapshot date, dataset SHA-256, counts, failure reasons, method and a digest over key, version, URL and spec hash. `scripts/check.py` fails when any key is missing, when version or URL drift exists, when the digest does not recompute, or when the manifest date differs.

## Editorial depth

`scripts/editorial.py` generates 10 curated collections and a guide for all 38 categories from the directory and parsed spec insights. Both `data/guides.json` and `docs/CATEGORY-GUIDES.md` disclose the selection rules: collections take category matches with a parsed spec, rank by operation count descending then name A-Z and cap at 12; category guides are descriptive statistics over the whole category with up to three examples chosen by the same ranking. The generator records SHA-256 hashes of `data/apis.json`, `data/spec_insights.json` and `data/spec_snapshot.json`, and `--check` fails when the committed JSON or Markdown is stale.

## Year-end snapshot

The 30 December 2026 year-end snapshot combines the refreshed 2,529-API directory snapshot with spec enrichment, curated collections, category guides and a two-snapshot change report in `docs/CHANGES-2026-12-30.md` (initial release `abd842f` versus the year-end snapshot, with both full SHA-256 hashes). No 2027 data is claimed. Follow `docs/REFRESH-CHECKLIST.md` for the next real refresh.

## License

MIT for the application code (see [LICENSE](LICENSE)); directory data is from APIs.guru's openapi-directory under CC0-1.0. Built by [Joseph Shenouda](https://www.shenouda.nl/).
