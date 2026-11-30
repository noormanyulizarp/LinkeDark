#!/usr/bin/env python3
"""LinkeDark — static validation.

Checks:
  1. manifest.json — MV3 shape, minimal permissions, referenced files exist.
  2. dark.css — balanced braces and EVERY selector scoped to html.ldm-active.
  3. popup.html — local assets exist, no external resources (MV3 CSP).
  4. All JS files — pass `node --check` syntax validation.

Run: python3 tests/static.test.py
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
    check("manifest.json is valid JSON", True)
except Exception as e:  # pragma: no cover
    check("manifest.json is valid JSON", False, str(e))
    for status, name, detail in results:
        print(f"[{status}] {name} {detail}")
    sys.exit(1)

check("manifest_version == 3", m.get("manifest_version") == 3, str(m.get("manifest_version")))
check("version 1.0.0 (semver)", re.match(r"^\d+\.\d+\.\d+$", str(m.get("version", ""))) is not None)
check("name & description present", bool(m.get("name")) and bool(m.get("description")))
check("minimum_chrome_version 88+", m.get("minimum_chrome_version") == "88")
check("minimal permissions (storage only)", m.get("permissions") == ["storage"], str(m.get("permissions")))
check("host_permissions is linkedin.com only", m.get("host_permissions") == ["*://*.linkedin.com/*"])
check("service worker registered", m.get("background", {}).get("service_worker") == "background.js")
check("action.default_popup present", m.get("action", {}).get("default_popup") == "popup/popup.html")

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
check("all referenced files exist", not missing, "missing: " + ", ".join(missing) if missing else f"{len(referenced)} files ok")

# ---------------------------------------------------------------- dark.css --
css_path = os.path.join(EXT, "dark.css")
with open(css_path, encoding="utf-8") as f:
    css_raw = f.read()

# strip CSS comments
css = re.sub(r"/\*.*?\*/", "", css_raw, flags=re.S)
bal = css.count("{") - css.count("}")
check("dark.css braces balanced", bal == 0, "delta = %d" % bal)


def scan_blocks(text, depth=0):
    """Collect the selector of every block; recurse into @media blocks."""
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
check("every dark.css selector is scoped to html.ldm-active", not bad, f"{len(sels)} blocks; unscoped: {bad[:3]}" if bad else f"{len(sels)} blocks ok")
check("dark.css does not use filter:invert", "invert(" not in css)

# ---------------------------------------------------------------- html ------
html_path = os.path.join(EXT, "popup", "popup.html")
with open(html_path, encoding="utf-8") as f:
    html = f.read()
ext_res = re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', html)
check("popup.html has no external resources (MV3 CSP)", not ext_res, str(ext_res[:2]))
for local in ("popup.css", "popup.js", "../shared.js"):
    check(f"popup.html references {local}", local in html)

# ---------------------------------------------------------------- js --------
for js in ("shared.js", "content.js", "background.js", "popup/popup.js"):
    p = os.path.join(EXT, js)
    r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
    check(f"syntax {js}", r.returncode == 0, r.stderr.strip()[:120])

# ------------------------------------------------------------- security ----
# MV3 extensions must run under the default CSP: no eval, no remote code,
# no inline scripts, and no inline event handlers.
JS_SOURCES = ("shared.js", "content.js", "background.js", "popup/popup.js")
SINKS = ("eval(", "new Function", "innerHTML", "outerHTML",
         "insertAdjacentHTML", "document.write", "fetch(", "XMLHttpRequest",
         "WebSocket", "sendBeacon")
sink_hits = []
for js in JS_SOURCES:
    with open(os.path.join(EXT, js), encoding="utf-8") as f:
        src = f.read()
    sink_hits += [f"{js}: {s}" for s in SINKS if s in src]
check("no dangerous sinks / network APIs in extension JS", not sink_hits,
      "; ".join(sink_hits) if sink_hits else f"{len(JS_SOURCES)} files scanned")

with open(os.path.join(EXT, "background.js"), encoding="utf-8") as f:
    bg_src = f.read()
imports = re.findall(r"importScripts\(\s*['\"]([^'\"]+)['\"]", bg_src)
check("importScripts loads only local files",
      bool(imports) and all(not u.startswith(("http:", "https:", "//")) for u in imports), str(imports))

inline_scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", html, re.I)
check("popup.html has no inline <script> (MV3 CSP)", not inline_scripts, str(inline_scripts[:1]))
inline_handlers = re.findall(r"<[a-zA-Z][^>]*\son[a-z]+\s*=", html, re.I)
check("popup.html has no inline event handlers", not inline_handlers, str(inline_handlers[:1]))
check("manifest keeps the default secure CSP (no custom policy)", "content_security_policy" not in m)
check("no web_accessible_resources exposure", "web_accessible_resources" not in m)

# ---------------------------------------------------------------- results ---
fails = [r for r in results if r[0] == FAIL]
for status, name, detail in results:
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
print(f"\nTotal: {len(results)} checks, {len(results) - len(fails)} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
