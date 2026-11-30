/**
 * LinkedIn Dark Mode — Glass Edition
 * shared.js — pure helpers used by content.js, popup.js, background.js,
 * and also by the Node test harness (module.exports).
 *
 * This file deliberately touches no DOM or chrome.* so it stays easy
 * to unit test.
 */
(function (root) {
  'use strict';

  /** chrome.storage area used to persist settings. */
  var STORAGE_AREA = 'sync';

  /** Default settings values. */
  var DEFAULTS = { enabled: true, excluded: [] };

  /** CSS class on <html> that turns on the entire dark theme. */
  var PAGE_CLASS = 'ldm-active';

  /**
   * Normalize any host-ish input into a clean hostname.
   * Example: "https://WWW.LinkedIn.com/feed/?x=1" -> "www.linkedin.com"
   */
  function normalizeHost(raw) {
    return String(raw == null ? '' : raw)
      .trim()
      .toLowerCase()
      .replace(/^https?:\/\//, '')
      .replace(/\/.*$/, '')
      .replace(/:\d+$/, '');
  }

  /** true when host is linkedin.com or one of its subdomains. */
  function isLinkedInHost(host) {
    var h = normalizeHost(host);
    return h === 'linkedin.com' || h.slice(-13) === '.linkedin.com';
  }

  /** true when the host is on the exclusion list (exact match after normalization). */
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
