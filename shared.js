/**
 * LinkedIn Dark Mode — Glass Edition
 * shared.js — pure helper yang dipakai content.js, popup.js, background.js,
 * dan juga dipakai oleh test harness Node (module.exports).
 *
 * File ini sengaja tidak menyentuh DOM atau chrome.* agar mudah diuji.
 */
(function (root) {
  'use strict';

  /** Area chrome.storage yang dipakai untuk menyimpan pengaturan. */
  var STORAGE_AREA = 'sync';

  /** Nilai default pengaturan. */
  var DEFAULTS = { enabled: true, excluded: [] };

  /** Kelas CSS pada <html> yang mengaktifkan seluruh tema gelap. */
  var PAGE_CLASS = 'ldm-active';

  /**
   * Normalisasi input host apa pun menjadi hostname bersih.
   * Contoh: "https://WWW.LinkedIn.com/feed/?x=1" -> "www.linkedin.com"
   */
  function normalizeHost(raw) {
    return String(raw == null ? '' : raw)
      .trim()
      .toLowerCase()
      .replace(/^https?:\/\//, '')
      .replace(/\/.*$/, '')
      .replace(/:\d+$/, '');
  }

  /** true bila host adalah linkedin.com atau salah satu subdomainnya. */
  function isLinkedInHost(host) {
    var h = normalizeHost(host);
    return h === 'linkedin.com' || h.slice(-13) === '.linkedin.com';
  }

  /** true bila host tercantum di daftar pengecualian (exact match setelah normalisasi). */
  function isExcluded(host, list) {
    var h = normalizeHost(host);
    if (!Array.isArray(list)) return false;
    for (var i = 0; i < list.length; i++) {
      if (normalizeHost(list[i]) === h) return true;
    }
    return false;
  }

  var api = {
    STORAGE_AREA: STORAGE_AREA,
    DEFAULTS: DEFAULTS,
    PAGE_CLASS: PAGE_CLASS,
    normalizeHost: normalizeHost,
    isLinkedInHost: isLinkedInHost,
    isExcluded: isExcluded
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
  root.LDMShared = api;
})(typeof self !== 'undefined' ? self : this);
