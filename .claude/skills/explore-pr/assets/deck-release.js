(function (root) {
  'use strict';

  const PASSAGE_NUMBER = /^[psb]\d+$/;

  const pendingChapters = content => (content.pending || []).map(chapter => ({ ...chapter, title: chapter.title || chapter.id }));

  const isReady = (content, chapterId) => !pendingChapters(content).some(chapter => chapter.id === chapterId)
    && (content.chapters || []).some(chapter => chapter.id === chapterId);

  function findingChecks(content) {
    const designLevel = (content.findingChecks || []).map(check => ({ check, chapter: check.chapter || null }));
    const inChapters = (content.chapters || []).flatMap(chapter => (chapter.findingChecks || []).map(check => ({ check, chapter: chapter.id })));
    return [...designLevel, ...inChapters];
  }

  const isPassageOf = (passageId, chapterId) => passageId.startsWith(chapterId + '-')
    && PASSAGE_NUMBER.test(passageId.slice(chapterId.length + 1));

  function awaitingChapter(content, decision, carried) {
    if ((carried || []).length) return null;
    return pendingChapters(content).find(chapter => decision.chapter === chapter.id
      || (decision.carriedBy || []).some(passageId => isPassageOf(passageId, chapter.id))) || null;
  }

  const DeckRelease = { pendingChapters, isReady, findingChecks, awaitingChapter };
  if (typeof module === 'object' && module.exports) module.exports = DeckRelease;
  else root.DeckRelease = DeckRelease;
})(typeof window !== 'undefined' ? window : globalThis);
