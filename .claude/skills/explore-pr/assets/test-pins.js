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

  const TESTS_LAYER = 'tests';
  const NOT_HELPERS = new Set(['test', 'impl', 'module']);
  const symbolIndex = () => root.SymbolIndex || require('./symbol-index.js');

  const isBulk = passage => passage.weight === 'bulk';
  function ownedHeadLines(passage) {
    if (isBulk(passage)) return [];
    return (passage.owns || []).filter(span => span.startsWith('new:')).flatMap(span => {
      const [first, last = first] = span.slice(4).split('-').map(Number);
      return Array.from({ length: last - first + 1 }, (_, k) => first + k);
    });
  }
  const owns = (passage, path, line) => passage.file === path && ownedHeadLines(passage).includes(line);

  function headLines(diff, path) {
    const lines = [];
    for (const hunk of ((diff || {})[path] || {}).hunks || []) {
      let number = hunk.n;
      for (const line of hunk.l) {
        if (line[0] === '-') continue;
        lines[number - 1] = line.slice(1);
        number += 1;
      }
    }
    return Array.from(lines, line => line || '');
  }

  const ATTRIBUTE = /^(#!?\[|@)/;
  const COMMENT = /^(\/\/\/?|#(?![[!])|\/\*\*?|\*\/?)\s?/;
  const DOCSTRING = /^[rbuRBU]?("""|''')/;
  function docAbove(lines, at) {
    const doc = [];
    for (let k = at - 1; k >= 0; k--) {
      const line = lines[k].trim();
      if (ATTRIBUTE.test(line)) continue;
      if (!COMMENT.test(line)) break;
      doc.unshift(line.replace(COMMENT, '').replace(/\*\/$/, '').trim());
    }
    return doc;
  }
  function docBelow(lines, at) {
    const opened = (lines[at + 1] || '').trim().match(DOCSTRING);
    if (!opened) return [];
    const doc = [];
    for (let k = at + 1; k < lines.length; k++) {
      const line = k === at + 1 ? lines[k].trim().replace(DOCSTRING, '') : lines[k].trim();
      const closes = line.indexOf(opened[1]);
      doc.push(closes < 0 ? line : line.slice(0, closes));
      if (closes >= 0) break;
    }
    return doc;
  }
  function inTheCode(definition, diff) {
    if (!definition.changed) return { declaration: (definition.text || '').split('\n')[0].trim(), doc: '' };
    const lines = headLines(diff, definition.path), at = definition.line - 1;
    return { declaration: (lines[at] || '').trim(), doc: [...docAbove(lines, at), ...docBelow(lines, at)].filter(Boolean).join(' ') };
  }

  const explanationOf = passage => (!passage || passage.weight === 'routine' ? '' : passage.note || passage.title || '');

  function helperFirstUses(passages, symbols, diff, layerOf, record) {
    const index = symbolIndex();
    const isHelper = definition => definition.side === 'new' && !NOT_HELPERS.has(definition.kind) && layerOf(definition.path) === TESTS_LAYER;
    passages.filter(isTestPassage).forEach(passage => {
      const keys = ownedHeadLines(passage).map(line => `new:${line}`);
      index.occurrencesIn(symbols, diff, passage.file, keys).forEach(occurrence => {
        const { name, qualifier, shape } = occurrence;
        const [definition] = index.definitionsOf(symbols, name, { path: passage.file, side: 'new', qualifier, shape });
        if (!definition || !isHelper(definition) || owns(passage, definition.path, definition.line)) return;
        if (!index.callsAsItself(symbols, definition, occurrence)) return;
        const owner = passages.find(each => owns(each, definition.path, definition.line));
        record(passage, `${definition.path}:${definition.line}`, {
          kind: 'helper', name, path: definition.path, line: definition.line, qualifier: definition.qualifier || '',
          explainedBy: owner ? owner.id : null, explanation: explanationOf(owner), ...inTheCode(definition, diff),
        });
      });
    });
  }

  const basenameOf = path => path.split('/').pop();
  const filesOf = passage => (passage.spans ? passage.spans.map(span => span.file) : [passage.file]);
  const suffixOf = path => { const name = basenameOf(path), dot = name.lastIndexOf('.'); return dot > 0 ? name.slice(dot) : ''; };
  const isSource = (symbols, path) => Object.values(symbols.languages || {}).some(language => language.suffixes.includes(suffixOf(path)));

  function fixtureFirstUses(passages, symbols, diff, layerOf, record) {
    const tests = passages.filter(isTestPassage);
    const holding = ref => {
      const [file, name] = ref.split('::');
      return tests.find(passage => passage.file === file && (passage.testsHeld || []).some(held => held.name === name));
    };
    const names = (passage, basename) => {
      const head = headLines(diff, passage.file);
      return ownedHeadLines(passage).some(line => (head[line - 1] || '').includes(basename));
    };
    const claims = passages.filter(passage => passage.claim && passage.claim.kind === 'fixture');
    Object.keys(diff || {}).filter(path => layerOf(path) === TESTS_LAYER && !isSource(symbols, path)).forEach(path => {
      const loaders = claims.filter(claim => filesOf(claim).includes(path)).flatMap(claim => (claim.claim.loadedBy || []).map(holding));
      const first = tests.find(passage => loaders.includes(passage) || names(passage, basenameOf(path)));
      if (!first) return;
      const owner = passages.find(passage => filesOf(passage).includes(path));
      record(first, path, {
        kind: 'fixture', name: basenameOf(path), path, line: 1,
        explainedBy: owner ? owner.id : null, explanation: explanationOf(owner),
      });
    });
  }

  function firstUses(passages, symbols, diff, { layerOf }) {
    const recorded = new Set(), found = new Map();
    const record = (passage, key, entry) => {
      if (recorded.has(key)) return;
      recorded.add(key);
      if (!found.has(passage.id)) found.set(passage.id, []);
      found.get(passage.id).push(entry);
    };
    helperFirstUses(passages, symbols, diff, layerOf, record);
    fixtureFirstUses(passages, symbols, diff, layerOf, record);
    return new Map(passages.filter(passage => found.has(passage.id)).map(passage => [passage.id, found.get(passage.id)]));
  }

  const NOTHING = '—';
  const asCode = text => (text.includes('`') ? text : `\`${text}\``);
  const caseValue = value => (value === NOTHING ? { text: NOTHING, tone: 'none' } : asCode(value));

  function familyMatrix(passage) {
    const table = passage.familyTable;
    if (!table) return null;
    const lineOf = new Map(passage.cases.map(c => [c.name, c.line]));
    return {
      id: `family-${passage.id}`,
      kind: 'matrix',
      title: `Where the ${passage.cases.length} cases differ`,
      rowLabel: 'Case',
      colLabel: 'Where it differs',
      rows: table.rows.map(row => ({ text: row.name, link: `${passage.file}:${lineOf.get(row.name)}` })),
      cols: table.columns.map(asCode),
      cells: table.rows.map(row => row.values.map(caseValue)),
    };
  }

  const TestPins = { isPinned, pinMap, deckPinMap, pinRuns, firstUses, familyMatrix };
  if (typeof module === 'object' && module.exports) module.exports = TestPins;
  else root.TestPins = TestPins;
})(typeof window !== 'undefined' ? window : globalThis);
