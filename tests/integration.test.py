#!/usr/bin/env python3
"""LinkeDark — integration test: mock LinkedIn pages + popup with a chrome.* shim.

Part A — mock LinkedIn pages (feed, login, jobs):
  1. Screenshot the LIGHT theme (initial state).
  2. Inject dark.css + the ldm-active class (simulating the content script).
  3. Screenshot the DARK theme.
  4. Audit WCAG contrast on key color pairs (target >= 4.5:1).
  5. Toggle simulation: class removed -> background returns to light.

Part B — popup with a chrome.* shim (UI smoke test):
  a. Active state on a LinkedIn tab (the "This page" card is shown).
  b. Inactive state after clicking the toggle (state saved in the shim store).
  c. Adding a host to the exclusion list (chip + toast) and rejecting bad input.

Output artifacts: tests/artifacts/*.png + results_integration.json
Prerequisites: playwright (chromium); run from the repo root.
"""
import functools
import http.server
import json
import os
import socketserver
import threading

from playwright.sync_api import sync_playwright

TESTS = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.dirname(TESTS)                     # repo root
MOCK = os.path.join(TESTS, "mock")
ART = os.path.join(TESTS, "artifacts")
RESULTS_PATH = os.path.join(ART, "results_integration.json")

os.makedirs(ART, exist_ok=True)

results = {"contrast": [], "toggle_simulation": [], "popup": []}

CONTRAST_JS = """
(sel) => {
  function parse(c) {
    const m = c.match(/rgba?\\(([^)]+)\\)/);
    if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x));
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function effBg(el) {
    let node = el;
    while (node && node !== document.documentElement) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && c.a > 0.95) return c;
      node = node.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  const el = document.querySelector(sel);
  if (!el) return null;
  const fg = parse(getComputedStyle(el).color);
  const bg = parse(getComputedStyle(el).backgroundColor);
  const eff = bg && bg.a > 0.95 ? bg : effBg(el);
  const l1 = lum(fg), l2 = lum(eff);
  return Math.round(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)) * 100) / 100;
}
"""

PAIRS = {
    "feed": [
        ("Actor name vs card", ".feed-shared-actor__name", 4.5),
        ("Post text vs card", ".update-components-text", 4.5),
        ("Secondary meta vs card", ".feed-shared-actor__sub-description", 4.5),
        ("Link on card", ".right-rail a", 4.5),
        ("Muted button label vs its surface", ".artdeco-button--muted", 4.5),
        ("Primary button label vs accent", ".right-rail .artdeco-button--primary", 4.5),
        ("Nav link vs nav bar", ".global-nav__primary-item a", 4.5),
    ],
    "login": [
        ("Login heading vs card", ".login-card h1", 4.5),
        ("Login subheading vs card", ".login-card .sub", 4.5),
        ("Link on login card", ".login-card a", 4.5),
        ("Input text vs its field", "#session_key", 4.5),
    ],
    "jobs": [
        ("Job title vs card", ".job-card-container .title", 4.5),
        ("Job meta vs card", ".job-card-container .meta", 4.5),
        ("Detail heading vs card", ".job-details-jobs-unified-top-card h2", 4.5),
    ],
}


def make_server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=MOCK)
    socketserver.TCPServer.allow_reuse_address = True
    return socketserver.TCPServer(("127.0.0.1", 0), handler)


def test_pages(browser, port):
    for page_name in ("feed", "login", "jobs"):
        page = browser.new_page(viewport={"width": 1360, "height": 940}, device_scale_factor=2)
        page.goto(f"http://127.0.0.1:{port}/{page_name}.html")
        page.wait_for_timeout(350)
        page.screenshot(path=os.path.join(ART, f"mock-{page_name}-light.png"))

        # Simulate the content script's work + the declarative CSS
        page.add_style_tag(path=os.path.join(EXT, "dark.css"))
        page.evaluate("document.documentElement.classList.add('ldm-active')")
        page.wait_for_timeout(400)
        page.screenshot(path=os.path.join(ART, f"mock-{page_name}-dark.png"))

        # Contrast audit
        for label, sel, need in PAIRS[page_name]:
            r = page.evaluate(CONTRAST_JS, sel)
            if r is None:
                results["contrast"].append({"page": page_name, "pair": label, "selector": sel, "ratio": None, "pass": False})
                continue
            results["contrast"].append({
                "page": page_name, "pair": label, "selector": sel,
                "ratio": r, "pass": r >= need,
            })

        # Toggle OFF simulation: class removed, background must return to light
        page.evaluate("document.documentElement.classList.remove('ldm-active')")
        page.wait_for_timeout(300)
        bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
        ok = bg in ("rgb(244, 242, 238)", "#f4f2ee")
        results["toggle_simulation"].append({"page": page_name, "body_bg_after_off": bg, "restored": ok})
        page.close()


POPUP_SHIM = """
(() => {
  const store = { enabled: true, excluded: [] };
  const listeners = [];
  window.__store = store;
  window.chrome = {
    storage: {
      sync: {
        get(defs, cb) { cb(Object.assign({}, store)); },
        set(obj, cb) { Object.assign(store, obj); listeners.forEach(l => l()); if (cb) cb(); }
      },
      onChanged: { addListener(l) { listeners.push(l); } }
    },
    tabs: { query(q, cb) { cb([{ url: 'https://www.linkedin.com/feed/' }]); } }
  };
})();
"""


def test_popup_shim(browser):
    page = browser.new_page(viewport={"width": 340, "height": 560}, device_scale_factor=2)
    page.add_init_script(POPUP_SHIM)
    page.goto("file://" + os.path.join(EXT, "popup", "popup.html"))
    page.wait_for_timeout(400)

    # State a: enabled + a LinkedIn tab
    visible = page.locator("#siteCard").is_visible()
    checked = page.locator("#toggleSwitch").get_attribute("aria-checked")
    page.screenshot(path=os.path.join(ART, "popup-on-linkedin.png"))
    results["popup"].append({"state": "enabled+linkedin", "site_card_visible": visible, "aria_checked": checked,
                             "pass": visible and checked == "true"})

    # State b: toggle OFF
    page.click("#toggleSwitch")
    page.wait_for_timeout(350)
    checked = page.locator("#toggleSwitch").get_attribute("aria-checked")
    page.screenshot(path=os.path.join(ART, "popup-off.png"))
    results["popup"].append({"state": "toggle-off", "aria_checked": checked, "store_enabled": page.evaluate("window.__store.enabled"),
                             "pass": checked == "false" and page.evaluate("window.__store.enabled") is False})

    # State c: add an exclusion
    page.click("#toggleSwitch")  # turn it back on
    page.fill("#hostInput", "recruiting.linkedin.com")
    page.locator("#addForm button[type=submit]").click()
    page.wait_for_timeout(400)
    chips = page.locator("#chipList .chip").count()
    page.screenshot(path=os.path.join(ART, "popup-exclusion.png"))
    results["popup"].append({"state": "add-exclusion", "chips": chips,
                             "store_excluded": page.evaluate("window.__store.excluded"),
                             "pass": chips == 1 and page.evaluate("window.__store.excluded[0]") == "recruiting.linkedin.com"})

    # Reject forbidden input
    page.fill("#hostInput", "google.com")
    page.locator("#addForm button[type=submit]").click()
    page.wait_for_timeout(300)
    chips = page.locator("#chipList .chip").count()
    results["popup"].append({"state": "invalid-input", "chips_still": chips,
                             "pass": chips == 1})
    page.close()


def main():
    httpd = make_server()
    port = httpd.server_address[1]
    server = threading.Thread(target=httpd.serve_forever, daemon=True)
    server.start()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        test_pages(browser, port)
        test_popup_shim(browser)
        browser.close()
    httpd.shutdown()

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print("=== CONTRAST (target >= 4.5:1) ===")
    for c in results["contrast"]:
        mark = "PASS" if c["pass"] else "FAIL"
        print(f"[{mark}] {c['page']:6s} {c['pair']} = {c['ratio']}")
    print("\n=== TOGGLE SIMULATION ===")
    for t in results["toggle_simulation"]:
        mark = "PASS" if t["restored"] else "FAIL"
        print(f"[{mark}] {t['page']}: body bg after OFF = {t['body_bg_after_off']}")
    print("\n=== POPUP (chrome.* shim) ===")
    for r in results["popup"]:
        mark = "PASS" if r["pass"] else "FAIL"
        print(f"[{mark}] {json.dumps(r, ensure_ascii=False)}")

    n_pass = sum(1 for c in results["contrast"] if c["pass"]) + sum(1 for t in results["toggle_simulation"] if t["restored"]) + sum(1 for r in results["popup"] if r["pass"])
    n_all = len(results["contrast"]) + len(results["toggle_simulation"]) + len(results["popup"])
    print(f"\nTOTAL: {n_pass}/{n_all} passed")
    return 0 if n_pass == n_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
