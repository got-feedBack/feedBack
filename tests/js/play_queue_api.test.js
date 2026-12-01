// Source-level guards for the playQueue extension API (feedBack#1095):
// add, remove, reorder, peek. These lock in the contract by inspecting
// the source rather than executing it (same pattern as the other highway
// and session tests in this dir).

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const appJs = path.join(__dirname, '..', '..', 'static', 'app.js');

function appSource() {
    return fs.readFileSync(appJs, 'utf8');
}

function extractBlock(src, header) {
    const start = src.indexOf(header);
    if (start === -1) throw new Error('block not found: ' + header);
    // Find the closing of the IIFE: the last "})();" before the next top-level
    // statement.
    const iifeEnd = src.indexOf('})();', start);
    if (iifeEnd === -1) throw new Error('IIFE end not found after: ' + header);
    return src.slice(start, iifeEnd);
}

test('playQueue exposes add, remove, reorder, peek (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    // All four new methods must be in the returned object.
    assert.match(block, /add\s*:\s*add/, 'add must be exposed');
    assert.match(block, /remove\s*:\s*remove/, 'remove must be exposed');
    assert.match(block, /reorder\s*:\s*reorder/, 'reorder must be exposed');
    assert.match(block, /peek\s*:\s*peek/, 'peek must be exposed');
});

test('add appends files after the current position (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    // The function must filter Boolean and handle both active and empty queues.
    assert.match(block, /function\s+add\s*\(\s*files\s*,\s*opts\s*\)/, 'add must take files and opts');
    assert.match(block, /files\s*=\s*\(files\s*\|\|\s*\[\]\)\s*\.filter\s*\(\s*Boolean\s*\)/, 'add must filter falsy entries');
    // Insert after current: idx + 1.
    assert.match(block, /const\s+at\s*=\s*idx\s*\+\s*1/, 'add must insert after the current song (idx+1)');
});

test('remove adjusts idx when removing before the current position (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    assert.match(block, /function\s+remove\s*\(\s*i\s*\)/, 'remove must take an index');
    // Must splice from list and arrangements.
    assert.match(block, /list\.splice\s*\(\s*i\s*,\s*1\s*\)/, 'remove must splice from list');
    assert.match(block, /arrangements\.splice\s*\(\s*i\s*,\s*1\s*\)/, 'remove must splice from arrangements');
    // Must adjust idx when i < idx.
    assert.match(block, /if\s*\(\s*i\s*<\s*idx\s*\)\s*idx--/, 'remove must decrement idx when removing before current');
});

test('reorder moves entries and adjusts idx (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    assert.match(block, /function\s+reorder\s*\(\s*from\s*,\s*to\s*\)/, 'reorder must take from and to');
    // Must validate bounds.
    assert.match(block, /if\s*\(\s*from\s*<\s*0\s*\|\|\s*from\s*>=\s*list\.length\s*\)\s*return\s+false/, 'reorder must validate from bounds');
    assert.match(block, /if\s*\(\s*to\s*<\s*0\s*\|\|\s*to\s*>\s*list\.length\s*\)\s*return\s+false/, 'reorder must validate to bounds');
    // Must adjust idx when the move crosses the current position.
    assert.match(block, /if\s*\(\s*from\s*===\s*idx\s*\)\s*idx\s*=\s*to/, 'reorder must set idx=to when moving the current entry');
});

test('peek returns the next N queue entries (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    assert.match(block, /function\s+peek\s*\(\s*count\s*\)/, 'peek must take a count');
    // Must default to 10.
    assert.match(block, /count\s*=\s*count\s*\|\|\s*10/, 'peek must default count to 10');
    // Must start after the current position.
    assert.match(block, /for\s*\(\s*let\s+i\s*=\s*idx\s*\+\s*1\s*;\s*i\s*<\s*end/, 'peek must start after idx');
    // Must return filename, index, total.
    assert.match(block, /filename:\s*list\[i\]/, 'peek entries must include filename');
    assert.match(block, /index:\s*i/, 'peek entries must include index');
    assert.match(block, /total:\s*list\.length/, 'peek entries must include total');
});

test('arrangement pinning: unpinned slots inherit the last-played arrangement (feedBack#1095)', () => {
    const src = appSource();
    const block = extractBlock(src, 'window.feedBack.playQueue = (function () {');
    // Must track _lastArrangement.
    assert.match(block, /let\s+_lastArrangement\s*=\s*null/, 'must track _lastArrangement');
    // Must check for nullish (not falsy) since 0 is a valid arrangement index.
    assert.match(block, /pinned\s*!=\s*null/, 'must use nullish check (0 is valid)');
    // Must reset on clear.
    assert.match(block, /function\s+clear\s*\(\s*\)\s*\{[^}]*_lastArrangement\s*=\s*null/, 'clear must reset _lastArrangement');
});
