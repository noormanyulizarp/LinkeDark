/**
 * LinkedIn Dark Mode — Glass Edition
 * content.js — runs on every linkedin.com page.
 *
 * How it works:
 *  1. manifest.json injects dark.css declaratively. Every CSS rule is scoped
 *     to the "html.ldm-active" selector, so without that class the CSS has
 *     no effect at all.
 *  2. content.js adds / removes the "ldm-active" class on <html> according
 *     to the settings (enabled + exclusion list).
 *  3. run_at: "document_start" makes sure the class is in place BEFORE the
 *     first render, so there is no light-theme flash (FOUC).
 *  4. storage.onChanged lets popup toggles take effect without a reload.
 */
(function (shared) {
  'use strict';

  var PAGE_CLASS = shared.PAGE_CLASS;

  /** Add / remove the theme class based on the settings. */
  function apply(enabled, excluded) {
    var host = location.hostname;
    var active = enabled !== false && !shared.isExcluded(host, excluded);
    document.documentElement.classList.toggle(PAGE_CLASS, active);
  }

  /** Read the latest settings from chrome.storage, then apply them. */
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
