/**
 * LinkedIn Dark Mode — Glass Edition
 * popup.js — the glassmorphism popup UI logic.
 *
 * Communication: there are NO direct messages to the content script. All state
 * flows through chrome.storage.sync, and the content script listens to
 * storage.onChanged. This keeps the popup, LinkedIn pages, and the badge in
 * sync without extra permissions (no "tabs" permission needed:
 * host_permissions for linkedin.com is enough to read the active tab's URL
 * when it is a LinkedIn page).
 */
(function (shared) {
  'use strict';

  var state = { enabled: true, excluded: [] };
  var currentHost = null;
  var toastTimer = null;

  function $(id) { return document.getElementById(id); }

  function readSettings(cb) {
    chrome.storage[shared.STORAGE_AREA].get(shared.DEFAULTS, function (settings) {
      settings = settings || {};
      cb({
        enabled: settings.enabled !== false,
        excluded: Array.isArray(settings.excluded) ? settings.excluded : []
      });
    });
  }

  function writeSettings(cb) {
    chrome.storage[shared.STORAGE_AREA].set(state, function () { cb(); });
  }

  /* ---------- render ---------- */

  function render() {
    // Switch + status pill
    $('toggleSwitch').setAttribute('aria-checked', String(state.enabled));
    var pill = $('statusPill');
    pill.textContent = state.enabled ? 'Active' : 'Inactive';
    pill.classList.toggle('is-on', state.enabled);
    pill.classList.toggle('is-off', !state.enabled);

    // Exclusion chips
    var list = state.excluded;
    $('exclCount').textContent = String(list.length);
    var ul = $('chipList');
    ul.textContent = '';
    list.forEach(function (host) {
      ul.appendChild(buildChip(host));
    });
    $('emptyMsg').style.display = list.length ? 'none' : '';

    renderSiteCard();
  }

  function buildChip(host) {
    var li = document.createElement('li');
    li.className = 'chip';

    var label = document.createElement('span');
    label.className = 'chip-label';
    label.textContent = host;

    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'chip-x';
    x.textContent = '\u00d7';
    x.setAttribute('aria-label', 'Remove ' + host + ' from the list');
    x.addEventListener('click', function () { removeHost(host); });

    li.appendChild(label);
    li.appendChild(x);
    return li;
  }

  function renderSiteCard() {
    var card = $('siteCard');
    if (!currentHost || !shared.isLinkedInHost(currentHost)) {
      card.hidden = true;
      return;
    }
    card.hidden = false;
    $('siteHost').textContent = currentHost;
    var excluded = shared.isExcluded(currentHost, state.excluded);
    var btn = $('siteExcludeBtn');
    btn.textContent = excluded ? 'Enable here' : 'Exclude this site';
    btn.classList.toggle('is-excluded', excluded);
  }

  /* ---------- actions ---------- */

  function toggleTheme() {
    state.enabled = !state.enabled;
    writeSettings(function () {
      render();
      toast(state.enabled ? 'Dark mode on' : 'Dark mode off');
    });
  }

  function toggleSiteExclusion() {
    if (!currentHost) return;
    if (shared.isExcluded(currentHost, state.excluded)) {
      removeHost(currentHost);
    } else {
      addHost(currentHost);
    }
  }

  function addHost(raw) {
    var host = shared.normalizeHost(raw);
    if (!host) {
      toast('Enter a host name first', true);
      return;
    }
    if (!shared.isLinkedInHost(host)) {
      toast('Only linkedin.com and its subdomains are supported', true);
      return;
    }
    if (shared.isExcluded(host, state.excluded)) {
      toast(host + ' is already on the list', true);
      return;
    }
    state.excluded.push(host);
    writeSettings(function () {
      $('hostInput').value = '';
      render();
      toast(host + ' excluded — the theme is off there');
    });
  }

  function removeHost(host) {
    var target = shared.normalizeHost(host);
    state.excluded = state.excluded.filter(function (h) {
      return shared.normalizeHost(h) !== target;
    });
    writeSettings(function () {
      render();
      toast(target + ' removed from the list');
    });
  }

  function toast(message, isError) {
    var el = $('toast');
    el.textContent = message;
    el.className = 'toast show' + (isError ? ' error' : '');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      el.className = 'toast' + (isError ? ' error' : '');
    }, 2100);
  }

  /* ---------- events ---------- */

  $('toggleSwitch').addEventListener('click', toggleTheme);

  $('addForm').addEventListener('submit', function (event) {
    event.preventDefault();
    addHost($('hostInput').value);
  });

  $('siteExcludeBtn').addEventListener('click', toggleSiteExclusion);

  /* ---------- external sync ---------- */

  // Changes made elsewhere (other popup instances / the LinkedIn page) are still reflected.
  chrome.storage.onChanged.addListener(function (changes, area) {
    if (area !== shared.STORAGE_AREA) return;
    readSettings(function (next) {
      state = next;
      render();
    });
  });

  /* ---------- init ---------- */

  readSettings(function (next) {
    state = next;
    render();
  });

  chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
    var tab = tabs && tabs[0];
    if (!tab || !tab.url) { render(); return; }
    try {
      currentHost = shared.normalizeHost(new URL(tab.url).hostname);
    } catch (err) {
      currentHost = null;
    }
    render();
  });
})(self.LDMShared);
