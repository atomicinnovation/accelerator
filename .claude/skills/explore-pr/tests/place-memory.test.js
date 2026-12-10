const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const PlaceMemory = require(path.join(__dirname, '..', 'assets', 'place-memory.js'));

const DECK = 'explore-pr:acme/app#7';
const ROUTES = ['overview', 'design', 'decisions', 'tour-engine'];

function tabStorage() {
  const held = new Map();
  return {
    getItem: key => (held.has(key) ? held.get(key) : null),
    setItem: (key, value) => held.set(key, String(value)),
  };
}

test('a reload in the same tab returns to the view and scroll it left', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 600 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '#design', entry: 'e1', routes: ROUTES }), { hash: '#design', scrollY: 600 });
});

test('a page reopened without an address returns to the last view and scroll it left', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 600 });
  PlaceMemory.remember(storage, DECK, { hash: '', entry: 'e2', scrollY: 0 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '', entry: 'e3', routes: ROUTES }), { hash: '#design', scrollY: 600 });
});

test('a page opened at an address lands there, not at the remembered place', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 600 });

  assert.equal(PlaceMemory.recall(storage, DECK, { hash: '#decisions/dec-d-port', entry: 'e2', routes: ROUTES }), null);
});

test('a page its host reopens at the remembered address returns to the scroll it left', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#tour-engine', entry: 'e1', scrollY: 2800 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '#tour-engine', entry: null, routes: ROUTES }), { hash: '#tour-engine', scrollY: 2800 });
});

test('a page its host reopens at the view of a remembered item returns to that item\'s place', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#decisions/dec-d-port', entry: 'e1', scrollY: 400 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '#decisions', entry: null, routes: ROUTES }), { hash: '#decisions/dec-d-port', scrollY: 400 });
});

test('a page its host reopens at another address lands there', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#tour-engine', entry: 'e1', scrollY: 2800 });

  assert.equal(PlaceMemory.recall(storage, DECK, { hash: '#design', entry: null, routes: ROUTES }), null);
});

test('a new visit to the remembered address within the tab lands at its top', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#tour-engine', entry: 'e1', scrollY: 2800 });

  assert.equal(PlaceMemory.recall(storage, DECK, { hash: '#tour-engine', entry: 'e2', routes: ROUTES }), null);
});

test('a remembered route the page no longer has lands on the overview', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#tour-retired/passage-retired-p2', entry: 'e1', scrollY: 900 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '', entry: 'e2', routes: ROUTES }), { hash: '#overview', scrollY: null });
});

test('with nothing remembered the page lands as it does today', () => {
  assert.equal(PlaceMemory.recall(tabStorage(), DECK, { hash: '', entry: 'e1', routes: ROUTES }), null);
  assert.equal(PlaceMemory.recall(tabStorage(), DECK, { hash: '#design', entry: 'e1', routes: ROUTES }), null);
});

test('two decks\' places do not mix', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 600 });
  PlaceMemory.remember(storage, 'explore-pr:acme/app#8', { hash: '#decisions', entry: 'e1', scrollY: 50 });

  assert.deepEqual(PlaceMemory.recall(storage, DECK, { hash: '', entry: 'e9', routes: ROUTES }), { hash: '#design', scrollY: 600 });
  assert.notEqual(PlaceMemory.keyOf(DECK), PlaceMemory.keyOf('explore-pr:acme/app#8'));
});

test('unavailable storage remembers nothing and throws nothing', () => {
  const refusing = { getItem() { throw new Error('denied'); }, setItem() { throw new Error('denied'); } };
  const corrupt = { getItem: () => '{not json', setItem() {} };

  for (const storage of [null, undefined, refusing, corrupt]) {
    assert.doesNotThrow(() => PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 1 }));
    assert.equal(PlaceMemory.recall(storage, DECK, { hash: '', entry: 'e1', routes: ROUTES }), null);
  }
});

const SAVED_AT = Date.parse('2026-12-08T10:00:00.000Z');
const keptPlace = (overrides = {}) => ({
  hash: '#tour-engine', anchor: 'passage-engine-p3', offset: 140, scrollY: 2800,
  savedAt: new Date(SAVED_AT).toISOString(), ...overrides,
});

test('the tab remembers when it last kept the place', () => {
  const storage = tabStorage();
  PlaceMemory.remember(storage, DECK, { hash: '#design', entry: 'e1', scrollY: 600, at: SAVED_AT });

  assert.equal(PlaceMemory.lastSavedAt(storage, DECK), SAVED_AT);
  assert.equal(PlaceMemory.lastSavedAt(tabStorage(), DECK), null);
  assert.equal(PlaceMemory.lastSavedAt(null, DECK), null);
});

test('a place is anchored on the last passage that starts at or above the reading line', () => {
  const anchors = [{ id: 'passage-engine-p1', top: 300 }, { id: 'passage-engine-p2', top: 1200 }, { id: 'passage-engine-p3', top: 2600 }];

  assert.deepEqual(PlaceMemory.anchoredAt(anchors, { scrollY: 2000, readingLine: 2060 }), { anchor: 'passage-engine-p2', offset: 800 });
  assert.deepEqual(PlaceMemory.anchoredAt(anchors, { scrollY: 2540, readingLine: 2600 }), { anchor: 'passage-engine-p3', offset: -60 });
});

test('a place above every passage is kept from the top of its view', () => {
  assert.deepEqual(PlaceMemory.anchoredAt([{ id: 'passage-engine-p1', top: 300 }], { scrollY: 100, readingLine: 160 }), { anchor: PlaceMemory.VIEW_TOP, offset: 100 });
  assert.deepEqual(PlaceMemory.anchoredAt([], { scrollY: 0, readingLine: 60 }), { anchor: PlaceMemory.VIEW_TOP, offset: 0 });
});

test('a place kept from the top of its view is returned to by its distance from that top', () => {
  assert.equal(PlaceMemory.scrollFor(keptPlace({ anchor: PlaceMemory.VIEW_TOP, offset: 100, scrollY: 100 }), () => 9999), 100);
});

test('a place with no anchor at the very top was measured where nothing could be seen', () => {
  assert.equal(PlaceMemory.unseen(keptPlace({ anchor: null, offset: 0, scrollY: 0 })), true);
  assert.equal(PlaceMemory.unseen(keptPlace({ anchor: undefined, scrollY: undefined })), true);
  assert.equal(PlaceMemory.unseen(keptPlace({ anchor: null, scrollY: 2800 })), false);
  assert.equal(PlaceMemory.unseen(keptPlace({ anchor: PlaceMemory.VIEW_TOP, offset: 0, scrollY: 0 })), false);
  assert.equal(PlaceMemory.unseen(keptPlace()), false);
});

test('a place replaces the stored one only when it was seen later, or the stored one was never seen', () => {
  const later = keptPlace({ savedAt: new Date(SAVED_AT + 1000).toISOString() });
  const earlier = keptPlace({ savedAt: new Date(SAVED_AT - 1000).toISOString() });

  assert.equal(PlaceMemory.supersedes(later, keptPlace()), true);
  assert.equal(PlaceMemory.supersedes(earlier, keptPlace()), false);
  assert.equal(PlaceMemory.supersedes(keptPlace(), keptPlace()), false);
  assert.equal(PlaceMemory.supersedes(earlier, null), true);
  assert.equal(PlaceMemory.supersedes(earlier, keptPlace({ anchor: null, offset: 0, scrollY: 0 })), true);
  assert.equal(PlaceMemory.supersedes(keptPlace({ savedAt: 'not a time' }), null), false);
});

test('a kept place nobody could have seen is not resumed', () => {
  assert.equal(PlaceMemory.resumed(keptPlace({ anchor: null, offset: 0, scrollY: 0 }), { hash: '#tour-engine', savedHere: null, routes: ROUTES }), null);
});

test('a place is returned to by its passage, wherever a new version lays that passage out', () => {
  const movedDown = id => (id === 'passage-engine-p3' ? 3100 : null);

  assert.equal(PlaceMemory.scrollFor(keptPlace(), movedDown), 3240);
});

test('a place whose passage is gone is returned to by its scroll', () => {
  assert.equal(PlaceMemory.scrollFor(keptPlace(), () => null), 2800);
  assert.equal(PlaceMemory.scrollFor(keptPlace({ anchor: null }), () => 50), 2800);
});

test('a version swapped in with nothing in the tab and no address resumes the place the store kept', () => {
  const kept = keptPlace();

  assert.deepEqual(PlaceMemory.resumed(kept, { hash: '', savedHere: null, routes: ROUTES }), kept);
});

test('a version swapped in at the kept address, or at the view of the item it names, resumes the place the store kept', () => {
  assert.deepEqual(PlaceMemory.resumed(keptPlace(), { hash: '#tour-engine', savedHere: null, routes: ROUTES }), keptPlace());
  const atItem = keptPlace({ hash: '#decisions/dec-d-port' });
  assert.deepEqual(PlaceMemory.resumed(atItem, { hash: '#decisions', savedHere: null, routes: ROUTES }), atItem);
});

test('a page opened at another address does not resume the place the store kept', () => {
  assert.equal(PlaceMemory.resumed(keptPlace(), { hash: '#design', savedHere: null, routes: ROUTES }), null);
});

test('the store\'s place, anchored on its passage, is preferred to the tab\'s from the same reading', () => {
  const kept = keptPlace();

  assert.deepEqual(PlaceMemory.resumed(kept, { hash: '', savedHere: SAVED_AT + 1000, routes: ROUTES }), kept);
  assert.deepEqual(PlaceMemory.resumed(kept, { hash: '', savedHere: SAVED_AT - 2000, routes: ROUTES }), kept);
  assert.deepEqual(PlaceMemory.resumed(kept, { hash: '', savedHere: SAVED_AT - 60000, routes: ROUTES }), kept);
});

test('the store\'s place gives way to one the tab kept well after it', () => {
  assert.equal(PlaceMemory.resumed(keptPlace(), { hash: '', savedHere: SAVED_AT + 60000, routes: ROUTES }), null);
});

test('a kept place in a view the page no longer routes, or with no address, is not resumed', () => {
  assert.equal(PlaceMemory.resumed(keptPlace({ hash: '#tour-retired' }), { hash: '', savedHere: null, routes: ROUTES }), null);
  assert.equal(PlaceMemory.resumed(keptPlace({ hash: '' }), { hash: '', savedHere: null, routes: ROUTES }), null);
  assert.equal(PlaceMemory.resumed(null, { hash: '', savedHere: null, routes: ROUTES }), null);
  assert.equal(PlaceMemory.resumed({ hash: '#design', savedAt: 'not a time' }, { hash: '', savedHere: null, routes: ROUTES }), null);
});

test('a place is anchored on the nearest anchor above the reading line, wherever it sits among the others', () => {
  const anchors = [{ id: 'passage-engine-p1', top: 300 }, { id: 'fig-engine-f1', top: 1900 }, { id: 'passage-engine-p2', top: 1200 }];

  assert.deepEqual(PlaceMemory.anchoredAt(anchors, { scrollY: 2000, readingLine: 2060 }), { anchor: 'fig-engine-f1', offset: 100 });
});
