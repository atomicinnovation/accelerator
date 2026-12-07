(function (root) {
  'use strict';

  const QUOTED = /`([^`]+)`/g;

  const keyOf = (caseIndex, valueIndex) => `${caseIndex}:${valueIndex}`;

  function checkedValue(passage, caseIndex, text) {
    const values = passage.cases[caseIndex].values || [];
    const at = values.findIndex(value => value.text === text);
    return { value: text, found: at >= 0 && values[at].at.length > 0, key: keyOf(caseIndex, at) };
  }

  function piecesOf(passage, caseIndex, text) {
    const pieces = [];
    let from = 0;
    for (const quoted of String(text || '').matchAll(QUOTED)) {
      if (quoted.index > from) pieces.push({ text: text.slice(from, quoted.index) });
      pieces.push(checkedValue(passage, caseIndex, quoted[1]));
      from = quoted.index + quoted[0].length;
    }
    if (from < String(text || '').length) pieces.push({ text: text.slice(from) });
    return pieces;
  }

  function summarisedCase(passage, said, caseIndex) {
    const c = passage.cases[caseIndex], entry = said[c.name] || {};
    return {
      index: caseIndex,
      name: c.name,
      line: c.line,
      outcome: entry.outcome ? checkedValue(passage, caseIndex, entry.outcome) : null,
      summary: piecesOf(passage, caseIndex, entry.summary),
      cells: (entry.cells || []).map(cell => piecesOf(passage, caseIndex, cell)),
    };
  }

  function byOutcome(passage, cases) {
    const outcomes = (passage.familySummary.outcomes || {});
    const groups = new Map();
    cases.forEach(c => {
      const outcome = c.outcome ? c.outcome.value : '';
      if (!groups.has(outcome)) groups.set(outcome, { outcome, meaning: outcomes[outcome] || '', cases: [] });
      groups.get(outcome).cases.push(c);
    });
    return [...groups.values()].map(group => {
      const held = group.cases.filter(c => c.outcome && c.outcome.found);
      return { ...group, found: held.length, keys: held.map(c => c.outcome.key) };
    });
  }

  function summaryOf(passage) {
    if (!passage.familySummary || !passage.familyView || !passage.cases) return null;
    const said = passage.familySummary.byTest || {};
    const cases = passage.cases.map((c, caseIndex) => summarisedCase(passage, said, caseIndex));
    if (passage.familyView === 'outcomes') return { view: 'outcomes', groups: byOutcome(passage, cases) };
    const columns = passage.familySummary.columns || [];
    return { view: 'scenarios', columns, rows: cases.map(c => ({ ...c, cells: columns.map((_, k) => c.cells[k] || []) })) };
  }

  const linesIn = ([from, to]) => (from === undefined ? 0 : to - from + 1);
  const linesOfKind = (c, kind) => c.runs.filter(run => run.kind === kind).reduce((sum, run) => sum + linesIn(run.lines), 0);

  const laterCases = passage => (passage.cases || []).slice(1).map((c, k) => ({
    index: k + 1, from: c.head[0], to: c.end, case: c, differing: linesOfKind(c, 'differs'), same: linesOfKind(c, 'same'),
  }));

  function caseAt(passage, line) {
    const [first] = passage.cases || [];
    if (first && passage.start <= line && line <= first.end) return 0;
    const later = laterCases(passage).find(c => c.from <= line && line <= c.to);
    return later ? later.index : -1;
  }

  const onLines = ([from, to]) => ([line]) => from <= line && line <= to;

  function valuesWithin(passage, caseIndex, lines) {
    return (passage.cases[caseIndex].values || [])
      .map((value, valueIndex) => ({ value: value.text, found: true, key: keyOf(caseIndex, valueIndex), at: value.at }))
      .filter(value => value.at.some(onLines(lines)))
      .map(({ at, ...value }) => value);
  }

  const spansOn = (spans, line) => (spans || []).filter(([at]) => at === line);

  function marksOn(passage, caseIndex, line) {
    const c = passage.cases[caseIndex];
    const differs = caseIndex ? spansOn(c.differs, line).map(([, from, to]) => ({ from, to, kind: 'diff' })) : [];
    const values = (c.values || []).flatMap((value, valueIndex) => spansOn(value.at, line)
      .map(([, from, to]) => ({ from, to, kind: 'value', key: keyOf(caseIndex, valueIndex) })));
    return [...differs, ...values];
  }

  const firstMarksOn = (passage, caseIndex, line) => spansOn(passage.cases[caseIndex].firstDiffers, line)
    .map(([, from, to]) => ({ from, to, kind: 'diff' }));

  const TestFamilies = { summaryOf, laterCases, caseAt, valuesWithin, marksOn, firstMarksOn };
  if (typeof module === 'object' && module.exports) module.exports = TestFamilies;
  else root.TestFamilies = TestFamilies;
})(typeof window !== 'undefined' ? window : globalThis);
