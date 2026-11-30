/**
 * LinkedIn Dark Mode — Glass Edition
 * content.js — berjalan di setiap halaman linkedin.com.
 *
 * Cara kerja:
 *  1. manifest.json menyuntikkan dark.css secara deklaratif. Semua aturan CSS
 *     di-scope pada selector "html.ldm-active" sehingga tanpa kelas itu CSS
 *     tersebut tidak berefek sama sekali.
 *  2. content.js menambah / melepas kelas "ldm-active" pada <html> sesuai
 *     pengaturan (enabled + daftar pengecualian).
 *  3. run_at: "document_start" memastikan kelas terpasang SEBELUM render
 *     pertama sehingga tidak ada kedipan tema terang (FOUC).
 *  4. storage.onChanged membuat toggle dari popup langsung berefek tanpa reload.
 */
(function (shared) {
  'use strict';

  var PAGE_CLASS = shared.PAGE_CLASS;

  /** Pasang / lepas kelas tema berdasarkan pengaturan. */
  function apply(enabled, excluded) {
    var host = location.hostname;
    var active = enabled !== false && !shared.isExcluded(host, excluded);
    document.documentElement.classList.toggle(PAGE_CLASS, active);
  }

  /** Baca pengaturan terbaru dari chrome.storage lalu terapkan. */
  function pull() {
    chrome.storage[shared.STORAGE_AREA].get(shared.DEFAULTS, function (settings) {
      settings = settings || {};
      apply(settings.enabled, settings.excluded);
    });
  }

  chrome.storage.onChanged.addListener(function (changes, area) {
    if (area !== shared.STORAGE_AREA) return;
    pull();
  });

  pull();
})(self.LDMShared);
