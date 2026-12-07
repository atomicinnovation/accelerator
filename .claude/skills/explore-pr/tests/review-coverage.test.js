const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const ReviewCoverage = require(path.join(__dirname, '..', 'assets', 'review-coverage.js'));

const MODIFIED = { hunks: [{ o: 1, n: 1, l: [' a', '-b', '+c', '+d', ' e', '-f', ' g'] }] };
const ADDED = { hunks: [{ o: 0, n: 1, l: ['+x', '+y', '+z'] }] };
const BINARY = { binary: true, hunks: [] };
const LIMITED_CONTEXT = { hunks: [{ o: 10, n: 10, l: [' k', '+l', ' m'] }, { o: 50, n: 51, l: [' p', '-q', ' r'] }] };

const CONTENT = {
  chapters: [
    { id: 'one', passages: [{ id: 's1', file: 'src/a.rs', start: 2, end: 3 }, { id: 's2', file: 'src/a.rs', side: 'old', start: 2, end: 2 }] },
    { id: 'two', passages: [{ id: 's3', file: 'src/b.rs', start: 1, end: 3 }] },
  ],
  ledger: [
    { id: 'L-1', file: 'src/b.rs', line: 2 },
    { id: 'L-2', file: 'src/a.rs', line: 3, start: 2, end: 4 },
  ],
  files: [{ path: 'src/a.rs' }, { path: 'src/b.rs' }],
};
const claims = ReviewCoverage.readingClaimsIn(CONTENT);
const claimOf = target => claims.find(c => c.by.target === target);
const recorded = (...targets) => claims.filter(c => targets.includes(c.by.target));

test('content written as stops alone claims nothing, since the build reads them as passages', () => {
  const legacy = { chapters: [{ id: 'one', stops: [{ id: 's1', file: 'src/a.rs', start: 2, end: 3 }] }] };

  assert.deepEqual(ReviewCoverage.readingClaimsIn(legacy), []);
});

test('a changed line is every added head line and every removed base line', () => {
  assert.deepEqual(ReviewCoverage.changedLinesOf(MODIFIED), [
    { side: 'old', line: 2 }, { side: 'new', line: 2 }, { side: 'new', line: 3 }, { side: 'old', line: 4 },
  ]);
});

test('changed lines keep their numbers across hunks with limited context', () => {
  assert.deepEqual(ReviewCoverage.changedLinesOf(LIMITED_CONTEXT), [
    { side: 'new', line: 11 }, { side: 'old', line: 51 },
  ]);
});

test('a passage without owns claims its range, as content built before owns did', () => {
  assert.deepEqual(claimOf('passage:s1'), { path: 'src/a.rs', side: 'new', start: 2, end: 3, by: { target: 'passage:s1', label: 'Passage 1.1' } });
  assert.deepEqual(claimOf('passage:s2'), { path: 'src/a.rs', side: 'old', start: 2, end: 2, by: { target: 'passage:s2', label: 'Passage 1.2' } });
});

test('a ledger row claims its range, or only its call line without one', () => {
  assert.deepEqual(claimOf('ledger:L-1'), { path: 'src/b.rs', side: 'new', start: 2, end: 2, by: { target: 'ledger:L-1', label: 'L-1' } });
  assert.deepEqual(claimOf('ledger:L-2'), { path: 'src/a.rs', side: 'new', start: 2, end: 4, by: { target: 'ledger:L-2', label: 'L-2' } });
});

test('a file claims every line of itself', () => {
  assert.deepEqual(claimOf('file:src/a.rs'), { path: 'src/a.rs', whole: true, by: { target: 'file:src/a.rs', label: 'All files' } });
});

test('a file nobody has read is unread, with every changed line outstanding', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, []);

  assert.equal(coverage.state, 'unread');
  assert.equal(coverage.changed, 4);
  assert.equal(coverage.read, 0);
  assert.deepEqual(coverage.unread, [
    { side: 'old', start: 2, end: 2 }, { side: 'new', start: 2, end: 3 }, { side: 'old', start: 4, end: 4 },
  ]);
});

test('a head-side passage reads only the added lines it spans', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, recorded('passage:s1'));

  assert.equal(coverage.state, 'partial');
  assert.equal(coverage.read, 2);
  assert.deepEqual(coverage.unread, [{ side: 'old', start: 2, end: 2 }, { side: 'old', start: 4, end: 4 }]);
  assert.deepEqual(coverage.readBy['new:2'], ['Passage 1.1']);
});

test('a base-side passage reads removed lines', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, recorded('passage:s2'));

  assert.equal(coverage.read, 1);
  assert.deepEqual(coverage.readBy['old:2'], ['Passage 1.2']);
});

test('overlapping claims count each line once and name every reader', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, recorded('passage:s1', 'ledger:L-2'));

  assert.equal(coverage.read, 2);
  assert.deepEqual(coverage.readBy['new:3'], ['Passage 1.1', 'L-2']);
});

test('claims on another file read nothing here', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, recorded('passage:s3', 'ledger:L-1'));

  assert.equal(coverage.read, 0);
});

test('a file verdict reads the whole file', () => {
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, recorded('file:src/a.rs'));

  assert.equal(coverage.state, 'read');
  assert.equal(coverage.read, 4);
  assert.deepEqual(coverage.unread, []);
});

test('passages that between them span every changed line read the file in full', () => {
  const coverage = ReviewCoverage.fileCoverage('src/b.rs', ADDED, recorded('passage:s3'));

  assert.equal(coverage.state, 'read');
});

test('a file without changed lines is read only through its own verdict', () => {
  assert.equal(ReviewCoverage.fileCoverage('img.png', BINARY, []).state, 'unread');
  assert.equal(ReviewCoverage.fileCoverage('img.png', BINARY, [{ path: 'img.png', whole: true, by: { target: 'file:img.png', label: 'All files' } }]).state, 'read');
});

test('a passage inside a file read in full is covered elsewhere', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('passage:s1'), recorded('file:src/a.rs'), MODIFIED), ['All files']);
});

test('a claim is not covered by its own verdict', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('passage:s1'), recorded('passage:s1'), MODIFIED), []);
});

test('a claim covered only in part is not covered elsewhere', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('ledger:L-2'), recorded('passage:s1'), MODIFIED), []);
});

test('a claim spanned by other claims names each of them', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('passage:s1'), recorded('ledger:L-2'), MODIFIED), ['L-2']);
});

test('ranges on the other side do not cover a claim', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('passage:s2'), recorded('passage:s1'), MODIFIED), []);
});

test('a file whose changed lines the tour has read is covered elsewhere', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(claimOf('file:src/b.rs'), recorded('passage:s3'), ADDED), ['Passage 2.1']);
});

test('a file with no changed lines is never covered elsewhere', () => {
  const file = { path: 'img.png', whole: true, by: { target: 'file:img.png', label: 'All files' } };

  assert.deepEqual(ReviewCoverage.coveredElsewhere(file, [], BINARY), []);
});

const MARKS = { target: 'lines:src/a.rs', label: 'your marks' };

test('marking lines merges them into ranges per side', () => {
  let lines = ReviewCoverage.withLinesMarked([], 'new', [3, 2, 4], true);
  lines = ReviewCoverage.withLinesMarked(lines, 'old', [2], true);
  lines = ReviewCoverage.withLinesMarked(lines, 'new', [5, 9], true);

  assert.deepEqual(lines, ['new:2-5', 'new:9', 'old:2']);
});

test('unmarking a line splits the range around it', () => {
  const lines = ReviewCoverage.withLinesMarked(['new:2-5'], 'new', [3], false);

  assert.deepEqual(lines, ['new:2', 'new:4-5']);
});

test('marked lines claim what they name', () => {
  const marks = ReviewCoverage.lineMarkClaims('src/a.rs', ['new:2-3', 'old:4'], MARKS);
  const coverage = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, marks);

  assert.equal(coverage.read, 3);
  assert.deepEqual(coverage.readBy['old:4'], ['your marks']);
});

const COMMIT = {
  sha: 'c1abcdef0000', merge: false,
  files: [
    { path: 'src/a.rs', headPath: 'src/a.rs', hunks: [{ o: 1, n: 1, l: [' a', '-b', '+c', '+d', ' e'] }], fate: ['old:2', 'new:2', '~c2'] },
    { path: 'src/old.rs', headPath: 'src/new.rs', hunks: [{ o: 5, n: 5, l: ['-x', '+y'] }], fate: ['^c0', 'new:7'] },
  ],
};
const COMMIT_BY = { target: 'commit:c1abcdef0000', label: 'Commit c1abcde' };

test('a commit line the whole diff shows takes its key there; any other stays the commit\'s own', () => {
  const rows = ReviewCoverage.commitLines(COMMIT);

  assert.deepEqual(rows.map(r => [r.path, r.key, r.counted]), [
    ['src/a.rs', 'old:2', true], ['src/a.rs', 'new:2', true], ['commit:c1abcdef0000:src/a.rs', 'new:3', false],
    ['commit:c1abcdef0000:src/old.rs', 'old:5', false], ['src/new.rs', 'new:7', true],
  ]);
});

test('a commit verdict reads every line of the commit, in the whole diff and its own', () => {
  const claims = ReviewCoverage.commitClaims(COMMIT, COMMIT_BY);

  const whole = ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, claims);
  assert.deepEqual(whole.readBy['new:2'], ['Commit c1abcde']);
  assert.equal(whole.read, 2);
  assert.equal(ReviewCoverage.commitCoverage(COMMIT, claims).state, 'read');
});

test('a commit is read once every line it counts is read, whatever reads it', () => {
  const marks = [
    ...ReviewCoverage.lineMarkClaims('src/a.rs', ['old:2', 'new:2'], MARKS),
    ...ReviewCoverage.lineMarkClaims('src/new.rs', ['new:7'], MARKS),
  ];

  const coverage = ReviewCoverage.commitCoverage(COMMIT, marks);

  assert.equal(coverage.changed, 3);
  assert.equal(coverage.read, 3);
  assert.equal(coverage.superseded, 2);
  assert.equal(coverage.state, 'read');
});

test('a commit with lines left to read is read in part', () => {
  const marks = ReviewCoverage.lineMarkClaims('src/a.rs', ['new:2'], MARKS);

  assert.equal(ReviewCoverage.commitCoverage(COMMIT, marks).state, 'partial');
});

const ALL_SUPERSEDED = {
  sha: 'c3abcdef0000', merge: false,
  files: [{ path: 'src/a.rs', headPath: 'src/a.rs', hunks: [{ o: 1, n: 1, l: ['-b', '+c'] }], fate: ['^c0', '~c4'] }],
};

test('a commit\'s progress is its coverage while it counts lines', () => {
  const marks = ReviewCoverage.lineMarkClaims('src/a.rs', ['new:2'], MARKS);

  assert.deepEqual(ReviewCoverage.commitProgress(COMMIT, marks), ReviewCoverage.commitCoverage(COMMIT, marks));
});

test('a commit whose every line a later commit superseded leaves nothing to review', () => {
  const progress = ReviewCoverage.commitProgress(ALL_SUPERSEDED, []);

  assert.equal(progress.state, 'nothing');
  assert.equal(progress.changed, 0);
  assert.equal(progress.superseded, 2);
});

test('a merge commit leaves nothing to review', () => {
  const progress = ReviewCoverage.commitProgress({ sha: 'm1', merge: true, files: [] }, []);

  assert.deepEqual(progress, { changed: 0, read: 0, superseded: 0, state: 'nothing' });
});

test('the readers of one line are named for it', () => {
  const marks = ReviewCoverage.lineMarkClaims('src/a.rs', ['new:2'], MARKS);

  assert.deepEqual(ReviewCoverage.readersAt(marks, 'src/a.rs', 'new', 2), ['your marks']);
  assert.deepEqual(ReviewCoverage.readersAt(marks, 'src/a.rs', 'new', 3), []);
});

test('each line of the whole diff names the commit that last changed it', () => {
  const later = { sha: 'c2', merge: false, files: [{ path: 'src/a.rs', headPath: 'src/a.rs', hunks: [{ o: 6, n: 6, l: ['+z'] }], fate: ['new:6'] }] };

  const origins = ReviewCoverage.originsOf([COMMIT, later]);

  assert.deepEqual(origins['src/a.rs'], { 'old:2': 'c1abcdef0000', 'new:2': 'c1abcdef0000', 'new:6': 'c2' });
  assert.deepEqual(origins['src/new.rs'], { 'new:7': 'c1abcdef0000' });
});

const HEAD = 'head-now', EARLIER = 'head-then';
const SHIFTED = { new: [[2, 5, 2]], old: [[2, 2, 1]], changed: true };
const LINEAGE = { [EARLIER]: { 'src/a.rs': SHIFTED, 'src/b.rs': 'same' } };
const NOW = { hunks: [{ o: 1, n: 1, l: [' a', '-b', '+n1', '+n2', '+n3', '+c', '+d', ' e', '-f', ' g'] }] };
const keysOf = claim => [...claim.keys].sort();

test('a verdict claims the changed lines of a whole file as ranges', () => {
  assert.deepEqual(ReviewCoverage.claimedLines(claimOf('file:src/a.rs'), MODIFIED), ['new:2-3', 'old:2', 'old:4']);
});

test('a verdict on a passage claims its range on its side', () => {
  assert.deepEqual(ReviewCoverage.claimedLines(claimOf('passage:s1'), MODIFIED), ['new:2-3']);
  assert.deepEqual(ReviewCoverage.claimedLines(claimOf('passage:s2'), MODIFIED), ['old:2']);
});

test('lines carried over a head that left the file alone are the same lines', () => {
  assert.deepEqual(ReviewCoverage.carriedOver(['new:1-3', 'old:2'], 'same'), ['new:1-3', 'old:2']);
});

test('lines carried over a head move to where the same code now is', () => {
  assert.deepEqual(ReviewCoverage.carriedOver(['new:2-3', 'old:2'], SHIFTED), ['new:5-6', 'old:2']);
});

test('a line the later head rewrote is not carried over', () => {
  assert.deepEqual(ReviewCoverage.carriedOver(['new:2-3', 'old:2', 'old:4'], { new: [[3, 6, 1]], old: [], changed: true }), ['new:6']);
});

test('nothing is carried over from a head the page has no lineage for', () => {
  assert.deepEqual(ReviewCoverage.carriedOver(['new:2-3'], undefined), []);
});

test('a verdict recorded at this head stands as the page describes it', () => {
  const claim = claimOf('passage:s1');
  assert.equal(ReviewCoverage.standingClaim(claim, { head: HEAD, claimed: ['new:2-3'] }, HEAD, LINEAGE), claim);
});

test('a verdict recorded before heads were kept stands as the page describes it', () => {
  const claim = claimOf('passage:s1');
  assert.equal(ReviewCoverage.standingClaim(claim, { status: 'ok' }, HEAD, LINEAGE), claim);
});

test('a verdict from an earlier head claims only the lines that survive, where they are now', () => {
  const standing = ReviewCoverage.standingClaim(claimOf('file:src/a.rs'), { head: EARLIER, claimed: ['new:2-3', 'old:2', 'old:4'] }, HEAD, LINEAGE);
  assert.deepEqual(keysOf(standing), ['new:5', 'new:6', 'old:2']);
  assert.equal(standing.path, 'src/a.rs');
  assert.equal(standing.by.target, 'file:src/a.rs');
  assert.equal(ReviewCoverage.fileCoverage('src/a.rs', NOW, [standing]).read, 3);
  assert.deepEqual(ReviewCoverage.fileCoverage('src/a.rs', NOW, [standing]).unread, [
    { side: 'new', start: 2, end: 4 }, { side: 'old', start: 4, end: 4 },
  ]);
});

test('a verdict from an earlier head that kept no lines claims nothing', () => {
  const standing = ReviewCoverage.standingClaim(claimOf('file:src/a.rs'), { head: EARLIER }, HEAD, LINEAGE);
  assert.deepEqual(keysOf(standing), []);
});

test('a verdict from a head the page has no lineage for claims nothing', () => {
  const standing = ReviewCoverage.standingClaim(claimOf('file:src/a.rs'), { head: 'unknown', claimed: ['new:2-3'] }, HEAD, LINEAGE);
  assert.deepEqual(keysOf(standing), []);
});

test('a verdict at this head has had nothing change beneath it', () => {
  assert.equal(ReviewCoverage.changedSince(claimOf('file:src/a.rs'), { head: HEAD }, HEAD, LINEAGE, NOW), 0);
});

test('a verdict from an earlier head counts the lines of its claim that changed since', () => {
  const record = { head: EARLIER, claimed: ['new:2-3', 'old:2', 'old:4'] };
  assert.equal(ReviewCoverage.changedSince(claimOf('file:src/a.rs'), record, HEAD, LINEAGE, NOW), 4);
});

test('a passage whose code only moved has had nothing change beneath it', () => {
  const moved = { path: 'src/a.rs', side: 'new', start: 5, end: 6, by: { target: 'passage:s1' } };
  assert.equal(ReviewCoverage.changedSince(moved, { head: EARLIER, claimed: ['new:2-3'] }, HEAD, LINEAGE, NOW), 0);
});

test('files changed since an earlier head are those its lineage does not call unchanged', () => {
  const lineage = { [EARLIER]: { 'src/a.rs': SHIFTED, 'src/b.rs': 'same', 'src/c.rs': { new: [[1, 4, 2]], old: [], changed: false } } };
  assert.deepEqual(ReviewCoverage.filesChangedSince(['src/a.rs', 'src/b.rs', 'src/c.rs', 'src/new.rs'], EARLIER, HEAD, lineage), ['src/a.rs', 'src/new.rs']);
});

test('no file has changed since this head', () => {
  assert.deepEqual(ReviewCoverage.filesChangedSince(['src/a.rs'], HEAD, HEAD, LINEAGE), []);
  assert.deepEqual(ReviewCoverage.filesChangedSince(['src/a.rs'], undefined, HEAD, LINEAGE), []);
});

test('every file has changed since a head the page has no lineage for', () => {
  assert.deepEqual(ReviewCoverage.filesChangedSince(['src/a.rs', 'src/b.rs'], 'unknown', HEAD, LINEAGE), ['src/a.rs', 'src/b.rs']);
});

test('a chunk is a run of changed rows, unbroken by the annotations inside it', () => {
  const kinds = ['context', 'changed', 'annotation', 'changed', 'context', 'changed', 'gap', 'changed', 'changed'];

  assert.deepEqual(ReviewCoverage.chunksOf(kinds), [{ first: 1, last: 3 }, { first: 5, last: 5 }, { first: 7, last: 8 }]);
});

test('an annotation after the last changed row of a run does not end the chunk on itself', () => {
  assert.deepEqual(ReviewCoverage.chunksOf(['changed', 'annotation', 'context']), [{ first: 0, last: 0 }]);
});

test('rows with nothing changed have no chunks', () => {
  assert.deepEqual(ReviewCoverage.chunksOf(['context', 'annotation', 'gap']), []);
  assert.deepEqual(ReviewCoverage.chunksOf([]), []);
});

const FILE_BY = { target: 'commitfile:c1abcdef0000:src/a.rs', label: 'Commit c1abcde' };

test('a verdict on one file in a commit claims that file’s lines in the whole diff and its own superseded lines', () => {
  const [file] = COMMIT.files;

  assert.deepEqual(ReviewCoverage.commitFileClaims(COMMIT, file, FILE_BY), [
    { path: 'src/a.rs', keys: new Set(['old:2', 'new:2']), by: FILE_BY },
    { path: 'commit:c1abcdef0000:src/a.rs', whole: true, by: FILE_BY },
  ]);
});

test('a commit claims what a verdict on each of its files would', () => {
  assert.deepEqual(
    ReviewCoverage.commitClaims(COMMIT, COMMIT_BY),
    COMMIT.files.flatMap(file => ReviewCoverage.commitFileClaims(COMMIT, file, COMMIT_BY)),
  );
});

test('a verdict on one file in a commit leaves the commit’s other files unread', () => {
  const claims = ReviewCoverage.commitFileClaims(COMMIT, COMMIT.files[0], FILE_BY);
  const coverage = ReviewCoverage.commitCoverage(COMMIT, claims);

  assert.equal(coverage.state, 'partial');
  assert.equal(coverage.read, 2);
  assert.equal(coverage.changed, 3);
});

test('the chunk in hand is the one the cursor is on, read or not', () => {
  assert.equal(ReviewCoverage.chunkInHand([0, 3, 2], 0), 0);
  assert.equal(ReviewCoverage.chunkInHand([0, 3, 2], 2), 2);
});

test('with no cursor, the chunk in hand is the first with a line still to read', () => {
  assert.equal(ReviewCoverage.chunkInHand([0, 0, 2, 4], -1), 2);
});

test('with no cursor and every line read, no chunk is in hand', () => {
  assert.equal(ReviewCoverage.chunkInHand([0, 0], -1), -1);
  assert.equal(ReviewCoverage.chunkInHand([], -1), -1);
});

test('the share of a file read is a whole percentage that says 100 only when every line is read', () => {
  assert.equal(ReviewCoverage.percentRead({ changed: 1000, read: 997 }), 99);
  assert.equal(ReviewCoverage.percentRead({ changed: 1000, read: 1000 }), 100);
  assert.equal(ReviewCoverage.percentRead({ changed: 4, read: 1 }), 25);
});

test('the share of a file read says 0 only when no line is read', () => {
  assert.equal(ReviewCoverage.percentRead({ changed: 1000, read: 1 }), 1);
  assert.equal(ReviewCoverage.percentRead({ changed: 1000, read: 0 }), 0);
});

test('a file with no changed lines is all read once its state says so', () => {
  assert.equal(ReviewCoverage.percentRead({ changed: 0, read: 0, state: 'read' }), 100);
  assert.equal(ReviewCoverage.percentRead({ changed: 0, read: 0, state: 'nothing' }), 100);
  assert.equal(ReviewCoverage.percentRead({ changed: 0, read: 0, state: 'unread' }), 0);
});

const GONE_BY = { target: 'commit:c9abcdef0000', label: 'Commit c9abcde' };
const keysByPath = claims => Object.fromEntries(claims.map(claim => [claim.path, [...claim.keys].sort()]));

test('a commit verdict records the lines it reads in the whole diff, file by file', () => {
  assert.deepEqual(ReviewCoverage.commitReadLines(COMMIT), [
    { path: 'src/a.rs', lines: ['new:2', 'old:2'] },
    { path: 'src/new.rs', lines: ['new:7'] },
  ]);
});

test('a verdict on one file in a commit records only that file\'s lines', () => {
  assert.deepEqual(ReviewCoverage.commitReadLines(COMMIT, COMMIT.files[1]), [{ path: 'src/new.rs', lines: ['new:7'] }]);
});

test('a verdict on a commit no longer in the pull request reads the lines it read, where they are now', () => {
  const record = { head: EARLIER, claimed: [{ path: 'src/a.rs', lines: ['new:2-3', 'old:2'] }, { path: 'src/b.rs', lines: ['new:1'] }] };

  const claims = ReviewCoverage.orphanedCommitClaims(record, HEAD, LINEAGE, GONE_BY);

  assert.deepEqual(keysByPath(claims), { 'src/a.rs': ['new:5', 'new:6', 'old:2'], 'src/b.rs': ['new:1'] });
  assert.ok(claims.every(claim => claim.by === GONE_BY));
});

test('a verdict on a vanished commit recorded at this head reads its lines as they are', () => {
  const record = { head: HEAD, claimed: [{ path: 'src/a.rs', lines: ['new:2-3'] }] };

  assert.deepEqual(keysByPath(ReviewCoverage.orphanedCommitClaims(record, HEAD, LINEAGE, GONE_BY)), { 'src/a.rs': ['new:2', 'new:3'] });
});

test('a verdict on a vanished commit that recorded no lines reads nothing', () => {
  assert.deepEqual(ReviewCoverage.orphanedCommitClaims({ head: EARLIER }, HEAD, LINEAGE, GONE_BY), []);
  assert.deepEqual(ReviewCoverage.orphanedCommitClaims({ head: EARLIER, claimed: ['new:2-3'] }, HEAD, LINEAGE, GONE_BY), []);
});

const OWNING = { chapters: [{ id: 'one', passages: [{ id: 'k1', file: 'src/a.rs', start: 2, end: 3, number: '1.4', owns: ['new:2-3', 'old:2'] }] }] };
const keyedClaim = ReviewCoverage.readingClaimsIn(OWNING)[0];

test('a passage claims the lines it owns, removals included', () => {
  assert.equal(keyedClaim.path, 'src/a.rs');
  assert.deepEqual(keysOf(keyedClaim), ['new:2', 'new:3', 'old:2']);
  assert.deepEqual(keyedClaim.by, { target: 'passage:k1', label: 'Passage 1.4' });
  assert.deepEqual(ReviewCoverage.fileCoverage('src/a.rs', MODIFIED, [keyedClaim]).unread, [{ side: 'old', start: 4, end: 4 }]);
});

test('claimedLines of a keyed claim lists its ranges', () => {
  assert.deepEqual(ReviewCoverage.claimedLines(keyedClaim, MODIFIED), ['new:2-3', 'old:2']);
});

test('changedSince of a keyed claim counts owned lines rewritten since', () => {
  const now = { path: 'src/a.rs', keys: new Set(['new:2', 'new:3', 'new:4', 'new:5', 'new:6', 'old:2']), by: { target: 'passage:k1' } };
  const record = { head: EARLIER, claimed: ['new:2-3', 'old:2'] };

  assert.equal(ReviewCoverage.changedSince(now, record, HEAD, LINEAGE, NOW), 3);
});

test('coveredElsewhere works for a keyed claim', () => {
  assert.deepEqual(ReviewCoverage.coveredElsewhere(keyedClaim, recorded('file:src/a.rs'), MODIFIED), ['All files']);
  assert.deepEqual(ReviewCoverage.coveredElsewhere(keyedClaim, recorded('passage:s1'), MODIFIED), []);
});

const BULK = {
  id: 'r-b1', weight: 'bulk', number: '3.1',
  owns: { 'meta/plan.md': ['new:1-6'], 'meta/work.md': ['new:2', 'old:4'] },
  covers: { 'meta/plan.md': ['new:1-4'], 'meta/work.md': ['new:2', 'old:4'] },
  toRead: { 'meta/plan.md': ['new:5-6'], 'meta/work.md': [] },
};
const WITH_BULK = { chapters: [{ id: 'r', passages: [BULK] }] };
const PLAN_ADDED = { hunks: [{ o: 0, n: 1, l: ['+1', '+2', '+3', '+4', '+5', '+6'] }] };

test('a bulk passage claims its covered lines, one claim per path, with confirms', () => {
  const bulkClaims = ReviewCoverage.readingClaimsIn(WITH_BULK);

  assert.deepEqual(bulkClaims.map(claim => [claim.path, [...claim.keys], claim.by]), [
    ['meta/plan.md', ['new:1', 'new:2', 'new:3', 'new:4'], { target: 'passage:r-b1', label: 'Passage 3.1', confirms: true }],
    ['meta/work.md', ['new:2', 'old:4'], { target: 'passage:r-b1', label: 'Passage 3.1', confirms: true }],
  ]);
});

test('lines a bulk passage leaves to read are claimed by nothing', () => {
  const bulkClaims = ReviewCoverage.readingClaimsIn(WITH_BULK);

  const coverage = ReviewCoverage.fileCoverage('meta/plan.md', PLAN_ADDED, bulkClaims);

  assert.equal(coverage.read, 4);
  assert.deepEqual(coverage.unread, [{ side: 'new', start: 5, end: 6 }]);
});

test('a decision that logs an entry claims its lines with confirms', () => {
  const logged = {
    decisionLog: { plan: 'meta/plan.md' },
    design: { decisions: [{ id: 'd-cache', logged: 'D1', logLines: ['new:5-6'] }, { id: 'd-other' }] },
    chapters: [{ id: 'c', passages: [], decisions: [{ id: 'd-chapter', logged: 'D2', logLines: ['new:1'] }] }],
  };

  assert.deepEqual(ReviewCoverage.readingClaimsIn(logged).map(claim => [claim.path, [...claim.keys], claim.by]), [
    ['meta/plan.md', ['new:5', 'new:6'], { target: 'design:d-cache', label: 'Decision d-cache', confirms: true }],
    ['meta/plan.md', ['new:1'], { target: 'design:d-chapter', label: 'Decision d-chapter', confirms: true }],
  ]);
});

test('a verdict recorded on lines of several files stands on each file\'s own lines', () => {
  const [plan] = ReviewCoverage.readingClaimsIn(WITH_BULK);
  const record = {
    status: 'ok', head: 'old',
    claimed: [{ path: 'meta/plan.md', lines: ['new:1-2'] }, { path: 'meta/work.md', lines: ['new:2'] }],
  };

  const standing = ReviewCoverage.standingClaim(plan, record, 'now', { old: { 'meta/plan.md': 'same' } });

  assert.deepEqual([...standing.keys], ['new:1', 'new:2']);
});

const FAMILY_FILE = 'tests/fetch.rs';
const FAMILY_DIFF = { hunks: [{ o: 0, n: 1, l: Array.from({ length: 13 }, (_, k) => `+line ${k + 1}`) }] };
const FAMILY_CONTENT = {
  chapters: [{
    id: 'f',
    passages: [{
      id: 'f-t1', file: FAMILY_FILE, start: 1, end: 13,
      cases: [
        { name: 'first', line: 2, end: 6 },
        {
          name: 'second', line: 9, end: 13, head: [7, 9],
          runs: [
            { kind: 'same', lines: [10, 11], first: [3, 4] },
            { kind: 'differs', lines: [12, 12], first: [5, 5] },
            { kind: 'same', lines: [13, 13], first: [6, 6] },
          ],
        },
      ],
    }],
  }],
};
const MARKS_BY = { target: 'lines:' + FAMILY_FILE, label: 'your line marks' };
const unreadIn = coverage => coverage.unread.map(range => `${range.start}-${range.end}`);

test('a later case\'s lines as in the first case are read once the first case\'s are', () => {
  const marks = ReviewCoverage.lineMarkClaims(FAMILY_FILE, ['new:1-6'], MARKS_BY);

  const claims = ReviewCoverage.withEchoes(marks, ReviewCoverage.familyEchoes(FAMILY_CONTENT));

  assert.deepEqual(unreadIn(ReviewCoverage.fileCoverage(FAMILY_FILE, FAMILY_DIFF, claims)), ['12-12']);
});

test('nothing of a later case is read through the first until the first is read', () => {
  const marks = ReviewCoverage.lineMarkClaims(FAMILY_FILE, ['new:12'], MARKS_BY);

  const claims = ReviewCoverage.withEchoes(marks, ReviewCoverage.familyEchoes(FAMILY_CONTENT));

  assert.deepEqual(unreadIn(ReviewCoverage.fileCoverage(FAMILY_FILE, FAMILY_DIFF, claims)), ['1-11', '13-13']);
});

test('a line read through the first case says so, beside what read the first', () => {
  const marks = ReviewCoverage.lineMarkClaims(FAMILY_FILE, ['new:3'], MARKS_BY);

  const claims = ReviewCoverage.withEchoes(marks, ReviewCoverage.familyEchoes(FAMILY_CONTENT));

  assert.deepEqual(ReviewCoverage.readersAt(claims, FAMILY_FILE, 'new', 10), ['your line marks, as in the first case']);
  assert.deepEqual(ReviewCoverage.readersAt(claims, FAMILY_FILE, 'new', 3), ['your line marks']);
});

test('a later case\'s heading is read with the first case\'s declaration', () => {
  const echoes = ReviewCoverage.familyEchoes(FAMILY_CONTENT)[FAMILY_FILE];

  assert.deepEqual([7, 8, 9].map(line => echoes.get(`new:${line}`)), ['new:2', 'new:2', 'new:2']);
  assert.equal(echoes.get('new:12'), undefined);
});
