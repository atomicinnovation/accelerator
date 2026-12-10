(function (root) {
  'use strict';

  const WORD_CHARACTER = 'A-Za-z0-9_';
  const escapeRegExp = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const keyOf = term => String(term.term || '').toLowerCase();
  const isEssential = passage => (passage.weight || 'essential') === 'essential';

  function defined(content) {
    const terms = new Map();
    (content.chapters || []).forEach(chapter => (chapter.domain || []).forEach(term => {
      if (term.term && !terms.has(keyOf(term))) terms.set(keyOf(term), { ...term, chapter: chapter.id });
    }));
    return [...terms.values()];
  }

  const readerText = passage => [
    passage.title, passage.fit, passage.why, passage.risk,
    ...(passage.checks || []).flatMap(check => [check.question, check.problem]),
    ...(passage.focus || []).map(focus => focus.why),
  ].filter(Boolean).join('\n');

  function matcher(term) {
    const phrase = escapeRegExp(term.term.trim()).replace(/\s+/g, '\\s+');
    const usesThePhrase = new RegExp(`(?<![${WORD_CHARACTER}-])${phrase}(?:e?s)?(?![${WORD_CHARACTER}-])`, 'i');
    const namesTheIdentifier = term.code ? new RegExp(`(?<![${WORD_CHARACTER}])${escapeRegExp(term.code)}(?![${WORD_CHARACTER}])`) : null;
    return ({ text, code }) => usesThePhrase.test(text)
      || (!!namesTheIdentifier && (namesTheIdentifier.test(text) || namesTheIdentifier.test(code)));
  }

  function index(content, codeOf) {
    const terms = defined(content).map(term => ({ term, shows: matcher(term) }));
    const tour = (content.chapters || []).flatMap(chapter => (chapter.passages || []).filter(isEssential));
    const shownAt = new Map(tour.map(passage => {
      const read = { text: readerText(passage), code: codeOf(passage) || '' };
      return [passage.id, terms.filter(({ shows }) => shows(read)).map(({ term }) => term)];
    }));
    const firstPassages = new Map();
    tour.forEach(passage => shownAt.get(passage.id).forEach(term => {
      if (!firstPassages.has(keyOf(term))) firstPassages.set(keyOf(term), passage.id);
    }));
    return {
      at: passage => shownAt.get(passage.id) || [],
      firstAt: term => firstPassages.get(keyOf(term)) || null,
    };
  }

  const anchorOf = term => 'term-' + keyOf(term).replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

  const asName = text => String(text || '').replace(/`/g, '').trim().toLowerCase();
  function withoutNamed(terms, names) {
    const named = new Set(names.map(asName));
    return terms.filter(term => !named.has(asName(term.term)) && !(term.code && named.has(asName(term.code))));
  }

  const PassageTerms = { defined, index, anchorOf, withoutNamed };
  if (typeof module === 'object' && module.exports) module.exports = PassageTerms;
  else root.PassageTerms = PassageTerms;
})(typeof window !== 'undefined' ? window : globalThis);
