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

  function pendingChapterOf(content, path) {
    const file = (content.files || []).find(each => each.path === path);
    return (file && pendingChapters(content).find(chapter => chapter.id === file.chapter)) || null;
  }

  function awaitingCheck(content, finding) {
    if (!finding.file || findingChecks(content).some(({ check }) => check.id === finding.id)) return null;
    return pendingChapterOf(content, finding.file);
  }

  const isPassageOf = (passageId, chapterId) => passageId.startsWith(chapterId + '-')
    && PASSAGE_NUMBER.test(passageId.slice(chapterId.length + 1));

  function awaitingChapter(content, decision, carried) {
    if ((carried || []).length) return null;
    return pendingChapters(content).find(chapter => decision.chapter === chapter.id
      || (decision.carriedBy || []).some(passageId => isPassageOf(passageId, chapter.id))) || null;
  }

  const decisionsOf = content => [content.design || {}, ...(content.chapters || [])]
    .flatMap(holder => holder.decisions || []).filter(decision => decision.id);

  const seenOf = content => ({
    chapters: (content.chapters || []).map(chapter => chapter.id),
    decisions: Object.fromEntries(decisionsOf(content).map(decision => [decision.id, decision.digest || ''])),
    findings: (content.findings || []).map(finding => finding.id),
  });

  function arrivals(seen, content) {
    if (!seen) return { chapters: [], decisions: [], findings: [] };
    const now = seenOf(content), decisionsSeen = seen.decisions || {};
    const unseen = (ids, before) => ids.filter(id => !(before || []).includes(id));
    return {
      chapters: unseen(now.chapters, seen.chapters),
      decisions: Object.keys(now.decisions).filter(id => !(id in decisionsSeen)),
      findings: unseen(now.findings, seen.findings),
    };
  }

  const isRevised = (record, decision) => !!(record && record.status && record.seen && decision.digest && record.seen !== decision.digest);

  const DeckRelease = { pendingChapters, isReady, findingChecks, pendingChapterOf, awaitingCheck, awaitingChapter, seenOf, arrivals, isRevised };
  if (typeof module === 'object' && module.exports) module.exports = DeckRelease;
  else root.DeckRelease = DeckRelease;
})(typeof window !== 'undefined' ? window : globalThis);
