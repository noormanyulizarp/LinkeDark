#!/usr/bin/env python3
"""LinkeDark — audit gaya glassmorphism popup secara komputasional.

Memuat popup.html dengan shim chrome.* minimal, lalu membaca computed styles
untuk memastikan resep glass benar-benar diterapkan peramban:
backdrop-filter, latar rgba, border transparan, blur orb, gradien, glow,
dan pill status berwarna.

Jalankan: python3 tests/glass.test.py
"""
import os

from playwright.sync_api import sync_playwright

TESTS = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.dirname(TESTS)  # root repo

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

    check("Kartu kaca memakai backdrop-filter blur", ".glass", "backdropFilter", "blur")
    check("Kartu kaca latar rgba transparan", ".glass", "backgroundColor", "rgba")
    check("Kartu kaca punya border transparan", ".glass", "borderTopColor", "rgba")
    check("Orb 1 memakai filter blur besar", ".orb-1", "filter", "blur(52px)")
    check("Saklar ON memakai gradien biru", "#toggleSwitch", "backgroundImage", "linear-gradient")
    check("Saklar ON punya glow (box-shadow biru)", "#toggleSwitch", "boxShadow", "rgba(10, 102, 194")
    check("Logo memakai gradien biru LinkedIn", ".logo", "backgroundImage", "linear-gradient")
    check("Pill status aktif berwarna hijau glass", "#statusPill", "color", "159, 228, 195")
    check("Chip pengecualian tampil (shim store)", ".chip", "backgroundColor", "rgba")
    browser.close()

print("\nGAYA GLASS:", "SEMUA PASS" if ok_all else "ADA FAIL")
raise SystemExit(0 if ok_all else 1)
