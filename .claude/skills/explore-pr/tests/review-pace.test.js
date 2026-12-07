const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const ReviewPace = require(path.join(__dirname, '..', 'assets', 'review-pace.js'));

const START = Date.parse('2026-11-26T10:00:00.000Z');
const MINUTE = 60 * 1000;
const at = minutes => new Date(START + minutes * MINUTE).toISOString();

const record = (target, minutes, fields = {}) => ({ target, kind: target.split(':')[0], status: 'ok', updatedAt: at(minutes), ...fields });
const span = (first, last) => `new:${first}-${last}`;

const layerOf = filePath => (filePath.startsWith('tests/') ? 'tests' : 'prod');
const noClaims = () => undefined;
const reading = { claimOf: noClaims, layerOf };

const readingOf = (records, options = reading) => ReviewPace.gestures(records, options).filter(gesture => gesture.lines);

test('a sitting ends where the reviewer stopped saving for more than 45 minutes', () => {
  const records = [record('design:a', 0), record('design:b', 10), record('design:c', 70)];

  assert.equal(ReviewPace.sittings(records).length, 2);
  assert.equal(ReviewPace.profile(records, reading).activeMs, 10 * MINUTE);
});

test('records exported from the store and records kept in the browser read the same', () => {
  const kept = { 'stop:a': record('stop:a', 0), 'file:b': record('file:b', 5) };
  const exported = Object.entries(kept).map(([id, data], version) => ({ id, data, updatedAt: data.updatedAt, version }));

  assert.deepEqual(ReviewPace.recordsOf(exported), ReviewPace.recordsOf(kept));
  assert.equal(ReviewPace.recordsOf(exported).length, 2);
});

test('a line is read once, by the first verdict that claims it', () => {
  const [, file] = readingOf([
    record('stop:a', 0, { where: 'src/a.rs:1-40', claimed: [span(1, 40)] }),
    record('file:src/a.rs', 20, { claimed: [span(1, 100)] }),
  ]);

  assert.equal(file.lines, 60);
});

test('a stop’s lines are placed by where it was read, not by the deck it is opened in', () => {
  const claimOf = target => (target === 'stop:x' ? { path: 'tests/moved.rs', by: { target } } : undefined);

  const [stop] = readingOf([record('stop:x', 0, { where: 'src/a.rs:5-9', claimed: [span(5, 9)] })], { claimOf, layerOf });

  assert.deepEqual(stop.byLayer, { prod: 5 });
});

test('a commit verdict’s lines are placed in each file it claims', () => {
  const [commit] = readingOf([record('commit:c1', 0, {
    claimed: [{ path: 'src/a.rs', lines: [span(1, 3)] }, { path: 'tests/a.rs', lines: [span(1, 2)] }],
  })]);

  assert.deepEqual(commit.byLayer, { prod: 3, tests: 2 });
});

test('a line mark’s lines are placed in the file it marks', () => {
  const [marks] = readingOf([record('lines:tests/a.rs', 0, { lines: ['new:4-6', 'old:2'] })]);

  assert.deepEqual(marks.byLayer, { tests: 4 });
});

test('a record with no verdict reads nothing: a note alone, or a verdict taken back', () => {
  const found = readingOf([
    record('stop:a', 0, { status: '', note: 'look again', where: 'src/a.rs:1-10', claimed: [span(1, 10)] }),
    record('file:src/b.rs', 5, { status: '', claimed: [span(1, 20)] }),
    record('lines:src/c.rs', 9, { status: '', lines: [] }),
  ]);

  assert.deepEqual(found, []);
});

test('the time a verdict took runs from the previous verdict that read lines in the same sitting', () => {
  const [, second] = readingOf([
    record('stop:a', 0, { where: 'src/a.rs:1-10', claimed: [span(1, 10)] }),
    record('finding:f1', 5),
    record('stop:b', 10, { where: 'src/a.rs:11-110', claimed: [span(11, 110)] }),
  ]);

  assert.equal(second.intervalMs, 10 * MINUTE);
  assert.equal(second.reading, 'paced');
});

test('the first verdict of a sitting has no measurable time and is counted as read but not paced', () => {
  const records = [record('stop:a', 0, { where: 'src/a.rs:1-10', claimed: [span(1, 10)] })];

  const [first] = readingOf(records);
  const { totals } = ReviewPace.profile(records, reading);

  assert.equal(first.reading, 'untimed');
  assert.equal(totals.read, 10);
  assert.equal(totals.untimed, 10);
  assert.equal(totals.paced, 0);
});

test('verdicts given together in one gesture are confirmed, not paced', () => {
  const [, together] = readingOf([
    record('stop:a', 0, { where: 'src/a.rs:1-10', claimed: [span(1, 10)] }),
    record('file:src/b.rs', 30, { claimed: [span(1, 20)] }),
    record('file:src/c.rs', 30, { claimed: [span(1, 20)] }),
  ]);

  assert.equal(together.records, 2);
  assert.equal(together.reading, 'confirmed');
});

test('a verdict faster than the bulk cutoff is confirmed, not paced', () => {
  const [, quick] = readingOf([
    record('stop:a', 0, { where: 'src/a.rs:1-10', claimed: [span(1, 10)] }),
    record('file:src/b.rs', 2, { claimed: [span(1, 200)] }),
  ]);

  assert.equal(quick.reading, 'confirmed');
});

test('a verdict on a bulk passage is confirmed whatever its pace', () => {
  const opening = record('design:a', 0);
  const slow = (target, fields) => record(target, 30, { where: 'src/a.rs:1-10', claimed: [span(1, 10)], ...fields });
  const claimOf = target => (target === 'passage:routine' ? { path: 'src/a.rs', by: { target, confirms: true } } : undefined);

  const [ofKind] = readingOf([opening, slow('passage:p1', { kind: 'bulk' })]);
  const [ofClaim] = readingOf([opening, slow('passage:routine')], { claimOf, layerOf });

  assert.equal(ofKind.reading, 'confirmed');
  assert.equal(ofClaim.reading, 'confirmed');
});

test('pace is reported for a layer only once it has 100 paced lines over 10 minutes', () => {
  const paceAfter = (lines, minutes) => ReviewPace.profile([
    record('design:a', 0),
    record('stop:a', minutes, { where: 'src/a.rs:1', claimed: [span(1, lines)] }),
  ], reading).byLayer.prod.linesPerHour;

  assert.equal(paceAfter(99, 20), null);
  assert.equal(paceAfter(100, 9), null);
  assert.equal(paceAfter(100, 10), 600);
});

test('pace is total lines over total hours, not an average of rates', () => {
  const { byLayer, totals } = ReviewPace.profile([
    record('design:a', 0),
    record('stop:a', 10, { where: 'src/a.rs:1', claimed: [span(1, 100)] }),
    record('stop:b', 50, { where: 'src/a.rs:101', claimed: [span(101, 400)] }),
  ], reading);

  assert.equal(byLayer.prod.linesPerHour, 480);
  assert.equal(totals.linesPerHour, 480);
  assert.equal(byLayer.prod.pacedMs, 50 * MINUTE);
});

test('a paced verdict’s time is shared between layers by the lines it read in each', () => {
  const { byLayer } = ReviewPace.profile([
    record('design:a', 0),
    record('commit:c1', 40, {
      claimed: [{ path: 'src/a.rs', lines: [span(1, 300)] }, { path: 'tests/a.rs', lines: [span(1, 100)] }],
    }),
  ], reading);

  assert.equal(byLayer.prod.pacedMs, 30 * MINUTE);
  assert.equal(byLayer.tests.pacedMs, 10 * MINUTE);
});

test('the profile says how the pace moves with the bulk cutoff', () => {
  const { sensitivity } = ReviewPace.profile([
    record('design:a', 0),
    record('stop:a', 10, { where: 'src/a.rs:1', claimed: [span(1, 300)] }),
    record('stop:b', 20, { where: 'src/a.rs:301', claimed: [span(301, 400)] }),
  ], reading);

  assert.deepEqual(sensitivity.map(row => [row.cutoff, row.pacedLines]), [[1500, 100], [3000, 400], [5000, 400], [Infinity, 400]]);
  assert.equal(sensitivity[0].linesPerHour, 600);
  assert.equal(sensitivity[1].linesPerHour, 1200);
});

test('a layer’s pace is kept only where it was measured', () => {
  const profiled = ReviewPace.profile([
    record('design:a', 0),
    record('stop:a', 10, { where: 'src/a.rs:1', claimed: [span(1, 100)] }),
    record('stop:b', 11, { where: 'tests/a.rs:1', claimed: [span(1, 10)] }),
  ], reading);

  assert.deepEqual(ReviewPace.paceByLayer(profiled), { prod: 600 });
});

const highRisk = { path: 'src/a.rs', layer: 'prod', risk: 'high', add: 300, del: 100 };

test('hours left use the reviewer’s pace for a layer where there is one, and the planning rate for the file’s risk where there is not', () => {
  const halfRead = () => 0.5;

  assert.equal(ReviewPace.hoursLeft([highRisk], halfRead, { prod: 800 }), 0.25);
  assert.equal(ReviewPace.hoursLeft([highRisk], halfRead, { tests: 800 }), 1);
  assert.equal(ReviewPace.hoursLeft([{ ...highRisk, risk: undefined }], halfRead, {}), 0.04);
});

test('hours left keep inline tests at the low planning rate until the layer has a pace', () => {
  const withInlineTests = { ...highRisk, testLines: 200 };
  const unread = () => 0;

  assert.equal(ReviewPace.hoursLeft([withInlineTests], unread, {}), 1.2);
  assert.equal(ReviewPace.hoursLeft([withInlineTests], unread, { prod: 400 }), 1);
});

test('a path’s minutes are its words at 200 a minute, 45 seconds a figure, its view minutes, and its lines at the reader’s pace or the planning rate', () => {
  const size = {
    words: 400, figures: 2, minutes: 3,
    lines: [{ layer: 'prod', risk: 'high', n: 100 }, { layer: 'tests', risk: 'low', n: 500 }, { layer: 'docs', risk: 'unknown', n: 500 }],
  };

  assert.equal(ReviewPace.pathMinutes(size, { prod: 300 }), 2 + 1.5 + 3 + 20 + 30 + 6);
  assert.equal(ReviewPace.pathMinutes({}, {}), 0);
});

const layers = [{ id: 'prod', label: 'Production code' }, { id: 'tests', label: 'Tests' }];

test('the reviewer’s progress is put in words a person reads at a glance', () => {
  const profiled = ReviewPace.profile([
    record('design:a', 0),
    record('stop:a', 30, { where: 'src/a.rs:1', claimed: [span(1, 190)] }),
    record('file:src/b.rs', 40, { claimed: [span(1, 1000)] }),
    record('file:src/c.rs', 40, { claimed: [span(1, 1000)] }),
    record('stop:b', 200, { where: 'tests/a.rs:1', claimed: [span(1, 5)] }),
  ], reading);

  const said = ReviewPace.describe(profiled, ReviewPace.paceByLayer(profiled), layers);

  assert.deepEqual(said, {
    activeText: '40 min over 2 sittings',
    paceRows: [
      { layer: 'prod', label: 'Production code', text: '380 lines an hour' },
      { layer: 'tests', label: 'Tests', text: 'not enough yet' },
    ],
    confirmedText: '2,000 lines confirmed in bulk, not counted in your pace',
    pacedLayers: 'Production code',
    plannedLayers: 'Tests',
  });
});

test('a pace reads to the nearest ten lines an hour', () => {
  const { paceRows } = ReviewPace.describe(ReviewPace.profile([], reading), { prod: 1634 }, layers);

  assert.equal(paceRows[0].text, '1,630 lines an hour');
});

test('a review with nothing recorded says so and names no bulk confirmations', () => {
  const said = ReviewPace.describe(ReviewPace.profile([], reading), {}, layers);

  assert.equal(said.activeText, 'nothing recorded yet');
  assert.equal(said.confirmedText, null);
  assert.equal(said.pacedLayers, null);
  assert.equal(said.plannedLayers, 'Production code, Tests');
});

test('layers are listed apart by commas alone, since a layer’s label may hold an “and”', () => {
  const three = [...layers, { id: 'records', label: 'Docs and records' }];

  const said = ReviewPace.describe(ReviewPace.profile([record('design:a', 0)], reading), {}, three);

  assert.equal(said.plannedLayers, 'Production code, Tests, Docs and records');
  assert.equal(said.activeText, '0 min over 1 sitting');
});

test('a duration reads in hours and minutes, and under an hour in minutes alone', () => {
  assert.equal(ReviewPace.duration(324 * MINUTE), '5 h 24 min');
  assert.equal(ReviewPace.duration(120 * MINUTE), '2 h');
  assert.equal(ReviewPace.duration(45 * MINUTE), '45 min');
});

test('a path’s time reads in whole minutes under an hour and in quarter hours above', () => {
  assert.equal(ReviewPace.pathTimeText(24.6), 'about 25 minutes');
  assert.equal(ReviewPace.pathTimeText(1.2), 'about 1 minute');
  assert.equal(ReviewPace.pathTimeText(59.7), 'about 1 hour');
  assert.equal(ReviewPace.pathTimeText(76), 'about 1¼ hours');
  assert.equal(ReviewPace.pathTimeText(90), 'about 1½ hours');
  assert.equal(ReviewPace.pathTimeText(165), 'about 2¾ hours');
  assert.equal(ReviewPace.pathTimeText(239), 'about 4 hours');
});

test('a path with nothing to read takes about a minute, never none', () => {
  assert.equal(ReviewPace.pathTimeText(0), 'about 1 minute');
});

test('lines read through the first case of a family are not counted as read in a pace', () => {
  const echoed = new Set(Array.from({ length: 10 }, (_, k) => `tests/a.rs|new:${k + 11}`));

  const [family] = readingOf([record('passage:f-t1', 10, { where: 'tests/a.rs:1', claimed: [span(1, 20)] })], { ...reading, echoed });

  assert.equal(family.lines, 10);
});

test('hours left leave out the lines read through the first case of a family', () => {
  const halfRead = () => 0.5;
  const echoedIn = filePath => (filePath === 'src/a.rs' ? 200 : 0);

  assert.equal(ReviewPace.hoursLeft([highRisk], halfRead, { prod: 800 }, echoedIn), 0.125);
});
