/**
 * LinkedIn Dark Mode — Glass Edition
 * background.js — Manifest V3 service worker.
 *
 * Responsibilities:
 *  1. Seed the default settings on install (enabled: true, excluded: []).
 *  2. Keep the toolbar badge (ON / OFF) in sync with the global setting.
 *
 * The badge is global (it follows the main toggle), not per-tab.
 */
importScripts('shared.js');

(function (shared) {
  'use strict';

  var BADGE_ON = 'ON';
  var BADGE_OFF = 'OFF';
  var COLOR_ON = '#0a66c2';
  var COLOR_OFF = '#5b646e';

  function updateBadge(enabled) {
    chrome.action.setBadgeText({ text: enabled ? BADGE_ON : BADGE_OFF });
    chrome.action.setBadgeBackgroundColor({ color: enabled ? COLOR_ON : COLOR_OFF });
  }

  /** Seed defaults the first time the extension is installed (safe to re-run). */
  chrome.runtime.onInstalled.addListener(function () {
    chrome.storage[shared.STORAGE_AREA].get(shared.DEFAULTS, function (settings) {
      settings = settings || {};
      var next = {
        enabled: settings.enabled !== false,
        excluded: Array.isArray(settings.excluded) ? settings.excluded : []
      };
      chrome.storage[shared.STORAGE_AREA].set(next);
      updateBadge(next.enabled);
    });
  });

  /** Sync the badge every time the browser starts. */
  chrome.runtime.onStartup.addListener(function () {
    chrome.storage[shared.STORAGE_AREA].get(shared.DEFAULTS, function (settings) {
      updateBadge((settings || {}).enabled !== false);
    });
  });

  /** React instantly when the toggle is changed from the popup. */
  chrome.storage.onChanged.addListener(function (changes, area) {
    if (area !== shared.STORAGE_AREA) return;
    if (changes.enabled) {
      updateBadge(changes.enabled.newValue !== false);
    }
  });
})(self.LDMShared);
