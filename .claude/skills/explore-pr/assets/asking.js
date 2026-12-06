(function (root) {
  'use strict';

  const ReviewCoverage = typeof module === 'object' && module.exports ? require('./review-coverage.js') : root.ReviewCoverage;

  const QUESTION_LIMIT = 2000;
  const ID_RANDOM_DIGITS = 4;
  const SPAN = /^(.+):(\d+)-(\d+)$/;

  function newId(now, random, taken = new Set()) {
    const drawn = Math.floor(random * 36 ** ID_RANDOM_DIGITS).toString(36).padStart(ID_RANDOM_DIGITS, '0');
    const first = `q-${now.toString(36)}-${drawn}`;
    let id = first;
    for (let again = 2; taken.has(id); again++) id = `${first}-${again}`;
    return id;
  }

  const answerOf = (ask, answers) => (answers || []).find(answer => answer.ask === ask.id) || null;
  const byAskedAt = (a, b) => String(a.askedAt).localeCompare(String(b.askedAt));
  const standing = asks => (asks || []).filter(ask => !ask.withdrawn);

  const unseenAsk = answer => ({ id: answer.ask, target: answer.target, question: answer.question, askedAt: answer.answeredAt, held: false });

  function threadOf(target, asks, answers) {
    const known = new Set((asks || []).map(ask => ask.id));
    const held = standing(asks).filter(ask => ask.target === target).map(ask => ({ ...ask, held: true }));
    const unseen = (answers || []).filter(answer => answer.target === target && !known.has(answer.ask)).map(unseenAsk);
    return [...held, ...unseen].sort(byAskedAt).map(ask => ({ ask, answer: answerOf(ask, answers) }));
  }

  const openQuestions = (asks, answers) => standing(asks).filter(ask => !answerOf(ask, answers)).sort(byAskedAt);

  const awaitingFold = (asks, answers) => standing(asks).filter(ask => {
    const answer = answerOf(ask, answers);
    return ask.keep && answer && !answer.folded;
  }).sort(byAskedAt);

  function citedLines(cite) {
    const span = SPAN.exec(cite.where || '');
    if (!span) return null;
    const first = Number(span[2]), last = Number(span[3]);
    return { path: span[1], lines: Array.from({ length: last - first + 1 }, (_, step) => first + step) };
  }

  const carriedNow = fileLineage => new Set((fileLineage.new || [])
    .flatMap(([, now, length]) => Array.from({ length }, (_, step) => now + step)));

  function citeChangedSince(cite, given, diff) {
    const cited = citedLines(cite);
    if (!cited) return false;
    const fileLineage = given[cited.path];
    if (fileLineage === 'same') return false;
    if (!fileLineage) return true;
    const carried = carriedNow(fileLineage);
    const changed = new Set(ReviewCoverage.changedLinesOf((diff || {})[cited.path] || { hunks: [] })
      .filter(line => line.side === 'new').map(line => line.line));
    return cited.lines.some(line => changed.has(line) && !carried.has(line));
  }

  function isStale(answer, { head, lineage, diff }) {
    if (!answer.head || answer.head === head) return false;
    const given = (lineage || {})[answer.head] || {};
    return (answer.cites || []).some(cite => citeChangedSince(cite, given, diff));
  }

  function fenced(text) {
    const longestRun = Math.max(0, ...(String(text).match(/`+/g) || []).map(run => run.length));
    const fence = '`'.repeat(Math.max(3, longestRun + 1));
    return `${fence}text\n${text}\n${fence}`;
  }

  const questionMarkdown = (ask, heading) => [
    `### ${heading}`,
    '',
    `- Target: \`${ask.target}\`${ask.label ? ` (${ask.label})` : ''}`,
    ...(ask.where ? [`- Where: \`${ask.where}\``] : []),
    ...(ask.head ? [`- Asked at: \`${ask.head.slice(0, 7)}\``] : []),
    '',
    fenced(ask.question),
    '',
  ].join('\n');

  function openAsMarkdown(asks, answers) {
    const open = openQuestions(asks, answers).map(ask => questionMarkdown(ask, ask.id));
    const kept = awaitingFold(asks, answers).map(ask => questionMarkdown(ask, `${ask.id} (kept: fold its answer into the deck)`));
    if (!open.length && !kept.length) return '';
    return ['## Questions for Claude', '', ...open, ...kept].join('\n');
  }

  function refusal(text) {
    const length = String(text || '').length;
    if (!String(text || '').trim()) return 'Write a question first.';
    if (length > QUESTION_LIMIT) return `At most ${QUESTION_LIMIT.toLocaleString('en-GB')} characters; this is ${length.toLocaleString('en-GB')}.`;
    return null;
  }

  const Asking = { QUESTION_LIMIT, newId, threadOf, openQuestions, awaitingFold, isStale, openAsMarkdown, refusal };
  if (typeof module === 'object' && module.exports) module.exports = Asking;
  else root.Asking = Asking;
})(typeof window !== 'undefined' ? window : globalThis);
