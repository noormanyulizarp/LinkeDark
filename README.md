# LinkeDark — LinkedIn Dark Mode (Glass Edition)

[![CI](https://github.com/noormanyulizarp/LinkeDark/actions/workflows/ci.yml/badge.svg)](https://github.com/noormanyulizarp/LinkeDark/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A custom dark theme for LinkedIn shipped as a Chrome extension (Manifest V3) —
with a **glassmorphism** popup, a global on/off toggle, and a per-subdomain
exclusion list. Zero dependencies, zero network access, zero data collection:
the entire codebase is vanilla JavaScript, HTML, and CSS.

## Key Features

| Feature | Details |
|---|---|
| On/off toggle | Main switch in the popup; takes effect instantly without a reload |
| Exclusion list | Turn the theme off per subdomain (e.g. `recruiting.linkedin.com`) |
| Quick exclude | An "Exclude this site" button while you are browsing LinkedIn |
| No flash (FOUC) | The theme class is installed at `document_start` |
| Persistence | `chrome.storage.sync` — follows your Chrome account (synced across devices) |
| Image safe | Direct color overrides — NOT `filter: invert`, so photos and videos render normally |
| Status badge | The toolbar icon shows `ON` / `OFF` |
| Privacy | Storage permission only; no analytics; 100% local |

## Installation (Load unpacked)

1. Open `chrome://extensions` in Chrome (version 88+).
2. Enable **Developer mode** (top-right toggle).
3. Click **Load unpacked**.
4. Select this repository's root (the folder that contains `manifest.json`).
5. The icon badge shows **ON**; pin the extension to the toolbar for quick access.

## Usage

Everything lives in the popup — no page reload is ever needed:

1. **Turn the theme on/off** — open the popup from the toolbar icon and flip the
   **Dark Mode** switch. The change applies instantly in every open LinkedIn tab,
   the toolbar badge switches between `ON` / `OFF`, and the pill in the popup
   header shows `Active` / `Inactive`.
2. **Exclude the site you are browsing** — while you are on a LinkedIn page (e.g.
   `recruiting.linkedin.com`), the popup shows a **This page** card with the
   hostname. Click **Exclude this site** and that subdomain returns to light
   mode; the button then reads **Enable here** to switch the theme back on.
3. **Add an exclusion manually** — type a hostname (e.g. `learning.linkedin.com`)
   into the input under **Exclusion List** and press **+**. Only `linkedin.com`
   and its subdomains are accepted; anything else shows an error toast.
4. **Remove an exclusion** — click the `×` on a chip; the theme returns to that
   subdomain immediately.

Settings are stored in `chrome.storage.sync`, so they follow your Chrome account
across devices.

## Testing

A five-layer suite (100 checks in total) runs automatically in CI on every push:

| Layer | File | Coverage |
|---|---|---|
| 1. Static | `tests/static.test.py` | MV3 manifest shape, minimal permissions, CSS scoping, syntax, security (no eval/remote code, default CSP, no inline handlers) |
| 2. Unit | `tests/unit/shared.test.js` | Host normalization, exclusion matching, corrupted data |
| 3. Integration | `tests/integration.test.py` | Mock feed/login/jobs (real LinkedIn DOM classes), WCAG contrast, toggle, popup shim |
| 4. Glass audit | `tests/glass.test.py` | Computed styles: backdrop-filter, rgba, blurred orbs, gradients, glow |
| 5. E2E | `tests/e2e.test.py` | The REAL extension in Chromium (Load unpacked), the real `chrome.*` popup, badge via the service worker |

Running locally:

```bash
pip install -r tests/requirements.txt
python -m playwright install chromium
bash tests/run_all.sh
```

The E2E test loads the actual extension via `--load-extension` and maps
`www.linkedin.com` to a local HTTPS server (test certificate + `--host-resolver-rules`),
so theme injection, the popup, and the badge are tested against the genuine
LinkedIn URL without needing a login. Test results (screenshots + JSON) are
written to `tests/artifacts/` (gitignored).

## How It Works

![LinkeDark architecture](docs/diagrams/arch.png)

```
[Popup] --toggle--> chrome.storage.sync {enabled, excluded}
                            |
       storage.onChanged    |    storage.onChanged
                            v
[Content Script] <---- event ----> [Background SW -> badge ON/OFF]
       |
       v  enabled && host not excluded ?
  <html class="ldm-active">   ==>  dark.css is live  ==>  LinkedIn goes dark
```

Every rule in `dark.css` is scoped to the `html.ldm-active` selector; the content
script only adds or removes that class. Setting changes are observed through
`storage.onChanged`, so a toggle takes effect in every open tab without a reload.

Storage schema (`chrome.storage.sync`):

| Key | Type | Default | Meaning |
|---|---|---|---|
| `enabled` | boolean | `true` | Global theme state |
| `excluded` | string[] | `[]` | Excluded hostnames (exact match) |

## Repository Structure

```
LinkeDark/
├── manifest.json          # MV3 config (permissions: storage only)
├── PROMPT.md              # Copy-paste setup prompt for AI coding harnesses
├── dark.css               # The theme — every selector scoped to html.ldm-active
├── shared.js              # Pure helpers (used by 3 contexts + unit tests)
├── content.js             # Adds/removes the theme class per LinkedIn page
├── background.js          # Service worker: seed defaults + ON/OFF badge
├── popup/                 # Glassmorphism popup (html + css + js)
├── icons/                 # icon16/32/48/128.png
├── tests/                 # 5-layer test suite + mock fixtures
│   ├── unit/  mock/  static.test.py  integration.test.py
│   ├── glass.test.py  e2e.test.py  run_all.sh  requirements.txt
├── docs/diagrams/         # Architecture & sequence diagrams
└── .github/workflows/     # CI (GitHub Actions)
```

## Color Palette (Design Tokens)

| Token | Value | Role |
|---|---|---|
| `--ldm-bg` | `#1b1f23` | Page background |
| `--ldm-surface-1` | `#24292f` | Primary cards |
| `--ldm-surface-2` | `#2b3138` | Dropdowns / modals / inputs |
| `--ldm-border` | `#3a424b` | Lines |
| `--ldm-text-1` | `#e8eaed` | Primary text (12.2:1 contrast on cards) |
| `--ldm-text-2` | `#b6bcc4` | Secondary text |
| `--ldm-accent` | `#0a66c2` | LinkedIn brand blue |
| `--ldm-link` | `#7ab5f7` | Links on dark surfaces |

Every primary text/background pair measures ≥ 4.5:1 (WCAG AA) — audited
automatically by the integration layer.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Page stays light | Toggle is OFF, or the host is on the exclusion list | Check the popup; remove the host's chip |
| A new component still looks light | LinkedIn renamed classes in a redesign | Add the new selector to `dark.css` (always prefix it with `html.ldm-active`) |
| Popup doesn't show "This page" | The active tab isn't LinkedIn (normal) | Open a LinkedIn tab first |
| Theme clashes with native dark mode | Both are active at once | Safe to use together; disabling LinkedIn's native dark mode is recommended |

## Compatibility

- **Browsers:** Chrome 88+ (Manifest V3); also works in other modern Chromium-based
  browsers that support MV3.
- **Limitations:** LinkedIn frequently renames internal classes — components not yet
  covered by `dark.css` may look light until it is updated; the badge reflects the
  global toggle (not per-tab state).

## Development

- Run the test suite before and after changing anything: `bash tests/run_all.sh`.
- Onboarding an AI coding assistant? Feed it [`PROMPT.md`](PROMPT.md) — a
  self-contained, copy-paste prompt with the local setup, the verification
  loop, and all project rules.
- Bump `version` in `manifest.json` (semver) and record it in the changelog on every release.
- Changelog v1.0.0 — initial release: class-scoped theme, global toggle, exclusion
  list, quick-exclude, badge, glassmorphism popup, anti-FOUC, and the five-layer
  test suite (100 checks).

## License

[MIT](LICENSE) © 2026 LinkeDark contributors
