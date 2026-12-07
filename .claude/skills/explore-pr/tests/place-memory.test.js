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
