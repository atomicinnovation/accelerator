const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const SKILL = path.join(__dirname, '..');
const PROFILER = path.join(SKILL, 'scripts', 'profile_review.js');
const BASELINE = path.join(SKILL, 'evals', 'baselines', 'pr-250');

const START = Date.parse('2026-11-26T10:00:00.000Z');
const at = minutes => new Date(START + minutes * 60 * 1000).toISOString();

const CONTENT = {
  pr: { number: 9, head: 'h'.repeat(40) },
  layers: [
    { id: 'tests', label: 'Tests', match: ['(^|/)tests/'] },
    { id: 'prod', label: 'Production code', fallback: true },
  ],
  files: [
    { path: 'src/a.rs', layer: 'prod', risk: 'high', add: 400, del: 0 },
    { path: 'src/b.rs', layer: 'prod', risk: 'low', add: 50, del: 0 },
    { path: 'src/c.rs', layer: 'prod', risk: 'low', add: 50, del: 0 },
  ],
};

const exported = records => records.map((data, version) => ({ id: data.target, data, updatedAt: data.updatedAt, version }));
const RECORDS = exported([
  { target: 'design:d1', kind: 'design', status: 'agree', updatedAt: at(0) },
  { target: 'stop:s1', kind: 'stop', status: 'ok', where: 'src/a.rs:1-100', claimed: ['new:1-100'], updatedAt: at(10) },
  { target: 'stop:s2', kind: 'stop', status: 'ok', where: 'src/a.rs:101-300', claimed: ['new:101-300'], updatedAt: at(40) },
  { target: 'file:src/b.rs', kind: 'file', status: 'ok', claimed: ['new:1-50'], updatedAt: at(41) },
  { target: 'file:src/c.rs', kind: 'file', status: 'ok', claimed: ['new:1-50'], updatedAt: at(41) },
  { target: 'lines:tests/gone.rs', kind: 'lines', status: 'marked', lines: ['new:1-60'], updatedAt: at(42) },
]);

function written(files) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'profile-review-'));
  return Object.entries(files).map(([name, body]) => {
    const file = path.join(dir, name);
    fs.writeFileSync(file, typeof body === 'string' ? body : JSON.stringify(body));
    return file;
  });
}

const profiled = (...args) => spawnSync(process.execPath, [PROFILER, ...args], { encoding: 'utf8' });

test('the profiler prints the review’s sittings, its pace by layer and the lines confirmed in bulk', () => {
  const run = profiled(...written({ 'content.json': CONTENT, 'records.json': RECORDS }));

  assert.equal(run.status, 0, run.stderr);
  assert.match(run.stdout, /## Sittings/);
  assert.match(run.stdout, /\| Production code \| 400 \| 300 \| 0\.67 \| 450 \|/);
  assert.match(run.stdout, /## Bulk cutoff sensitivity/);
  assert.match(run.stdout, /\| 26 Nov 10:41:00 \| 2 \| 100 \|/);
});

test('the profiler writes the same profile as JSON when asked', () => {
  const run = profiled(...written({ 'content.json': CONTENT, 'records.json': RECORDS }), '--json');

  const profile = JSON.parse(run.stdout);
  assert.equal(profile.records, 6);
  assert.equal(profile.sittings.length, 1);
  assert.deepEqual(
    [profile.totals.read, profile.totals.paced, profile.totals.confirmed, profile.totals.untimed],
    [460, 300, 160, 0],
  );
  assert.equal(profile.byLayer.prod.linesPerHour, 450);
  assert.deepEqual(profile.confirmedGestures.map(gesture => gesture.records), [2]);
});

test('the profiler places a path the deck no longer lists by its layer’s rules', () => {
  const run = profiled(...written({ 'content.json': CONTENT, 'records.json': RECORDS }), '--json');

  assert.equal(JSON.parse(run.stdout).byLayer.tests.read, 60);
});

test('the profiler reads records kept in the browser as well as records exported from the store', () => {
  const kept = Object.fromEntries(RECORDS.map(entry => [entry.data.target, entry.data]));

  const fromStore = profiled(...written({ 'content.json': CONTENT, 'records.json': RECORDS }), '--json');
  const fromBrowser = profiled(...written({ 'content.json': CONTENT, 'records.json': kept }), '--json');

  assert.equal(fromBrowser.stdout, fromStore.stdout);
});

const RENAMED = { ...CONTENT, targetRenames: { 'stop:s1': 'passage:s1', 'stop:s2': 'passage:s2' } };

test('the profiler reads a stop verdict and its passage copy as one verdict, given when the stop verdict was', () => {
  const copied = exported([
    ...RECORDS.map(entry => entry.data),
    { target: 'passage:s1', kind: 'passage', status: 'ok', where: 'src/a.rs:1-100', claimed: ['new:1-100'], updatedAt: at(300) },
  ]);

  const before = JSON.parse(profiled(...written({ 'content.json': RENAMED, 'records.json': RECORDS }), '--json').stdout);
  const after = JSON.parse(profiled(...written({ 'content.json': RENAMED, 'records.json': copied }), '--json').stdout);

  assert.equal(after.records, 6);
  assert.deepEqual(after.sittings, before.sittings);
  assert.deepEqual(after.totals, before.totals);
});

test('the profiler reads an old export of stop verdicts through their passages', () => {
  const claimless = exported(RECORDS.map(({ data: { where, ...data } }) => data));
  const chapters = [{ id: 'c', passages: [
    { id: 's1', file: 'src/a.rs', start: 1, end: 100 }, { id: 's2', file: 'src/a.rs', start: 101, end: 300 },
  ] }];

  const report = JSON.parse(profiled(...written({ 'content.json': { ...RENAMED, chapters }, 'records.json': claimless }), '--json').stdout);

  assert.equal(report.byLayer.prod.read, 400);
});

test('the profiler refuses records it cannot read, naming the file', () => {
  const [content, records] = written({ 'content.json': CONTENT, 'records.json': 'not json' });

  const run = profiled(content, records);

  assert.equal(run.status, 2);
  assert.ok(run.stderr.includes(records), run.stderr);
});

test('the profiler says how to call it when it is not given both files', () => {
  const run = profiled();

  assert.equal(run.status, 2);
  assert.match(run.stderr, /usage: profile_review\.js/);
});

const SECOND = 1000;
const span = (route, item, startMinutes, seconds) => ({ route, item, from: at(startMinutes), activeMs: seconds * SECOND });
const VISIT = { visit: 'v1', head: 'h'.repeat(40), spans: [
  span('files', 'file:src/b.rs', 40, 30),
  span('tour-c1', 'stop:s1', 5, 300),
  span('tour-c1', 'stop:s9', 15, 120),
  span('decisions', 'design:d2', 20, 45),
  span('map', null, 25, 600),
  span('decisions', 'peek:term:Ledger', 21, 10),
] };
const ACTIVITY_EXPORTED = [{ id: 'v1', data: VISIT }];

test('with activity, the profile adds dwell by view and the items opened but not marked', () => {
  const [content, records, activity] = written({ 'content.json': CONTENT, 'records.json': RECORDS, 'activity.json': ACTIVITY_EXPORTED });

  const markdown = profiled(content, records, '--activity', activity);
  const report = JSON.parse(profiled(content, records, '--activity', activity, '--json').stdout);

  assert.equal(markdown.status, 0, markdown.stderr);
  assert.match(markdown.stdout, /## Active time from activity/);
  assert.match(markdown.stdout, /## Dwell by view\n[\s\S]*\| map \| 10 min \|/);
  assert.match(markdown.stdout, /\| files \| 30 s \|/);
  assert.match(markdown.stdout, /## Opened but not marked\n[\s\S]*\| stop:s9 \| 2 min \|/);
  assert.equal(report.activity.activeMs, 1105 * SECOND);
  assert.deepEqual(report.activity.byRoute, { files: 30000, 'tour-c1': 420000, decisions: 55000, map: 600000 });
  assert.deepEqual(report.activity.openedNotMarked.map(each => each.item), ['stop:s9', 'design:d2']);
});

test('a passage opened but not marked is named by its title in the deck', () => {
  const chapters = [{ id: 'c1', title: 'The slot', passages: [{ id: 'c1-p1', title: 'Hold the slot' }] }];
  const visit = { visit: 'v1', head: 'h'.repeat(40), spans: [span('tour-c1', 'passage:c1-p1', 5, 300)] };
  const [content, records, activity] = written({
    'content.json': { ...CONTENT, chapters }, 'records.json': RECORDS, 'activity.json': [visit],
  });

  const report = JSON.parse(profiled(content, records, '--activity', activity, '--json').stdout);

  assert.deepEqual(report.activity.openedNotMarked.map(each => each.label), ['Hold the slot']);
});

test('activity in the db export shape and in the browser’s shape read the same', () => {
  const [content, records, exportedFile, keptFile] = written({
    'content.json': CONTENT, 'records.json': RECORDS, 'exported.json': ACTIVITY_EXPORTED, 'kept.json': [VISIT],
  });

  const fromStore = profiled(content, records, '--activity', exportedFile, '--json');
  const fromBrowser = profiled(content, records, '--activity', keptFile, '--json');

  assert.equal(fromStore.status, 0, fromStore.stderr);
  assert.equal(fromBrowser.stdout, fromStore.stdout);
});

test('records copied from the page with their activity give the same profile as the two files apart', () => {
  const [content, copied, records, activity] = written({
    'content.json': CONTENT, 'copied.json': { reviews: RECORDS, activity: ACTIVITY_EXPORTED },
    'records.json': RECORDS, 'activity.json': ACTIVITY_EXPORTED,
  });

  const together = profiled(content, copied, '--json');
  const apart = profiled(content, records, '--activity', activity, '--json');

  assert.equal(together.status, 0, together.stderr);
  assert.equal(together.stdout, apart.stdout);
});

test('a profile without activity says nothing of it', () => {
  const run = profiled(...written({ 'content.json': CONTENT, 'records.json': { reviews: RECORDS, activity: [] } }), '--json');

  assert.equal(JSON.parse(run.stdout).activity, undefined);
});

test('the #250 baseline profile is what the profiler makes of the #250 records', () => {
  const inputs = [path.join(BASELINE, 'content.json'), path.join(BASELINE, 'reviews.json')];

  assert.equal(profiled(...inputs).stdout, fs.readFileSync(path.join(BASELINE, 'profile.md'), 'utf8'));
  assert.equal(profiled(...inputs, '--json').stdout, fs.readFileSync(path.join(BASELINE, 'profile.json'), 'utf8'));
});
