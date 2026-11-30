#!/usr/bin/env python3
"""LinkeDark — ujung-ke-ujung (E2E) extension ASLI di Chromium (Playwright).

Skenario:
  1. Chromium memuat extension (Load unpacked) via --load-extension.
  2. www.linkedin.com dipetakan ke server HTTPS lokal berisi halaman mock
     (host-resolver-rules + sertifikat self-signed + --ignore-certificate-errors).
  3. Verifikasi injeksi content script, kelas ldm-active, warna tema,
     popup dengan chrome.* API SUNGGUHAN (bukan shim), toggle live tanpa
     reload, pengecualian situs aktif, tambah/hapus chip, isi storage,
     dan badge toolbar melalui service worker.

Prasyarat: playwright terpasang beserta browser chromium (kanal penuh):
  python3 -m playwright install chromium
Sertifikat uji dibuat otomatis (openssl) di tests/.certs (di-gitignore).

Hasil: tests/artifacts/e2e-*.png + results_e2e.json
"""
import json
import os
import re
import ssl
import subprocess
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

TESTS = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.dirname(TESTS)                     # root repo
MOCK = os.path.join(TESTS, "mock")
ART = os.path.join(TESTS, "artifacts")
CERT_DIR = os.path.join(TESTS, ".certs")
RESULTS = os.path.join(ART, "results_e2e.json")
PORT = 8443

os.makedirs(ART, exist_ok=True)
os.makedirs(CERT_DIR, exist_ok=True)

results = []


def record(name, ok, detail=""):
    results.append({"test": name, "pass": bool(ok), "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


# ------------------------------------------------------------- sertifikat --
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


# ------------------------------------------------------------ server HTTPS --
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


# ------------------------------------------------------------------- uji ----
def main():
    key, crt = ensure_cert()
    httpd = start_server(key, crt)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=tempfile.mkdtemp(prefix="linkedark-e2e-"),
            headless=True,
            channel="chromium",           # chromium penuh: mendukung --load-extension
            viewport={"width": 1360, "height": 940},
            args=[
                f"--disable-extensions-except={EXT}",
                f"--load-extension={EXT}",
                "--host-resolver-rules=MAP www.linkedin.com:443 127.0.0.1:%d" % PORT,
                "--ignore-certificate-errors",
            ],
        )

        # --- temukan ID extension lewat service worker ---
        ext_id = None
        sw = None
        try:
            for _ in range(40):
                for w in ctx.service_workers:
                    m = re.match(r"chrome-extension://([a-p]{32})/", w.url)
                    if m:
                        ext_id, sw = m.group(1), w
                        break
                if ext_id:
                    break
                ctx.wait_for_timeout(300)
        except Exception:
            pass
        record("E-01 extension termuat (service worker aktif)", bool(ext_id), f"ext_id={ext_id}")
        if not ext_id:
            ctx.close()
            httpd.shutdown()
            save()
            return 1

        # --- E-02: halaman LinkedIn mock otomatis gelap ---
        li = ctx.new_page()
        li.goto("https://www.linkedin.com/feed/", timeout=45000)
        li.wait_for_timeout(900)
        cls = li.evaluate("document.documentElement.className")
        bg = li.evaluate("getComputedStyle(document.body).backgroundColor")
        card_bg = li.evaluate("getComputedStyle(document.querySelector('.feed-shared-update-v2')).backgroundColor")
        record("E-02 konten script menambahkan kelas ldm-active", "ldm-active" in cls, f"class='{cls}'")
        record("E-03 latar halaman gelap (#1b1f23)", bg == "rgb(27, 31, 35)", f"bg={bg}")
        record("E-04 kartu post memakai surface-1 (#24292f)", card_bg == "rgb(36, 41, 47)", f"card={card_bg}")
        li.screenshot(path=os.path.join(ART, "e2e-feed-dark.png"))

        # --- E-05..: popup ASLI (chrome.* sungguhan) ---
        popup = ctx.new_page()
        popup.goto(f"chrome-extension://{ext_id}/popup/popup.html")
        li.bring_to_front()          # jadikan tab LinkedIn tab aktif di window
        popup.wait_for_timeout(300)
        popup.reload()               # popup membaca ulang tab aktif
        popup.wait_for_timeout(500)

        pill = popup.locator("#statusPill").inner_text()
        checked = popup.locator("#toggleSwitch").get_attribute("aria-checked")
        site_visible = popup.locator("#siteCard").is_visible()
        site_host = popup.locator("#siteHost").inner_text() if site_visible else ""
        record("E-05 popup terbuka, status 'Aktif'", pill == "Aktif" and checked == "true", f"pill={pill}")
        record("E-06 popup mengenali halaman LinkedIn aktif", site_visible and site_host == "www.linkedin.com",
               f"site_card={site_visible}, host={site_host}")
        popup.screenshot(path=os.path.join(ART, "e2e-popup-active.png"), clip={"x": 0, "y": 0, "width": 340, "height": 600})

        # --- E-07: toggle OFF mematikan tema TANPA reload ---
        popup.click("#toggleSwitch")
        popup.wait_for_timeout(800)
        cls_off = li.evaluate("document.documentElement.className")
        bg_off = li.evaluate("getComputedStyle(document.body).backgroundColor")
        pill_off = popup.locator("#statusPill").inner_text()
        record("E-07 toggle OFF: kelas ldm-active hilang tanpa reload", "ldm-active" not in cls_off, f"class='{cls_off}'")
        record("E-08 toggle OFF: latar kembali terang", bg_off == "rgb(244, 242, 238)", f"bg={bg_off}")
        record("E-09 pill popup & state tersinkron", pill_off == "Nonaktif", f"pill={pill_off}")

        # --- E-10: toggle ON kembali ---
        popup.click("#toggleSwitch")
        popup.wait_for_timeout(800)
        cls_on = li.evaluate("document.documentElement.className")
        record("E-10 toggle ON: kelas ldm-active kembali", "ldm-active" in cls_on, f"class='{cls_on}'")

        # --- E-11: quick-exclude halaman aktif ---
        popup.click("#siteExcludeBtn")
        popup.wait_for_timeout(800)
        cls_x = li.evaluate("document.documentElement.className")
        chips = popup.locator("#chipList .chip").count()
        btn_label = popup.locator("#siteExcludeBtn").inner_text()
        record("E-11 quick-exclude: tema mati di halaman aktif", "ldm-active" not in cls_x, f"class='{cls_x}'")
        record("E-12 chip muncul & tombol berubah", chips == 1 and btn_label == "Aktifkan di sini",
               f"chips={chips}, label='{btn_label}'")
        popup.screenshot(path=os.path.join(ART, "e2e-popup-excluded.png"), clip={"x": 0, "y": 0, "width": 340, "height": 600})
        li.screenshot(path=os.path.join(ART, "e2e-feed-light-excluded.png"))

        # --- E-13: aktifkan kembali via tombol situs ---
        popup.click("#siteExcludeBtn")
        popup.wait_for_timeout(800)
        cls_back = li.evaluate("document.documentElement.className")
        record("E-13 aktifkan kembali: tema hidup lagi", "ldm-active" in cls_back, f"class='{cls_back}'")

        # --- E-14: tambah pengecualian lewat input (list mulai dari kosong) ---
        popup.fill("#hostInput", "recruiting.linkedin.com")
        popup.locator("#addForm button[type=submit]").click()
        popup.wait_for_timeout(600)
        chips = popup.locator("#chipList .chip").count()
        record("E-14 tambah host via input", chips == 1, f"chips={chips}")

        # --- E-15: hapus chip ---
        popup.locator("#chipList .chip-x").first.click()
        popup.wait_for_timeout(600)
        chips = popup.locator("#chipList .chip").count()
        record("E-15 hapus chip", chips == 0, f"chips={chips}")

        # --- E-16: isi chrome.storage.sync terverifikasi ---
        store = popup.evaluate("async () => await new Promise(r => chrome.storage.sync.get(null, r))")
        record("E-16 storage.sync berisi state benar",
               isinstance(store, dict) and store.get("enabled") is True
               and isinstance(store.get("excluded"), list) and len(store["excluded"]) == 0,
               json.dumps(store))

        # --- E-17: badge (best effort lewat service worker) ---
        try:
            badge = sw.evaluate("async () => await chrome.action.getBadgeText({})")
            record("E-17 badge toolbar menampilkan ON", badge == "ON", f"badge='{badge}'")
        except Exception as e:
            record("E-17 badge toolbar (tidak terukur otomatis)", False, f"skip: {str(e)[:60]}")

        # --- E-18: input terlarang ditolak ---
        popup.fill("#hostInput", "google.com")
        popup.locator("#addForm button[type=submit]").click()
        popup.wait_for_timeout(400)
        chips = popup.locator("#chipList .chip").count()
        record("E-18 domain di luar linkedin.com ditolak", chips == 0, f"chips={chips}")

        ctx.close()
    httpd.shutdown()

    return save()


def save():
    with open(RESULTS, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    n_pass = sum(1 for r in results if r["pass"])
    print(f"\nTOTAL E2E: {n_pass}/{len(results)} lulus")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
