/**
 * LinkedIn Dark Mode — Glass Edition
 * popup.js — logika UI popup glassmorphism.
 *
 * Komunikasi: TIDAK ada pesan langsung ke content script. Semua state lewat
 * chrome.storage.sync, dan content script mendengarkan storage.onChanged.
 * Ini membuat popup, halaman LinkedIn, dan badge selalu sinkron tanpa
 * permission tambahan (tidak perlu "tabs" permission: host_permissions
 * linkedin.com sudah cukup untuk membaca URL tab aktif LinkedIn).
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
    // Saklar + pill status
    $('toggleSwitch').setAttribute('aria-checked', String(state.enabled));
    var pill = $('statusPill');
    pill.textContent = state.enabled ? 'Aktif' : 'Nonaktif';
    pill.classList.toggle('is-on', state.enabled);
    pill.classList.toggle('is-off', !state.enabled);

    // Chip pengecualian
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
    x.setAttribute('aria-label', 'Hapus ' + host + ' dari daftar');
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
    btn.textContent = excluded ? 'Aktifkan di sini' : 'Kecualikan situs ini';
    btn.classList.toggle('is-excluded', excluded);
  }

  /* ---------- aksi ---------- */

  function toggleTheme() {
    state.enabled = !state.enabled;
    writeSettings(function () {
      render();
      toast(state.enabled ? 'Mode gelap aktif' : 'Mode gelap nonaktif');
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
      toast('Masukkan nama host terlebih dahulu', true);
      return;
    }
    if (!shared.isLinkedInHost(host)) {
      toast('Hanya linkedin.com dan subdomainnya yang didukung', true);
      return;
    }
    if (shared.isExcluded(host, state.excluded)) {
      toast(host + ' sudah ada di daftar', true);
      return;
    }
    state.excluded.push(host);
    writeSettings(function () {
      $('hostInput').value = '';
      render();
      toast(host + ' dikecualikan — tema mati di sana');
    });
  }

  function removeHost(host) {
    var target = shared.normalizeHost(host);
    state.excluded = state.excluded.filter(function (h) {
      return shared.normalizeHost(h) !== target;
    });
    writeSettings(function () {
      render();
      toast(target + ' dihapus dari daftar');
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

  /* ---------- event ---------- */

  $('toggleSwitch').addEventListener('click', toggleTheme);

  $('addForm').addEventListener('submit', function (event) {
    event.preventDefault();
    addHost($('hostInput').value);
  });

  $('siteExcludeBtn').addEventListener('click', toggleSiteExclusion);

  /* ---------- sinkronisasi eksternal ---------- */

  // Perubahan dari tempat lain (mis. popup lain / halaman LinkedIn) tetap tercermin.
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
