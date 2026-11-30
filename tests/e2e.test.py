#!/usr/bin/env python3
"""LinkeDark — end-to-end (E2E) test running the REAL extension in Chromium (Playwright).

Scenario:
  1. Chromium loads the extension (Load unpacked) via --load-extension.
  2. www.linkedin.com is mapped to a local HTTPS server serving mock pages
     (host-resolver-rules + a self-signed certificate + --ignore-certificate-errors).
  3. Verify content-script injection, the ldm-active class, theme colors, the
     popup with the REAL chrome.* API (not a shim), live toggling without a
     reload, active-site exclusion, adding/removing chips, storage contents,
     and the toolbar badge via the service worker.

Robustness: the whole browser session is retried up to 3 times, because a
Chromium cold start with --load-extension can crash transiently on CI runners.
Prerequisites: playwright installed with the full chromium channel:
  python -m playwright install chromium
A test certificate is generated on the fly (openssl) into tests/.certs (gitignored).

Artifacts: tests/artifacts/e2e-*.png + results_e2e.json
"""
import json
import os
import re
import ssl
import subprocess
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

TESTS = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.dirname(TESTS)                     # repo root
MOCK = os.path.join(TESTS, "mock")
ART = os.path.join(TESTS, "artifacts")
CERT_DIR = os.path.join(TESTS, ".certs")
RESULTS = os.path.join(ART, "results_e2e.json")
PORT = 8443
ATTEMPTS = 3          # retries for transient Chromium startup crashes (seen on CI)

os.makedirs(ART, exist_ok=True)
os.makedirs(CERT_DIR, exist_ok=True)

results = []


def record(name, ok, detail=""):
    results.append({"test": name, "pass": bool(ok), "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


# ------------------------------------------------------------- certificate --
def ensure_cert():
    key = os.path.join(CERT_DIR, "key.pem")
    crt = os.path.join(CERT_DIR, "cert.pem")
    if not (os.path.isfile(key) and os.path.isfile(crt)):
        subprocess.run([
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
            "-keyout", key, "-out", crt, "-days", "3",
            "-subj", "/CN=www.linkedin.com",
            "-addext", "subjectAltName=DNS:www.linkedin.com,DNS:localhost",
        ], check=True, capture_output=True)
    return key, crt


# ------------------------------------------------------------ HTTPS server --
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = urlparse(path).path
        for prefix, file in (("/feed", "feed.html"), ("/login", "login.html"), ("/jobs", "jobs.html")):
            if path == prefix or path.startswith(prefix + "/") or path == prefix + ".html":
                return os.path.join(MOCK, file)
        return super().translate_path(path)

    def log_message(self, *args):
        pass


def start_server(key, crt):
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt, key)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


# ------------------------------------------------------------------ tests ---
def find_service_worker(ctx):
    """Return (ext_id, worker) for the extension, waiting for its registration."""
    for w in ctx.service_workers:
        m = re.match(r"chrome-extension://([a-p]{32})/", w.url)
        if m:
            return m.group(1), w
    try:
        w = ctx.wait_for_event("serviceworker", timeout=15000)
        m = re.match(r"chrome-extension://([a-p]{32})/", w.url)
        if m:
            return m.group(1), w
    except PWTimeout:
        pass
    return None, None


def run_e2e():
    """One full E2E attempt against a fresh browser profile. Returns True on success."""
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=tempfile.mkdtemp(prefix="linkedark-e2e-"),
            headless=True,
            channel="chromium",           # full chromium: supports --load-extension
            viewport={"width": 1360, "height": 940},
            args=[
                f"--disable-extensions-except={EXT}",
                f"--load-extension={EXT}",
                "--host-resolver-rules=MAP www.linkedin.com:443 127.0.0.1:%d" % PORT,
                "--ignore-certificate-errors",
                "--no-sandbox",            # stability in CI containers
            ],
        )

        # --- find the extension ID via its service worker ---
        ext_id, sw = find_service_worker(ctx)
        record("E-01 extension is loaded (service worker active)", bool(ext_id), f"ext_id={ext_id}")
        if not ext_id:
            ctx.close()
            return False

        # --- E-02: the mock LinkedIn page goes dark automatically ---
        li = ctx.new_page()
        li.goto("https://www.linkedin.com/feed/", timeout=45000)
        li.wait_for_timeout(900)
        cls = li.evaluate("document.documentElement.className")
        bg = li.evaluate("getComputedStyle(document.body).backgroundColor")
        card_bg = li.evaluate("getComputedStyle(document.querySelector('.feed-shared-update-v2')).backgroundColor")
        record("E-02 content script adds the ldm-active class", "ldm-active" in cls, f"class='{cls}'")
        record("E-03 page background is dark (#1b1f23)", bg == "rgb(27, 31, 35)", f"bg={bg}")
        record("E-04 post card uses surface-1 (#24292f)", card_bg == "rgb(36, 41, 47)", f"card={card_bg}")
        li.screenshot(path=os.path.join(ART, "e2e-feed-dark.png"))

        # --- E-05..: the REAL popup (genuine chrome.*) ---
        popup = ctx.new_page()
        popup.goto(f"chrome-extension://{ext_id}/popup/popup.html")
        li.bring_to_front()          # make the LinkedIn tab the active tab in its window
        popup.wait_for_timeout(300)
        popup.reload()               # the popup re-reads the active tab
        popup.wait_for_timeout(500)

        pill = popup.locator("#statusPill").inner_text()
        checked = popup.locator("#toggleSwitch").get_attribute("aria-checked")
        site_visible = popup.locator("#siteCard").is_visible()
        site_host = popup.locator("#siteHost").inner_text() if site_visible else ""
        record("E-05 popup opens with 'Active' status", pill == "Active" and checked == "true", f"pill={pill}")
        record("E-06 popup recognizes the active LinkedIn page", site_visible and site_host == "www.linkedin.com",
               f"site_card={site_visible}, host={site_host}")
        popup.screenshot(path=os.path.join(ART, "e2e-popup-active.png"), clip={"x": 0, "y": 0, "width": 340, "height": 600})

        # --- E-07: toggling OFF disables the theme WITHOUT a reload ---
        popup.click("#toggleSwitch")
        popup.wait_for_timeout(800)
        cls_off = li.evaluate("document.documentElement.className")
        bg_off = li.evaluate("getComputedStyle(document.body).backgroundColor")
        pill_off = popup.locator("#statusPill").inner_text()
        record("E-07 toggle OFF: ldm-active class removed without a reload", "ldm-active" not in cls_off, f"class='{cls_off}'")
        record("E-08 toggle OFF: background returns to light", bg_off == "rgb(244, 242, 238)", f"bg={bg_off}")
        record("E-09 popup pill & state stay in sync", pill_off == "Inactive", f"pill={pill_off}")

        # --- E-10: toggling back ON ---
        popup.click("#toggleSwitch")
        popup.wait_for_timeout(800)
        cls_on = li.evaluate("document.documentElement.className")
        record("E-10 toggle ON: ldm-active class is back", "ldm-active" in cls_on, f"class='{cls_on}'")

        # --- E-11: quick-exclude the active page ---
        popup.click("#siteExcludeBtn")
        popup.wait_for_timeout(800)
        cls_x = li.evaluate("document.documentElement.className")
        chips = popup.locator("#chipList .chip").count()
        btn_label = popup.locator("#siteExcludeBtn").inner_text()
        record("E-11 quick-exclude: theme off on the active page", "ldm-active" not in cls_x, f"class='{cls_x}'")
        record("E-12 chip appears & button label changes", chips == 1 and btn_label == "Enable here",
               f"chips={chips}, label='{btn_label}'")
        popup.screenshot(path=os.path.join(ART, "e2e-popup-excluded.png"), clip={"x": 0, "y": 0, "width": 340, "height": 600})
        li.screenshot(path=os.path.join(ART, "e2e-feed-light-excluded.png"))

        # --- E-13: re-enable via the site button ---
        popup.click("#siteExcludeBtn")
        popup.wait_for_timeout(800)
        cls_back = li.evaluate("document.documentElement.className")
        record("E-13 re-enable: theme is live again", "ldm-active" in cls_back, f"class='{cls_back}'")

        # --- E-14: add an exclusion via the input (list starts empty) ---
        popup.fill("#hostInput", "recruiting.linkedin.com")
        popup.locator("#addForm button[type=submit]").click()
        popup.wait_for_timeout(600)
        chips = popup.locator("#chipList .chip").count()
        record("E-14 add host via input", chips == 1, f"chips={chips}")

        # --- E-15: remove the chip ---
        popup.locator("#chipList .chip-x").first.click()
        popup.wait_for_timeout(600)
        chips = popup.locator("#chipList .chip").count()
        record("E-15 remove chip", chips == 0, f"chips={chips}")

        # --- E-16: chrome.storage.sync contents verified ---
        store = popup.evaluate("async () => await new Promise(r => chrome.storage.sync.get(null, r))")
        record("E-16 storage.sync holds the correct state",
               isinstance(store, dict) and store.get("enabled") is True
               and isinstance(store.get("excluded"), list) and len(store["excluded"]) == 0,
               json.dumps(store))

        # --- E-17: the badge (best effort via the service worker) ---
        try:
            badge = sw.evaluate("async () => await chrome.action.getBadgeText({})")
            record("E-17 toolbar badge shows ON", badge == "ON", f"badge='{badge}'")
        except Exception as e:
            record("E-17 toolbar badge (cannot be measured automatically)", False, f"skip: {str(e)[:60]}")

        # --- E-18: forbidden input is rejected ---
        popup.fill("#hostInput", "google.com")
        popup.locator("#addForm button[type=submit]").click()
        popup.wait_for_timeout(400)
        chips = popup.locator("#chipList .chip").count()
        record("E-18 domains outside linkedin.com are rejected", chips == 0, f"chips={chips}")

        ctx.close()

    return all(r["pass"] for r in results)


def main():
    key, crt = ensure_cert()
    httpd = start_server(key, crt)

    ok = False
    for attempt in range(1, ATTEMPTS + 1):
        results.clear()
        print(f"--- E2E attempt {attempt}/{ATTEMPTS} ---")
        try:
            ok = run_e2e()
        except Exception as e:  # browser startup crashes etc. — retry with a fresh profile
            print(f"[WARN] attempt {attempt} crashed: {type(e).__name__}: {str(e)[:200]}")
            ok = False
        if ok:
            break
        if attempt < ATTEMPTS:
            print("[WARN] attempt failed — retrying with a fresh browser profile")
            time.sleep(3)
    httpd.shutdown()
    return save()


def save():
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    n_pass = sum(1 for r in results if r["pass"])
    print(f"\nE2E TOTAL: {n_pass}/{len(results)} passed")
    return 0 if n_pass == len(results) and results else 1


if __name__ == "__main__":
    raise SystemExit(main())
