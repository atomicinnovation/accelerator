const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const TestFamilies = require(path.join(__dirname, '..', 'assets', 'test-families.js'));

const REFUSALS = {
  id: 'f-t1',
  file: 'tests/fetch.rs',
  familyView: 'outcomes',
  familySummary: {
    outcomes: { E_MISMATCH: 'issued for another call', E_LIVE: 'being presented now' },
    byTest: {
      an_arxiv_ticket: { outcome: 'E_MISMATCH', summary: 'names `fetch arxiv` as its issuer' },
      a_live_ticket: { outcome: 'E_LIVE', summary: 'held through `hold`' },
      another_doi: { outcome: 'E_MISMATCH', summary: 'names `differing: doi`' },
    },
  },
  cases: [
    {
      name: 'an_arxiv_ticket', line: 2, end: 6,
      values: [{ text: 'E_MISMATCH', at: [[5, 9, 19]] }, { text: 'fetch arxiv', at: [[5, 30, 41]] }],
    },
    {
      name: 'a_live_ticket', line: 9, end: 13, head: [7, 9],
      differs: [[12, 4, 30]], firstDiffers: [[5, 4, 28]],
      runs: [
        { kind: 'same', lines: [10, 11], first: [3, 4] },
        { kind: 'differs', lines: [12, 12], first: [5, 5] },
        { kind: 'same', lines: [13, 13], first: [6, 6] },
      ],
      values: [{ text: 'E_LIVE', at: [[12, 9, 15]] }, { text: 'hold', at: [] }],
    },
    {
      name: 'another_doi', line: 16, end: 20, head: [14, 16],
      runs: [{ kind: 'same', lines: [17, 20], first: [3, 6] }],
      values: [{ text: 'E_MISMATCH', at: [[19, 9, 19]] }, { text: 'differing: doi', at: [[19, 40, 54]] }],
    },
  ],
};

test('cases expecting different outcomes are grouped by outcome, in the order first met', () => {
  const summary = TestFamilies.summaryOf(REFUSALS);

  assert.equal(summary.view, 'outcomes');
  assert.deepEqual(summary.groups.map(group => [group.outcome, group.meaning, group.cases.map(c => c.name)]), [
    ['E_MISMATCH', 'issued for another call', ['an_arxiv_ticket', 'another_doi']],
    ['E_LIVE', 'being presented now', ['a_live_ticket']],
  ]);
});

test('an outcome is counted as found in the cases of its group that hold it', () => {
  const [mismatch] = TestFamilies.summaryOf(REFUSALS).groups;

  assert.deepEqual([mismatch.found, mismatch.cases.length], [2, 2]);
  assert.deepEqual(mismatch.keys, ['0:0', '2:0']);
});

test('a summary is its words and the values it quotes, each found in its case or not', () => {
  const [, live] = TestFamilies.summaryOf(REFUSALS).groups;

  assert.deepEqual(live.cases[0].summary, [
    { text: 'held through ' },
    { value: 'hold', found: false, key: '1:1' },
  ]);
  assert.deepEqual(live.cases[0].outcome, { value: 'E_LIVE', found: true, key: '1:0' });
});

test('a case of the summary links to its line in the family\'s file', () => {
  const [mismatch] = TestFamilies.summaryOf(REFUSALS).groups;

  assert.deepEqual(mismatch.cases.map(c => [c.index, c.line]), [[0, 2], [2, 16]]);
});

const SCENARIOS = {
  ...REFUSALS,
  familyView: 'scenarios',
  familySummary: {
    columns: ['Ticket'],
    byTest: {
      an_arxiv_ticket: { outcome: 'E_MISMATCH', cells: ['`fetch arxiv`'] },
      a_live_ticket: { outcome: 'E_MISMATCH' },
    },
  },
};

test('cases expecting one outcome are rows under the columns the summary names', () => {
  const summary = TestFamilies.summaryOf(SCENARIOS);

  assert.equal(summary.view, 'scenarios');
  assert.deepEqual(summary.columns, ['Ticket']);
  assert.deepEqual(summary.rows.map(row => row.name), ['an_arxiv_ticket', 'a_live_ticket', 'another_doi']);
  assert.deepEqual(summary.rows[0].cells, [[{ value: 'fetch arxiv', found: true, key: '0:1' }]]);
  assert.deepEqual(summary.rows[1].cells, [[]]);
});

test('a family with no summary has none', () => {
  assert.equal(TestFamilies.summaryOf({ ...REFUSALS, familySummary: undefined, familyView: undefined }), null);
});

test('each later case reads from its head to its end', () => {
  assert.deepEqual(TestFamilies.laterCases(REFUSALS).map(c => [c.index, c.from, c.to]), [[1, 7, 13], [2, 14, 20]]);
});

test('the values a run of a case holds are those found on its lines', () => {
  const [live, another] = TestFamilies.laterCases(REFUSALS);

  assert.deepEqual(TestFamilies.valuesWithin(REFUSALS, live.index, [10, 11]), []);
  assert.deepEqual(TestFamilies.valuesWithin(REFUSALS, another.index, [17, 20]).map(v => v.key), ['2:0', '2:1']);
});

test('the marks on a line are its differences and the values found on it', () => {
  const marks = TestFamilies.marksOn(REFUSALS, 1, 12);

  assert.deepEqual(marks, [
    { from: 4, to: 30, kind: 'diff' },
    { from: 9, to: 15, kind: 'value', key: '1:0' },
  ]);
});

test('the first case\'s line beside a later case is marked where that case differs', () => {
  assert.deepEqual(TestFamilies.firstMarksOn(REFUSALS, 1, 5), [{ from: 4, to: 28, kind: 'diff' }]);
  assert.deepEqual(TestFamilies.firstMarksOn(REFUSALS, 1, 3), []);
});

test('a line belongs to the case whose lines hold it, the first case from the passage\'s start', () => {
  const family = { ...REFUSALS, start: 1 };

  assert.deepEqual([1, 6, 7, 13, 14, 20, 21].map(line => TestFamilies.caseAt(family, line)), [0, 0, 1, 1, 2, 2, -1]);
});

test('a later case counts the lines that differ and those as in the first case', () => {
  assert.deepEqual(TestFamilies.laterCases(REFUSALS).map(c => [c.differing, c.same]), [[1, 3], [0, 4]]);
});
