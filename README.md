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

Each record carries `key`, `name`, `desc`, `version`, `category`, `email`, `url`, `swaggerUrl` and `updated`; every entry links to its machine-readable specification on `api.apis.guru`.

## Features

- **Instant client-side search** across API name, description and key, from the header or directory search box.
- **38 category cards** with live counts plus an All APIs card; click a category to filter the grid.
- **A-Z / Z-A sort**, live result counter and responsive API card grid.
- **Detail modal** showing version, category, contact email, last-updated date, website and the OpenAPI specification link.
- **No runtime network calls and no account**: the dataset is embedded in the page as `var DATA = [...]`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/index.template.html` | Page shell with `@@STYLES@@` and `@@SCRIPT@@` placeholders |
| `src/styles.css` | Stylesheet inlined by the build |
| `src/app.js` | Search, category filter, sort, card rendering and modal code |
| `data/apis.json` | The directory snapshot (2,529 records) |
| `scripts/build.py` | Assembles `index.html` from `src/` and `data/` |
| `scripts/check.py` | Build comparison, dataset invariants and HTML checks |
| `scripts/refresh.py` | Upstream drift check and full snapshot refresh |
| `scripts/link_check.py` | Owned and source URL checker used by the monthly link-check workflow |

## Build and test

```bash
python scripts/build.py   # writes index.html
python scripts/check.py   # must exit 0
node --check src/app.js   # syntax check
python scripts/refresh.py # read-only drift check against APIs.guru
```

GitHub Actions runs the syntax check and `scripts/check.py` on every push and pull request. A separate monthly `Link check` workflow runs `scripts/link_check.py`.

## Data and refreshing

- `data/apis.json` is a snapshot of the [APIs.guru](https://apis.guru/) openapi-directory (CC0-1.0, https://github.com/APIs-guru/openapi-directory), refreshed and verified on 30 December 2026. Specification links point at `https://api.apis.guru/v2/specs/...`.
- `python scripts/refresh.py` compares the snapshot with the live upstream list from `https://api.apis.guru/v2/list.json`; `python scripts/refresh.py --write` fetches the list, picks each API's upstream preferred version, strips HTML and normalises dash punctuation, keeps the previous category when upstream has none, rewrites `data/apis.json`, the static counts and category cards in `src/index.template.html`, the snapshot table in this README and `index.html`, and then runs `scripts/check.py`.
- Website values in `data/apis.json` must include a scheme (`https://`), because the detail modal renders them as links. The refresh normaliser adds `https://` when upstream omits it.
- The directory reflects the snapshot date, not live changes at APIs.guru.
- The monthly `Link check` workflow runs `scripts/link_check.py` against owned URLs, all 2,529 specification URLs and the unique website URLs. Hard 404/410/451 responses fail required checks; bot blocks, rate limits and timeouts are recorded as blocked or unverified, never as dead.

## License

MIT for the application code (see [LICENSE](LICENSE)); directory data is from APIs.guru's openapi-directory under CC0-1.0. Built by [Joseph Shenouda](https://www.shenouda.nl/).
