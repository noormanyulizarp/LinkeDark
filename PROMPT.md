# PROMPT.md — Setup Prompt for AI Coding Harnesses

Everything below the line is a self-contained prompt. Copy it, paste it into
any AI coding harness (Claude Code, Cursor, Codex CLI, Copilot, Z.ai, ...),
and run it from this repository's root: it contains the environment setup,
the verification loop, the architecture map, and the project rules needed to
work on LinkeDark locally.

Tip: if your harness auto-loads instruction files, rename or symlink this
file to `AGENTS.md` or `CLAUDE.md`.

---

You are working on **LinkeDark** — a Chrome extension (Manifest V3) that gives
LinkedIn a dark theme. The codebase is pure vanilla JavaScript, HTML, and
CSS: **zero dependencies, zero network access, zero data collection**. Set the
project up locally, verify the baseline, then make the requested change
without breaking any rule in section 5.

## 1. One-time setup

Requirements: Python 3.9+ (CI uses 3.12) and Node.js 18+ (CI uses 24) on
`PATH`, on Linux or macOS.

```bash
python3 -m pip install -r tests/requirements.txt   # playwright is the only dependency
python3 -m playwright install chromium              # headless browser for layers 3-5
```

## 2. Verify the baseline — before AND after every change

```bash
bash tests/run_all.sh
```

Expected: **100/100 checks green** (`ALL TEST LAYERS PASSED`). The five layers
can also be run individually:

| Layer | Command | What it proves |
|---|---|---|
| 1. Static (31 checks) | `python3 tests/static.test.py` | MV3 manifest shape, minimal permissions, CSS scoping, JS syntax, security (no eval / remote code / inline handlers, default CSP) |
| 2. Unit (21 checks) | `node tests/unit/shared.test.js` | Host normalization, exclusion matching, corrupted-storage handling |
| 3. Integration (21 checks) | `python3 tests/integration.test.py` | Mock feed/login/jobs pages (real LinkedIn DOM classes), WCAG AA contrast, toggle, popup shim |
| 4. Glass audit (9 checks) | `python3 tests/glass.test.py` | Computed glassmorphism styles (backdrop-filter, rgba, orbs, gradients, glow) |
| 5. E2E (18 checks) | `python3 tests/e2e.test.py` | The real extension loaded in Chromium: theme injection, the real `chrome.*` popup, badge via the service worker |

E2E maps `www.linkedin.com` to a local HTTPS test server (`--host-resolver-rules`
+ a self-signed certificate + `--ignore-certificate-errors`), so no LinkedIn
login is needed. Chromium cold start with `--load-extension` can crash
transiently — the layer retries up to 3 times, so a single flaky failure
justifies a re-run; a repeated one justifies a fix. Artifacts (screenshots +
JSON) land in `tests/artifacts/` (gitignored).

## 3. Repository map

```
manifest.json     MV3 config — permissions: ["storage"] only, linkedin.com only
dark.css          The theme — EVERY selector scoped under html.ldm-active
shared.js         Pure helpers (normalizeHost, isLinkedInHost, isExcluded, DEFAULTS)
content.js        Adds/removes class="ldm-active" on <html> per LinkedIn page
background.js     Service worker: seeds defaults + keeps the ON/OFF toolbar badge
popup/            Glassmorphism popup (popup.html / popup.css / popup.js)
tests/            5-layer suite (run_all.sh) + unit/ + mock/ + requirements.txt
docs/diagrams/    Architecture & sequence diagrams
.github/workflows/ci.yml   CI: the same 5 layers on ubuntu-latest
```

## 4. How it works

The popup writes `{ enabled: boolean, excluded: string[] }` to
`chrome.storage.sync`; the content script and the background service worker
each react through `storage.onChanged`. When `enabled && !isExcluded(host)`,
the content script adds `class="ldm-active"` to `<html>` (injected at
`document_start`, so there is no flash of light theme). Every rule in
`dark.css` is scoped under `html.ldm-active` — the class is the ONLY thing
that changes on the page, and `filter: invert` is never used, so photos and
videos render normally. There are no direct messages between contexts: state
flows exclusively through storage, and `host_permissions` for linkedin.com
already lets the popup read the active tab's URL — no `tabs` permission is
needed.

## 5. Hard rules (the static layer enforces most of these automatically)

1. Permissions stay minimal: `permissions == ["storage"]` and
   `host_permissions == ["*://*.linkedin.com/*"]`. Never widen them.
2. Zero network access: no `fetch`, `XMLHttpRequest`, `WebSocket`, or
   `sendBeacon` anywhere in the extension — not even for "just a check".
3. No dangerous sinks: no `eval`, `new Function`, `innerHTML`, `outerHTML`,
   `insertAdjacentHTML`, or `document.write`. Build DOM with
   `createElement` / `textContent` only (XSS-safe).
4. Default CSP: no inline `<script>`, no inline event handlers, no custom
   `content_security_policy`, no `web_accessible_resources`.
5. Every `dark.css` selector starts with `html.ldm-active`; never use
   `filter: invert` in the theme.
6. Accessibility: every primary text/background pair keeps a WCAG AA
   contrast ratio >= 4.5:1 (the integration layer measures it).
7. Anti-FOUC: content scripts stay at `run_at: "document_start"`.
8. Language: code comments, UI labels, docs, and commit messages stay in
   English.
9. Versioning: any behavior change bumps `version` in `manifest.json`
   (semver) and adds a changelog line in the README.
10. Never commit secrets or build artifacts: `tests/.certs/` and
    `tests/artifacts/` stay gitignored.

## 6. Definition of done

- [ ] `bash tests/run_all.sh` reports `ALL TEST LAYERS PASSED` (100/100).
- [ ] If checks were added or removed, update the counts in `README.md` and
      in this file (section 2).
- [ ] README updated whenever behavior, UI, or the storage schema changed.
- [ ] Commit (English message) and push; GitHub Actions CI stays green.

## 7. Common tasks

- **Cover a newly light LinkedIn component** → add a selector to `dark.css`,
  always prefixed with `html.ldm-active`; re-run the suite (contrast pairs
  are re-measured automatically).
- **Add a setting** → extend `DEFAULTS` and the helpers in `shared.js`, wire
  the popup UI (`popup/popup.html` + `popup/popup.js`), add coverage in every
  relevant layer, bump the version, and update the README storage-schema
  table.
- **Fix a selector after a LinkedIn redesign** → find the renamed class,
  update `dark.css`, re-run the suite.
