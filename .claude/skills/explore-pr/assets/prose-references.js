(function (root) {
  'use strict';

  const SHIELDS = new Set(['a', 'pre']);
  const INTRODUCES_CHAPTERS = /\bchapters?[\s:]*$/i;
  const NAMES_A_CHAPTER = /^\s+chapters?\b/i;
  const JOINS_CHAPTERS = /^\s*(,|,?\s*(and|or|to|through)|&amp;|–)?\s*$/i;
  const TOKEN = /<[^>]*>|[^<]+/g;
  const TOKEN_CHARACTER = '[A-Za-z0-9_-]';
  const AWAITED_PASSAGE_NUMBER = /-[psb]\d+$/;

  const escapeHtml = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const escapeRegExp = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const tagName = token => (token.match(/^<\/?\s*([A-Za-z0-9]+)/) || [])[1]?.toLowerCase();
  const isClosing = token => token.startsWith('</');
  const ENTRIES = { decision: ['decisions', 'dec-'], abstraction: ['abstractions', 'abs-'], invariant: ['invariants', 'inv-'] };

  const ItemAddresses = root.ItemAddresses || require('./item-addresses.js');
  const VerdictMarks = root.VerdictMarks || require('./verdict-marks.js');

  const hrefTo = (view, item) => escapeHtml('#' + ItemAddresses.to(view, item));
  function markSlot(kind, id) {
    const target = VerdictMarks.targetOf(kind, id);
    return target ? `<span class="verdict-mark" data-mark-of="${escapeHtml(target)}"></span>` : '';
  }

  function entryLinks(declared, except) {
    const links = new Map();
    (declared || []).filter(item => ENTRIES[item.kind] && item.id !== except).forEach(item => {
      const [view, prefix] = ENTRIES[item.kind];
      const label = escapeHtml(String(item.label || item.id).replace(/`/g, ''));
      const peek = escapeHtml(`${item.kind}:${item.id}`);
      links.set(item.id, `<a class="ref" href="${hrefTo(view, prefix + item.id)}" data-peek="${peek}">${markSlot(item.kind, item.id)}${label}</a>`);
    });
    return links;
  }

  function targets(chapters) {
    const chapterLinks = new Map(), passageLinks = new Map();
    chapters.forEach((chapter, i) => {
      const view = `tour-${chapter.id}`;
      chapterLinks.set(chapter.id, `<a class="ref" href="${hrefTo(view)}">${markSlot('chapter', chapter.id)}${escapeHtml(chapter.title || chapter.id)}</a>`);
      (chapter.passages || []).forEach((passage, j) => {
        const label = escapeHtml([`${i + 1}.${j + 1}`, passage.title || passage.note].filter(Boolean).join(' '));
        passageLinks.set(passage.id, `<a class="ref" href="${hrefTo(view, 'passage-' + passage.id)}">${markSlot('passage', passage.id)}${label}</a>`);
      });
    });
    return { chapterLinks, passageLinks };
  }

  function awaitedTargets(pending) {
    const chapterLinks = new Map(), passageLinks = new Map();
    (pending || []).forEach(chapter => {
      const title = escapeHtml(chapter.title || chapter.id), href = hrefTo(`tour-${chapter.id}`);
      chapterLinks.set(chapter.id, `<span class="ref-awaited" aria-busy="true"><span class="skeleton skeleton-mark" aria-hidden="true"></span><a class="ref" href="${href}" data-being-written>${title}</a><span class="visually-hidden"> (being written)</span></span>`);
      passageLinks.set(chapter.id, `<span class="ref-awaited" aria-busy="true"><a class="ref" href="${href}" data-being-written><span class="skeleton skeleton-word" aria-hidden="true"></span><span class="visually-hidden">a passage of ${title}, being written</span></a></span>`);
    });
    const passageOf = id => {
      const at = id.search(AWAITED_PASSAGE_NUMBER);
      return at > 0 ? passageLinks.get(id.slice(0, at)) || null : null;
    };
    const patterns = [...passageLinks.keys()].map(id => `${escapeRegExp(id)}-[psb]\\d+`);
    return { chapterLinks, passageOf, patterns };
  }

  function bareLinker(links, awaited) {
    const ids = [...links.keys()].filter(id => id.includes('-')).sort((a, b) => b.length - a.length);
    const alternatives = [...ids.map(escapeRegExp), ...awaited.patterns];
    if (!alternatives.length) return text => text;
    const bare = new RegExp(`(^|[^${TOKEN_CHARACTER.slice(1)})(${alternatives.join('|')})(?!${TOKEN_CHARACTER})`, 'g');
    return text => text.replace(bare, (_, before, id) => before + (links.get(id) || awaited.passageOf(id)));
  }

  function link(html, chapters, declared, except, pending) {
    if (!html || !((chapters || []).length || (declared || []).length || (pending || []).length)) return html;
    const { chapterLinks, passageLinks } = targets(chapters || []);
    const awaited = awaitedTargets(pending);
    awaited.chapterLinks.forEach((awaitedLink, id) => chapterLinks.set(id, awaitedLink));
    const itemLinks = entryLinks(declared, except);
    const linkBare = bareLinker(new Map([...passageLinks, ...itemLinks]), awaited);
    const tokens = String(html).match(TOKEN) || [];
    const out = [];
    let shielded = 0, inCode = 0, inChapterRun = false;
    for (let i = 0; i < tokens.length; i++) {
      const token = tokens[i];
      if (!token.startsWith('<')) {
        if (shielded || inCode) { out.push(token); continue; }
        out.push(linkBare(token));
        inChapterRun = (inChapterRun && JOINS_CHAPTERS.test(token)) || INTRODUCES_CHAPTERS.test(token);
        continue;
      }
      const name = tagName(token);
      if (SHIELDS.has(name)) { shielded += isClosing(token) ? -1 : 1; inChapterRun = false; out.push(token); continue; }
      if (name !== 'code') { out.push(token); continue; }
      const id = tokens[i + 1];
      const wholeCode = token === '<code>' && tokens[i + 2] === '</code>';
      if (shielded || !wholeCode) { inCode += isClosing(token) ? -1 : 1; out.push(token); continue; }
      const namesChapter = chapterLinks.has(id) && (inChapterRun || NAMES_A_CHAPTER.test(tokens[i + 3] || ''));
      if (passageLinks.has(id)) out.push(passageLinks.get(id));
      else if (awaited.passageOf(id)) out.push(awaited.passageOf(id));
      else if (itemLinks.has(id)) out.push(itemLinks.get(id));
      else if (namesChapter) out.push(chapterLinks.get(id));
      else out.push(token, id, tokens[i + 2]);
      inChapterRun = namesChapter;
      i += 2;
    }
    return out.join('');
  }

  const ProseReferences = { link };
  if (typeof module === 'object' && module.exports) module.exports = ProseReferences;
  else root.ProseReferences = ProseReferences;
})(typeof window !== 'undefined' ? window : globalThis);
