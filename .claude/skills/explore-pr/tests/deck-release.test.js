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

const RELEASED = {
  chapters: [{ id: 'disk', decisions: [{ id: 'd-disk-port', digest: 'aaaa' }] }],
  pending: [{ id: 'retire' }],
  design: { decisions: [{ id: 'd-design-one', digest: 'bbbb' }] },
  findings: [{ id: 'R1-1' }, { id: 'R1-2' }],
};

test('what a visit has seen is the ready chapters, each decision as judged and the findings', () => {
  assert.deepEqual(DeckRelease.seenOf(RELEASED), {
    chapters: ['disk'],
    decisions: { 'd-design-one': 'bbbb', 'd-disk-port': 'aaaa' },
    findings: ['R1-1', 'R1-2'],
  });
});

test('what arrived since the last visit: chapters, decisions and findings by id', () => {
  const lastVisit = { chapters: [], decisions: { 'd-design-one': 'old' }, findings: ['R1-1'] };

  assert.deepEqual(DeckRelease.arrivals(lastVisit, RELEASED), {
    chapters: ['disk'],
    decisions: ['d-disk-port'],
    findings: ['R1-2'],
  });
  assert.deepEqual(DeckRelease.arrivals(DeckRelease.seenOf(RELEASED), RELEASED), { chapters: [], decisions: [], findings: [] });
});

test('a first visit announces nothing', () => {
  assert.deepEqual(DeckRelease.arrivals(null, RELEASED), { chapters: [], decisions: [], findings: [] });
  assert.deepEqual(DeckRelease.arrivals({}, RELEASED).chapters, ['disk']);
});

test('a decision whose digest changed since its verdict is revised', () => {
  assert.equal(DeckRelease.isRevised({ status: 'agree', seen: 'old' }, { id: 'd-x', digest: 'new' }), true);
});

test('a verdict given again after a revision is current', () => {
  assert.equal(DeckRelease.isRevised({ status: 'agree', seen: 'new' }, { id: 'd-x', digest: 'new' }), false);
});

test('a record without seen is never revised', () => {
  assert.equal(DeckRelease.isRevised({ status: 'agree' }, { id: 'd-x', digest: 'new' }), false);
  assert.equal(DeckRelease.isRevised({ note: 'a note alone', seen: 'old' }, { id: 'd-x', digest: 'new' }), false);
  assert.equal(DeckRelease.isRevised({ status: 'agree', seen: 'old' }, { id: 'd-x' }), false);
  assert.equal(DeckRelease.isRevised(undefined, { id: 'd-x', digest: 'new' }), false);
});

const STREAMED = {
  ...DECK,
  files: [
    { path: 'src/store.rs', chapter: 'disk' },
    { path: 'src/legacy.rs', chapter: 'retire' },
    { path: 'README.md' },
  ],
};

test('a file of a chapter still being written belongs to that chapter', () => {
  assert.equal(DeckRelease.pendingChapterOf(STREAMED, 'src/legacy.rs').title, 'The legacy opener goes');
  assert.equal(DeckRelease.pendingChapterOf(STREAMED, 'src/store.rs'), null);
  assert.equal(DeckRelease.pendingChapterOf(STREAMED, 'README.md'), null);
  assert.equal(DeckRelease.pendingChapterOf(STREAMED, 'nowhere.rs'), null);
  assert.equal(DeckRelease.pendingChapterOf({ pending: [{ id: 'retire' }] }, 'src/legacy.rs'), null);
});

test('a finding nothing has checked yet awaits the chapter being written that holds its code', () => {
  assert.equal(DeckRelease.awaitingCheck(STREAMED, { id: 'R1-9', file: 'src/legacy.rs' }).id, 'retire');
});

test('a finding already checked, in ready code or in no file awaits no chapter', () => {
  assert.equal(DeckRelease.awaitingCheck(STREAMED, { id: 'R1-1', file: 'src/legacy.rs' }), null);
  assert.equal(DeckRelease.awaitingCheck(STREAMED, { id: 'R1-2', file: 'src/legacy.rs' }), null);
  assert.equal(DeckRelease.awaitingCheck(STREAMED, { id: 'R1-9', file: 'src/store.rs' }), null);
  assert.equal(DeckRelease.awaitingCheck(STREAMED, { id: 'R1-9' }), null);
});
