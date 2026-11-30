/**
 * LinkedIn Dark Mode — Glass Edition
 * background.js — service worker Manifest V3.
 *
 * Tanggung jawab:
 *  1. Seed pengaturan default saat instalasi (enabled: true, excluded: []).
 *  2. Menjaga badge toolbar (ON / OFF) sinkron dengan pengaturan global.
 *
 * Badge bersifat global (mengikuti toggle utama), bukan per-tab.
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

  /** Seed default saat pertama kali dipasang (aman dipanggil berulang). */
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

  /** Sinkronkan badge setiap kali browser dinyalakan. */
  chrome.runtime.onStartup.addListener(function () {
    chrome.storage[shared.STORAGE_AREA].get(shared.DEFAULTS, function (settings) {
      updateBadge((settings || {}).enabled !== false);
    });
  });

  /** Reaksi instan saat toggle diubah dari popup. */
  chrome.storage.onChanged.addListener(function (changes, area) {
    if (area !== shared.STORAGE_AREA) return;
    if (changes.enabled) {
      updateBadge(changes.enabled.newValue !== false);
    }
  });
})(self.LDMShared);
