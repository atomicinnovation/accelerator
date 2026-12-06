(function (root) {
  'use strict';

  const DECLARED = [['decisions', 'decision', 'decision'], ['abstractions', 'abstraction', 'name'], ['invariants', 'invariant', 'text'], ['risks', 'risk', 'text']];

  const resolvedTests = item => (item.tests || []).flatMap(test => (test.hits || []).map(hit => `${hit.file}::${hit.name}`));
  const namedTests = item => [...(item.pinnedBy || []).map(test => (typeof test === 'string' ? test : `${test.file}::${test.name}`)), ...resolvedTests(item)];

  function isPinned(item) {
    return (item.pinnedBy || []).length > 0 || (item.pinnedIn || []).length > 0 || resolvedTests(item).length > 0;
  }

  const row = (kind, id, label, item) => ({ kind, id, label, pinned: isPinned(item), passages: item.pinnedIn || [], tests: namedTests(item) });

  function declaredIn(holder) {
    return DECLARED.flatMap(([collection, kind, labelledBy]) => (holder[collection] || [])
      .filter(item => item.id)
      .map(item => row(kind, item.id, item[labelledBy] || item.id, item)));
  }

  function declaredAnywhere(content) {
    const rows = new Map();
    [content.design || {}, ...(content.chapters || [])].forEach(holder => declaredIn(holder).forEach(each => {
      if (!rows.has(each.id)) rows.set(each.id, each);
    }));
    (content.acs || []).forEach(criterion => rows.set(`ac-${criterion.n}`, row('criterion', `ac-${criterion.n}`, criterion.label || `Criterion ${criterion.n}`, criterion)));
    return rows;
  }

  const isTestPassage = passage => passage.part === 'tests';
  const firstPin = passage => (passage.pins || [])[0] || null;

  function pinMap(chapter, content) {
    const everywhere = declaredAnywhere(content), rows = new Map(declaredIn(chapter).map(each => [each.id, each]));
    (chapter.passages || []).filter(isTestPassage).flatMap(passage => passage.pins || []).forEach(pin => {
      if (!rows.has(pin) && everywhere.has(pin)) rows.set(pin, everywhere.get(pin));
    });
    return [...rows.values()];
  }

  function deckPinMap(content) {
    const rows = new Map();
    (content.chapters || []).forEach(chapter => pinMap(chapter, content).forEach(each => {
      if (!rows.has(each.id)) rows.set(each.id, each);
    }));
    declaredAnywhere(content).forEach((each, id) => {
      if (!rows.has(id)) rows.set(id, each);
    });
    return [...rows.values()];
  }

  function pinRuns(passages) {
    const runs = [];
    passages.filter(isTestPassage).forEach(passage => {
      const pin = firstPin(passage), current = runs[runs.length - 1];
      if (current && (!pin || pin === current.pin)) current.passages.push(passage.id);
      else runs.push({ pin, passages: [passage.id] });
    });
    return runs;
  }

  const TestPins = { isPinned, pinMap, deckPinMap, pinRuns };
  if (typeof module === 'object' && module.exports) module.exports = TestPins;
  else root.TestPins = TestPins;
})(typeof window !== 'undefined' ? window : globalThis);
