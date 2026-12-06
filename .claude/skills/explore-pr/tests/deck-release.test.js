const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const DeckRelease = require(path.join(__dirname, '..', 'assets', 'deck-release.js'));

const DECK = {
  chapters: [
    { id: 'disk', title: 'The port', findingChecks: [{ id: 'R1-2', verdict: 'partly' }] },
  ],
  pending: [
    { id: 'retire', title: 'The legacy opener goes', oneLiner: 'Nothing called it.' },
    { id: 'later', title: 'later' },
  ],
  findingChecks: [
    { id: 'R1-1', verdict: 'confirmed', level: 'design', chapter: 'retire', decisions: ['d-port'] },
    { id: 'R1-3', verdict: 'disputed', level: 'design' },
  ],
};

test('pending chapters are listed in manifest order, each with its title', () => {
  assert.deepEqual(DeckRelease.pendingChapters(DECK).map(chapter => [chapter.id, chapter.title]), [
    ['retire', 'The legacy opener goes'],
    ['later', 'later'],
  ]);
  assert.deepEqual(DeckRelease.pendingChapters({ chapters: [] }), []);
  assert.equal(DeckRelease.pendingChapters({ pending: [{ id: 'x' }] })[0].title, 'x');
});

test('a chapter is ready once it is not pending', () => {
  assert.equal(DeckRelease.isReady(DECK, 'disk'), true);
  assert.equal(DeckRelease.isReady(DECK, 'retire'), false);
  assert.equal(DeckRelease.isReady(DECK, 'nowhere'), false);
});

test('finding checks from the file and from chapters are one index, each with its chapter', () => {
  assert.deepEqual(DeckRelease.findingChecks(DECK).map(({ check, chapter }) => [check.id, chapter]), [
    ['R1-1', 'retire'],
    ['R1-3', null],
    ['R1-2', 'disk'],
  ]);
  assert.deepEqual(DeckRelease.findingChecks({}), []);
});

test('a decision whose chapter is pending and that no passage carries awaits that chapter', () => {
  const owned = { id: 'd-retire-close', chapter: 'retire' };
  const named = { id: 'd-close', carriedBy: ['retire-p1'] };

  assert.equal(DeckRelease.awaitingChapter(DECK, owned, []).id, 'retire');
  assert.equal(DeckRelease.awaitingChapter(DECK, named, []).id, 'retire');
  assert.equal(DeckRelease.awaitingChapter(DECK, owned, ['disk-p1']), null);
  assert.equal(DeckRelease.awaitingChapter(DECK, { id: 'd-port', chapter: 'disk' }, []), null);
  assert.equal(DeckRelease.awaitingChapter(DECK, { id: 'd-x', carriedBy: ['retirement-p1'] }, []), null);
});
