const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const ReviewActivity = require(path.join(__dirname, '..', 'assets', 'review-activity.js'));

const START = Date.parse('2026-11-26T10:00:00.000Z');
const SECOND = 1000;
const MINUTE = 60 * SECOND;
const at = seconds => START + seconds * SECOND;

const opened = (seconds, item, route = 'files') => ({ type: 'open', route, item, at: at(seconds) });
const input = seconds => ({ type: 'input', at: at(seconds) });
const hidden = seconds => ({ type: 'hidden', at: at(seconds) });
const visible = seconds => ({ type: 'visible', at: at(seconds) });
const closed = seconds => ({ type: 'close', at: at(seconds) });

const folded = events => events.reduce(ReviewActivity.next, ReviewActivity.started(events[0].at));
const timeOn = (state, item) => state.spans.filter(span => span.item === item).reduce((ms, span) => ms + span.activeMs, 0);

test('time on an item runs from its opening to the next opening', () => {
  const state = folded([opened(0, 'file:a.rs'), input(60), opened(90, 'file:b.rs'), closed(100)]);

  assert.equal(timeOn(state, 'file:a.rs'), 90 * SECOND);
  assert.deepEqual(state.spans[0], { route: 'files', item: 'file:a.rs', from: new Date(at(0)).toISOString(), activeMs: 90 * SECOND });
});

test('time stops counting two minutes after the reader’s last input, and resumes at the next', () => {
  const state = folded([opened(0, 'file:a.rs'), input(10 * 60), input(10 * 60 + 30), closed(11 * 60)]);

  assert.equal(timeOn(state, 'file:a.rs'), 2 * MINUTE + 60 * SECOND);
});

test('time while the page is hidden is not counted', () => {
  const state = folded([opened(0, 'file:a.rs'), hidden(30), visible(90), closed(120)]);

  assert.equal(timeOn(state, 'file:a.rs'), 60 * SECOND);
});

test('a glance shorter than five seconds is not kept', () => {
  const state = folded([opened(0, 'file:a.rs'), opened(4, 'file:b.rs'), opened(20, 'file:c.rs'), closed(21)]);

  assert.deepEqual(state.spans.map(span => span.item), ['file:b.rs']);
});

test('reopening the item in hand does not split its span', () => {
  const state = folded([opened(0, 'file:a.rs'), opened(30, 'file:a.rs'), closed(60)]);

  assert.equal(state.spans.length, 1);
  assert.equal(state.spans[0].activeMs, 60 * SECOND);
});

test('a view opened with no item in hand is kept as the view alone', () => {
  const state = folded([opened(0, null, 'map'), closed(10)]);

  assert.deepEqual(state.spans.map(({ route, item }) => ({ route, item })), [{ route: 'map', item: null }]);
});

test('the spans so far include the one still open once it is long enough to keep', () => {
  const state = folded([opened(0, 'file:a.rs'), opened(10, 'file:b.rs'), input(40)]);

  assert.deepEqual(ReviewActivity.spansSoFar(state, at(40)).map(span => [span.item, span.activeMs]), [
    ['file:a.rs', 10 * SECOND], ['file:b.rs', 30 * SECOND],
  ]);
  const justOpened = folded([opened(0, 'file:a.rs'), opened(10, 'file:b.rs')]);
  assert.deepEqual(ReviewActivity.spansSoFar(justOpened, at(12)).map(span => span.item), ['file:a.rs']);
});

test('spans are written when one closes, at most once every thirty seconds, and at once when the page is hidden', () => {
  assert.deepEqual(ReviewActivity.whenToWrite(0, at(0), 'span'), { now: true });
  assert.deepEqual(ReviewActivity.whenToWrite(at(0), at(10), 'span'), { inMs: 20 * SECOND });
  assert.deepEqual(ReviewActivity.whenToWrite(at(0), at(30), 'span'), { now: true });
  assert.deepEqual(ReviewActivity.whenToWrite(at(0), at(10), 'hidden'), { now: true });
  assert.deepEqual(ReviewActivity.whenToWrite(at(0), at(10), 'close'), { now: true });
});

test('a visit is named by when it began, in characters the store accepts as a document id', () => {
  const visit = ReviewActivity.visitId(at(0), 0.5);

  assert.ok(visit.startsWith('2026-11-26T10:00:00.000Z~'), visit);
  assert.match(visit, /^[A-Za-z0-9_.~:@+-]+$/);
  assert.notEqual(ReviewActivity.visitId(at(0), 0.25), visit);
});

test('a visit’s spans roll over into a new document before one outgrows the store', () => {
  const spans = Array.from({ length: 3000 }, (_, i) => ({
    route: 'files', item: `file:${'deep/'.repeat(20)}${i}.rs`, from: new Date(at(i)).toISOString(), activeMs: 6000,
  }));

  const documents = ReviewActivity.documentsFor('v1', spans, 'abc123');

  assert.ok(documents.length > 1);
  assert.deepEqual(documents.map(each => each.id), documents.map((_, i) => (i ? `v1-${i + 1}` : 'v1')));
  for (const { body } of documents) {
    assert.ok(Buffer.byteLength(JSON.stringify(body)) <= ReviewActivity.DOC_LIMIT_BYTES);
    assert.equal(body.visit, 'v1');
    assert.equal(body.head, 'abc123');
  }
  assert.deepEqual(documents.flatMap(each => each.body.spans), spans);
});

test('a visit with no spans needs no document', () => {
  assert.deepEqual(ReviewActivity.documentsFor('v1', [], 'abc123'), []);
});

test('recording stops for the visit once the deck holds a thousand activity documents', () => {
  assert.equal(ReviewActivity.hasRoom(999), true);
  assert.equal(ReviewActivity.hasRoom(1000), false);
});

test('a busy or unreachable store is asked again at the next write; any other refusal stops recording for the visit', () => {
  assert.equal(ReviewActivity.afterRefusal('unavailable'), 'try-later');
  assert.equal(ReviewActivity.afterRefusal('resource_exhausted'), 'try-later');
  for (const code of ['quota_exceeded', 'permission_denied', 'invalid_argument', undefined]) {
    assert.equal(ReviewActivity.afterRefusal(code), 'stop', code);
  }
});

const span = (route, item, activeMs) => ({ route, item, from: new Date(at(0)).toISOString(), activeMs });

test('dwell is summed per item across visits and documents', () => {
  const exported = [
    { id: 'v1', data: { visit: 'v1', spans: [span('files', 'file:a.rs', 10), span('map', null, 5)] } },
    { id: 'v1-2', data: { visit: 'v1', spans: [span('files', 'file:a.rs', 20)] } },
  ];
  const kept = [{ visit: 'v2', spans: [span('tour-c', 'stop:s1', 7), span('files', 'file:a.rs', 3)] }];

  const dwell = ReviewActivity.dwell([...exported, ...kept]);

  assert.equal(dwell.activeMs, 45);
  assert.deepEqual(dwell.byItem, { 'file:a.rs': 33, 'stop:s1': 7 });
  assert.deepEqual(dwell.byRoute, { files: 33, map: 5, 'tour-c': 7 });
  assert.equal(dwell.spans.length, 5);
});

test('an item opened but given no verdict and no lines read is listed', () => {
  const dwell = {
    'file:read.rs': 50, 'file:marked.rs': 40, 'file:open.rs': 30, 'stop:x': 20, 'stop:y': 60,
    'peek:term:Ledger': 90, 'finding:f1': 10, 'commitfile:abc:c.rs': 15,
  };
  const records = [
    { target: 'file:read.rs', status: 'ok' },
    { target: 'lines:marked.rs', status: 'marked', lines: ['new:1-3'] },
    { target: 'passage:x', status: 'ok' },
    { target: 'stop:y', status: '', note: 'taken back' },
    { target: 'lines:c.rs', status: 'marked', lines: ['new:4'] },
  ];

  const listed = ReviewActivity.openedNotMarked(dwell, records, { 'stop:x': 'passage:x' });

  assert.deepEqual(listed, [
    { item: 'stop:y', activeMs: 60 },
    { item: 'file:open.rs', activeMs: 30 },
    { item: 'finding:f1', activeMs: 10 },
  ]);
});

test('an ask span is never listed as opened but not marked', () => {
  const dwell = { 'ask:passage:c1-p1': 120, 'ask:design:d1': 30, 'passage:c1-p1': 60 };

  const listed = ReviewActivity.openedNotMarked(dwell, [], {});

  assert.deepEqual(listed, [{ item: 'passage:c1-p1', activeMs: 60 }]);
});

test('only the visits among the activity documents are read as activity', () => {
  const visit = { id: 'v1', data: { visit: 'v1', spans: [span('files', 'file:a.rs', 10)] } };
  const keptVisit = { visit: 'v2', spans: [] };
  const readerPlace = { id: 'place', data: { hash: '#tour-c', anchor: 'passage-c-p1', offset: 0, savedAt: 'ISO' } };
  const placeFound = { id: 'place-found', data: { address: '', source: 'store' } };

  assert.deepEqual(ReviewActivity.visitsOf([visit, readerPlace, keptVisit, placeFound, null]), [visit, keptVisit]);
});
