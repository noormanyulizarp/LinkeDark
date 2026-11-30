#!/usr/bin/env node
/**
 * LinkeDark — unit test untuk shared.js (logika murni, tanpa DOM / chrome.*).
 * Jalankan: node tests/unit/shared.test.js
 */
'use strict';

const assert = require('assert');
const shared = require('../../shared.js');

let passed = 0, failed = 0;
function t(name, fn) {
  try { fn(); passed++; console.log(`[PASS] ${name}`); }
  catch (e) { failed++; console.log(`[FAIL] ${name} — ${e.message}`); }
}

// ---------------------------------------------------------------- normalizeHost
t('normalizeHost: URL lengkap + query -> hostname', () =>
  assert.strictEqual(shared.normalizeHost('https://WWW.LinkedIn.com/feed/?a=1'), 'www.linkedin.com'));
t('normalizeHost: host dengan port', () =>
  assert.strictEqual(shared.normalizeHost('recruiting.linkedin.com:8080'), 'recruiting.linkedin.com'));
t('normalizeHost: spasi + trailing slash', () =>
  assert.strictEqual(shared.normalizeHost('  JOBS.linkedin.com/ '), 'jobs.linkedin.com'));
t('normalizeHost: http tanpa path', () =>
  assert.strictEqual(shared.normalizeHost('http://linkedin.com'), 'linkedin.com'));
t('normalizeHost: string kosong', () => assert.strictEqual(shared.normalizeHost(''), ''));
t('normalizeHost: null/undefined -> string kosong', () => {
  assert.strictEqual(shared.normalizeHost(null), '');
  assert.strictEqual(shared.normalizeHost(undefined), '');
});

// ---------------------------------------------------------------- isLinkedInHost
t('isLinkedInHost: www.linkedin.com = true', () =>
  assert.strictEqual(shared.isLinkedInHost('www.linkedin.com'), true));
t('isLinkedInHost: linkedin.com = true', () =>
  assert.strictEqual(shared.isLinkedInHost('linkedin.com'), true));
t('isLinkedInHost: subdomain = true', () =>
  assert.strictEqual(shared.isLinkedInHost('jobs.linkedin.com'), true));
t('isLinkedInHost: domain jahat lookalike = false', () =>
  assert.strictEqual(shared.isLinkedInHost('linkedin.com.evil.io'), false));
t('isLinkedInHost: google.com = false', () =>
  assert.strictEqual(shared.isLinkedInHost('google.com'), false));
t('isLinkedInHost: kosong = false', () =>
  assert.strictEqual(shared.isLinkedInHost(''), false));

// ---------------------------------------------------------------- isExcluded
t('isExcluded: exact match = true', () =>
  assert.strictEqual(shared.isExcluded('www.linkedin.com', ['www.linkedin.com']), true));
t('isExcluded: beda case + protocol dinormalisasi', () =>
  assert.strictEqual(shared.isExcluded('https://WWW.LinkedIn.com/x', ['www.linkedin.com']), true));
t('isExcluded: host lain di daftar = false', () =>
  assert.strictEqual(shared.isExcluded('www.linkedin.com', ['recruiting.linkedin.com']), false));
t('isExcluded: list kosong = false', () =>
  assert.strictEqual(shared.isExcluded('www.linkedin.com', []), false));
t('isExcluded: list bukan array (korup) = false', () =>
  assert.strictEqual(shared.isExcluded('www.linkedin.com', 'www.linkedin.com'), false));
t('isExcluded: list null = false', () =>
  assert.strictEqual(shared.isExcluded('www.linkedin.com', null), false));

// ---------------------------------------------------------------- konstanta
t('DEFAULTS: enabled true, excluded []', () =>
  assert.deepStrictEqual(shared.DEFAULTS, { enabled: true, excluded: [] }));
t('PAGE_CLASS = ldm-active', () => assert.strictEqual(shared.PAGE_CLASS, 'ldm-active'));
t('STORAGE_AREA = sync', () => assert.strictEqual(shared.STORAGE_AREA, 'sync'));

console.log(`\nTotal: ${passed + failed} — lulus ${passed}, gagal ${failed}`);
process.exit(failed ? 1 : 0);
