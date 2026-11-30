#!/usr/bin/env python3
"""LinkeDark — validasi statis.

Pemeriksaan:
  1. manifest.json — struktur MV3, permission minimal, file ter-referensi ada.
  2. dark.css — kurung seimbang + SEMUA selector ter-scope pada html.ldm-active.
  3. popup.html — aset lokal ada, tidak ada resource eksternal (CSP MV3).
  4. Semua file JS — lolos pemeriksaan sintaks `node --check`.

Jalankan: python3 tests/static.test.py
"""
import json
import os
import re
import subprocess
import sys

EXT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASS, FAIL = "PASS", "FAIL"
results = []


def check(name, ok, detail=""):
    results.append((PASS if ok else FAIL, name, detail))


# ---------------------------------------------------------------- manifest --
mpath = os.path.join(EXT, "manifest.json")
try:
    with open(mpath, encoding="utf-8") as f:
        m = json.load(f)
    check("manifest.json valid JSON", True)
except Exception as e:  # pragma: no cover
    check("manifest.json valid JSON", False, str(e))
    for status, name, detail in results:
        print(f"[{status}] {name} {detail}")
    sys.exit(1)

check("manifest_version == 3", m.get("manifest_version") == 3, str(m.get("manifest_version")))
check("version 1.0.0 (semver)", re.match(r"^\d+\.\d+\.\d+$", str(m.get("version", ""))) is not None)
check("name & description ada", bool(m.get("name")) and bool(m.get("description")))
check("minimum_chrome_version 88+", m.get("minimum_chrome_version") == "88")
check("permissions minimal (hanya storage)", m.get("permissions") == ["storage"], str(m.get("permissions")))
check("host_permissions hanya linkedin.com", m.get("host_permissions") == ["*://*.linkedin.com/*"])
check("service worker terdaftar", m.get("background", {}).get("service_worker") == "background.js")
check("action.default_popup ada", m.get("action", {}).get("default_popup") == "popup/popup.html")

cs = (m.get("content_scripts") or [{}])[0]
check("content_scripts match linkedin.com", cs.get("matches") == ["*://*.linkedin.com/*"])
check("content_scripts js = shared.js + content.js", cs.get("js") == ["shared.js", "content.js"])
check("content_scripts css = dark.css", cs.get("css") == ["dark.css"])
check("run_at document_start (anti-FOUC)", cs.get("run_at") == "document_start")

referenced = (
    list(m.get("icons", {}).values())
    + list(m.get("action", {}).get("default_icon", {}).values())
    + [m["background"]["service_worker"], m["action"]["default_popup"]]
    + cs["js"] + cs["css"]
)
missing = [r for r in referenced if not os.path.isfile(os.path.join(EXT, r))]
check("semua file ter-referensi ada", not missing, "hilang: " + ", ".join(missing) if missing else f"{len(referenced)} file ok")

# ---------------------------------------------------------------- dark.css --
css_path = os.path.join(EXT, "dark.css")
with open(css_path, encoding="utf-8") as f:
    css_raw = f.read()

# buang komentar CSS
css = re.sub(r"/\*.*?\*/", "", css_raw, flags=re.S)
bal = css.count("{") - css.count("}")
check("dark.css kurung seimbang", bal == 0, "delta = %d" % bal)


def scan_blocks(text, depth=0):
    """Kumpulkan selector pada tiap blok; telusuri @media secara rekursif."""
    out, i, n = [], 0, len(text)
    while i < n:
        j = text.find("{", i)
        if j == -1:
            break
        sel = text[i:j].strip()
        if sel.startswith("@"):
            k = text.find("}", j + 1)
            if sel.lower().startswith("@media"):
                out.extend(scan_blocks(text[j + 1:], depth + 1))
                close = text.find("}}", j)
                i = (close + 2) if close != -1 else n
                continue
            i = k + 1
            continue
        out.append(sel)
        k = text.find("}", j + 1)
        i = k + 1
    return out


sels = scan_blocks(css)
bad = [s for s in sels if "html.ldm-active" not in s]
check("semua selector dark.css scoped html.ldm-active", not bad, f"{len(sels)} blok; tanpa scope: {bad[:3]}" if bad else f"{len(sels)} blok ok")
check("dark.css tidak memakai filter:invert", "invert(" not in css)

# ---------------------------------------------------------------- html ------
html_path = os.path.join(EXT, "popup", "popup.html")
with open(html_path, encoding="utf-8") as f:
    html = f.read()
ext_res = re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', html)
check("popup.html tanpa resource eksternal (CSP MV3)", not ext_res, str(ext_res[:2]))
for local in ("popup.css", "popup.js", "../shared.js"):
    check(f"popup.html merujuk {local}", local in html)

# ---------------------------------------------------------------- js --------
for js in ("shared.js", "content.js", "background.js", "popup/popup.js"):
    p = os.path.join(EXT, js)
    r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
    check(f"sintaks {js}", r.returncode == 0, r.stderr.strip()[:120])

# ---------------------------------------------------------------- hasil -----
fails = [r for r in results if r[0] == FAIL]
for status, name, detail in results:
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
print(f"\nTotal: {len(results)} pemeriksaan, {len(results) - len(fails)} lulus, {len(fails)} gagal")
sys.exit(1 if fails else 0)
