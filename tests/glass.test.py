#!/usr/bin/env python3
"""LinkeDark — computational glassmorphism style audit for the popup.

Loads popup.html with a minimal chrome.* shim, then reads the computed styles
to make sure the glass recipe is genuinely applied by the browser:
backdrop-filter, rgba backgrounds, transparent borders, blurred orbs,
gradients, glow, and the colored status pill.

Run: python3 tests/glass.test.py
"""
import os

from playwright.sync_api import sync_playwright

TESTS = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.dirname(TESTS)  # repo root

SHIM = """
(() => {
  const store = { enabled: true, excluded: ['recruiting.linkedin.com'] };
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

ok_all = True
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 340, "height": 560}, device_scale_factor=2)
    page.add_init_script(SHIM)
    page.goto("file://" + os.path.join(EXT, "popup", "popup.html"))
    page.wait_for_timeout(400)

    def check(name, sel, prop, expect_sub):
        global ok_all
        val = page.evaluate(
            "([sel, prop]) => { const el = document.querySelector(sel); const cs = getComputedStyle(el); return cs[prop] || cs.getPropertyValue(prop); }",
            [sel, prop],
        )
        ok = expect_sub.lower() in str(val).lower()
        ok_all = ok_all and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name} — {prop}: {val}")

    check("Glass card uses backdrop-filter blur", ".glass", "backdropFilter", "blur")
    check("Glass card has an rgba transparent background", ".glass", "backgroundColor", "rgba")
    check("Glass card has a transparent border", ".glass", "borderTopColor", "rgba")
    check("Orb 1 uses a large blur filter", ".orb-1", "filter", "blur(52px)")
    check("ON switch uses a blue gradient", "#toggleSwitch", "backgroundImage", "linear-gradient")
    check("ON switch has a glow (blue box-shadow)", "#toggleSwitch", "boxShadow", "rgba(10, 102, 194")
    check("Logo uses the LinkedIn blue gradient", ".logo", "backgroundImage", "linear-gradient")
    check("Active status pill is green glass", "#statusPill", "color", "159, 228, 195")
    check("Exclusion chip is shown (shim store)", ".chip", "backgroundColor", "rgba")
    browser.close()

print("\nGLASS STYLE:", "ALL PASS" if ok_all else "HAS FAILURES")
raise SystemExit(0 if ok_all else 1)
