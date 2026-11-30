# LinkeDark — LinkedIn Dark Mode (Glass Edition)

[![CI](https://github.com/noormanyulizarp/LinkeDark/actions/workflows/ci.yml/badge.svg)](https://github.com/noormanyulizarp/LinkeDark/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Tema gelap kustom untuk LinkedIn sebagai extension Chrome (Manifest V3) — dengan popup
**glassmorphism**, toggle on/off global, dan daftar pengecualian per subdomain.
Tanpa dependensi, tanpa akses jaringan, tanpa pengumpulan data: seluruh kode adalah
vanilla JavaScript, HTML, dan CSS.

> **English** — LinkeDark is a custom dark theme for LinkedIn shipped as a Chrome MV3
> extension: a glassmorphism popup, a global on/off toggle, and a per-subdomain exclusion
> list. Zero dependencies, zero network access, zero data collection.

## Fitur Utama

| Fitur | Detail |
|---|---|
| Toggle on/off | Saklar utama di popup; efek instan tanpa reload |
| Daftar pengecualian | Matikan tema per subdomain (mis. `recruiting.linkedin.com`) |
| Quick exclude | Tombol "Kecualikan situs ini" saat sedang membuka LinkedIn |
| Tanpa kedipan (FOUC) | Kelas tema dipasang pada `document_start` |
| Persistensi | `chrome.storage.sync` — ikut akun Chrome (sinkron antar perangkat) |
| Gambar aman | Override warna langsung — BUKAN `filter: invert`, foto/video tampil normal |
| Badge status | Ikon toolbar menampilkan `ON` / `OFF` |
| Privasi | Permission hanya `storage`; tanpa analytics; 100% lokal |

## Pemasangan (Load unpacked)

1. Buka `chrome://extensions` di Chrome (versi 88+).
2. Aktifkan **Developer mode** (toggle kanan atas).
3. Klik **Load unpacked**.
4. Pilih root repo ini (folder yang berisi `manifest.json`).
5. Badge ikon menampilkan **ON**; pin extension di toolbar agar mudah diakses.

## Pengujian

Rangkaian uji lima lapis (total 94 pemeriksa) berjalan otomatis di CI pada setiap push:

| Lapisan | Berkas | Cakupan |
|---|---|---|
| 1. Statis | `tests/static.test.py` | Struktur manifes MV3, permission minimal, scope CSS, sintaks |
| 2. Unit | `tests/unit/shared.test.js` | Normalisasi host, pencocokan pengecualian, data korup |
| 3. Integrasi | `tests/integration.test.py` | Mock feed/login/jobs (DOM kelas asli LinkedIn), kontras WCAG, toggle, popup shim |
| 4. Audit glass | `tests/glass.test.py` | Computed-style: backdrop-filter, rgba, blur orb, gradien, glow |
| 5. E2E | `tests/e2e.test.py` | Extension ASLI di Chromium (Load unpacked), popup `chrome.*` asli, badge via service worker |

Menjalankan lokal:

```bash
pip install -r tests/requirements.txt
python -m playwright install chromium
bash tests/run_all.sh
```

Uji E2E memuat extension sungguhan melalui `--load-extension` dan memetakan
`www.linkedin.com` ke server HTTPS lokal (sertifikat uji + `--host-resolver-rules`),
sehingga injeksi tema, popup, dan badge diuji pada URL asli LinkedIn tanpa perlu login.
Hasil uji (screenshot + JSON) tersimpan di `tests/artifacts/` (di-gitignore).

## Cara Kerja

![Arsitektur LinkeDark](docs/diagrams/arch.png)

```
[Popup] --toggle--> chrome.storage.sync {enabled, excluded}
                            |
       storage.onChanged    |    storage.onChanged
                            v
[Content Script] <---- event ----> [Background SW -> badge ON/OFF]
       |
       v  enabled && host tidak dikecualikan ?
  <html class="ldm-active">   ==>  dark.css aktif  ==>  LinkedIn gelap
```

Seluruh aturan `dark.css` di-scope pada selector `html.ldm-active`; content script hanya
menambah/melepas kelas itu. Perubahan pengaturan dipantau lewat `storage.onChanged`
sehingga toggle langsung berefek di semua tab terbuka tanpa reload.

Skema penyimpanan (`chrome.storage.sync`):

| Key | Tipe | Default | Makna |
|---|---|---|---|
| `enabled` | boolean | `true` | Status global tema |
| `excluded` | string[] | `[]` | Hostname yang dikecualikan (exact match) |

## Struktur Repo

```
LinkeDark/
├── manifest.json          # Konfigurasi MV3 (permissions: storage saja)
├── dark.css               # Tema — seluruh selector ter-scope html.ldm-active
├── shared.js              # Helper murni (dipakai 3 konteks + unit test)
├── content.js             # Pasang/lepas kelas tema per halaman LinkedIn
├── background.js          # Service worker: seed default + badge ON/OFF
├── popup/                 # Popup glassmorphism (html + css + js)
├── icons/                 # icon16/32/48/128.png
├── tests/                 # 5 lapis suite uji + fixture mock
│   ├── unit/  mock/  static.test.py  integration.test.py
│   ├── glass.test.py  e2e.test.py  run_all.sh  requirements.txt
├── docs/diagrams/         # Diagram arsitektur & sekuen
└── .github/workflows/     # CI (GitHub Actions)
```

## Palet Warna (Design Token)

| Token | Nilai | Peran |
|---|---|---|
| `--ldm-bg` | `#1b1f23` | Latar halaman |
| `--ldm-surface-1` | `#24292f` | Kartu utama |
| `--ldm-surface-2` | `#2b3138` | Dropdown/modal/input |
| `--ldm-border` | `#3a424b` | Garis |
| `--ldm-text-1` | `#e8eaed` | Teks utama (kontras 12,2:1 di atas kartu) |
| `--ldm-text-2` | `#b6bcc4` | Teks sekunder |
| `--ldm-accent` | `#0a66c2` | Biru identitas LinkedIn |
| `--ldm-link` | `#7ab5f7` | Link di atas permukaan gelap |

Seluruh pasangan teks utama/latar terukur ≥ 4,5:1 (WCAG AA) — diaudit otomatis
di lapisan integrasi.

## Troubleshooting

| Gejala | Penyebab | Solusi |
|---|---|---|
| Halaman tetap terang | Toggle OFF, atau host masuk daftar pengecualian | Cek popup; hapus chip host |
| Komponen baru masih terang | LinkedIn mengganti class pada redesign | Tambahkan selector baru di `dark.css` (selalu awali `html.ldm-active`) |
| Popup tak menampilkan "Halaman ini" | Tab aktif bukan LinkedIn (normal) | Buka tab LinkedIn dulu |
| Tema bertabrakan dengan dark mode native | Keduanya aktif bersamaan | Aman dipakai bersama; disarankan matikan dark mode native LinkedIn |

## Kompatibilitas

- **Browser:** Chrome 88+ (Manifest V3); juga kompatibel browser Chromium modern lain
  yang mendukung MV3.
- **Batasan:** LinkedIn kerap mengganti nama class internal — komponen baru yang belum
  tercakup `dark.css` dapat tampak terang sampai diperbarui; badge mencerminkan toggle
  global (bukan per-tab).

## Pengembangan

- Jalankan suite uji sebelum dan sesudah mengubah apa pun: `bash tests/run_all.sh`.
- Naikkan `version` di `manifest.json` (semver) dan catat di changelog tiap rilis.
- Changelog v1.0.0 — rilis awal: tema ter-scope kelas, toggle global, daftar
  pengecualian, quick-exclude, badge, popup glassmorphism, anti-FOUC, suite uji
  lima lapis (94 pemeriksaan).

## Lisensi

[MIT](LICENSE) © 2026 LinkeDark contributors
