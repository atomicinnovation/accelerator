(function (root) {
  'use strict';

  const MOST_DEFINITIONS = 5, MOST_USES = 50;
  const CALLABLE = new Set(['function', 'class', 'test', 'type']);
  const TYPE_LIKE = new Set(['type', 'trait', 'class']);
  const KINDS_A_SHAPE_WANTS = { call: new Set(['function', 'test']), type: TYPE_LIKE, macro: new Set(['macro']) };
  const BINDING_BLOCKS = new Set(['function', 'test']);
  const ENCLOSING_ONLY = new Set(['impl']);
  const IDENTIFIER = /(?<![\w$])[A-Za-z_]\w*/g;
  const NOT_A_BINDING = new Set(['mut', 'ref', 'let', 'const', 'var', 'in', 'of', 'as', 'self', 'this', 'async', 'move', 'await', 'if', 'else', 'true', 'false', 'null', 'None', 'True', 'False', 'box', '_']);
  const ENTITIES = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'", '&#x27;': "'" };
  const HIDDEN_SPAN = /\bhljs-(?:string|comment)\b/;
  const HTML_TOKEN = /<\/span>|<span\b[^>]*>|<[^>]+>|&#?\w+;|[^<&]+|[<&]/g;
  const RAW_STRING = /(?<![\w])b?r(#*)"/y;

  const escapeRegExp = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const suffixOf = file => { const name = file.split('/').pop(); const dot = name.lastIndexOf('.'); return dot > 0 ? name.slice(dot) : ''; };

  function of(raw) {
    const files = (raw && raw.files) || [];
    const definitions = new Map(), byFile = new Map();
    for (const [file, side, line, end, kind, name, qualifier] of (raw && raw.declarations) || []) {
      const definition = { path: files[file], side, line, end, kind, name, qualifier, changed: true };
      if (!ENCLOSING_ONLY.has(kind)) {
        if (!definitions.has(name)) definitions.set(name, []);
        definitions.get(name).push(definition);
      }
      if (!byFile.has(definition.path)) byFile.set(definition.path, { new: [], old: [] });
      byFile.get(definition.path)[side].push(definition);
    }
    for (const { path, line, end, kind, name, qualifier, text } of (raw && raw.outside) || []) {
      if (!definitions.has(name)) definitions.set(name, []);
      definitions.get(name).push({ path, side: 'new', line, end, kind, name, qualifier, changed: false, text });
    }
    return { files, fileNumber: new Map(files.map((file, n) => [file, n])), languages: (raw && raw.languages) || {}, definitions, byFile, code: new Map(), uses: new Map() };
  }

  function languageOf(index, file) {
    const suffix = suffixOf(file);
    const found = Object.entries(index.languages).find(([, language]) => language.suffixes.includes(suffix));
    return found ? { name: found[0], ...found[1] } : null;
  }

  function openersOf(lexicon) {
    const starts = [
      ...lexicon.blockComments.map(([opens]) => opens),
      ...lexicon.lineComments,
      ...lexicon.quotes.map(([opens]) => opens),
      ...(lexicon.charLiterals ? ["'"] : []),
    ].sort((a, b) => b.length - a.length).map(escapeRegExp);
    if (lexicon.rawStrings) starts.unshift(RAW_STRING.source);
    return new RegExp(starts.join('|'), 'g');
  }
  const until = (text, closes, from) => { const found = text.indexOf(closes, from); return found < 0 ? text.length : found + closes.length; };
  function quotedEnd(text, start, [opens, closes, spansLines, escapes]) {
    let at = start + opens.length;
    while (at < text.length) {
      if (escapes && text[at] === '\\') at += 2;
      else if (text.startsWith(closes, at)) return at + closes.length;
      else if (text[at] === '\n' && !spansLines) return at;
      else at += 1;
    }
    return text.length;
  }
  function charLiteralEnd(text, start) {
    if (text[start + 1] === '\\') { const found = text.indexOf("'", start + 3); return found < 0 ? null : found + 1; }
    return text[start + 2] === "'" ? start + 3 : null;
  }
  function maskedEnd(text, start, opener, lexicon) {
    if (lexicon.rawStrings) {
      RAW_STRING.lastIndex = start;
      const raw = RAW_STRING.exec(text);
      if (raw) return until(text, '"' + raw[1], start + raw[0].length);
    }
    const block = lexicon.blockComments.find(([opens]) => opens === opener);
    if (block) return until(text, block[1], start + opener.length);
    if (lexicon.lineComments.includes(opener)) {
      if (lexicon.commentsStartWords && start > 0 && !/[ \t\n]/.test(text[start - 1])) return null;
      const found = text.indexOf('\n', start);
      return found < 0 ? text.length : found;
    }
    if (lexicon.charLiterals && opener === "'") return charLiteralEnd(text, start);
    return quotedEnd(text, start, lexicon.quotes.find(([opens]) => opens === opener));
  }
  function codeOf(lines, lexicon) {
    const text = lines.join('\n'), openers = openersOf(lexicon);
    let code = '', at = 0, found;
    while ((found = (openers.lastIndex = at, openers.exec(text)))) {
      const end = maskedEnd(text, found.index, found[0], lexicon);
      if (end === null) { code += text.slice(at, found.index + 1); at = found.index + 1; continue; }
      code += text.slice(at, found.index) + text.slice(found.index, end).replace(/[^\n]/g, ' ');
      at = end;
    }
    return (code + text.slice(at)).split('\n');
  }

  function sideLines(entry, side) {
    const lines = [], skipped = side === 'new' ? '-' : '+';
    for (const hunk of (entry && entry.hunks) || []) {
      let number = side === 'new' ? hunk.n : hunk.o;
      for (const line of hunk.l) {
        if (line[0] === skipped) continue;
        lines[number - 1] = line.slice(1);
        number += 1;
      }
    }
    return Array.from(lines, line => line || '');
  }
  function codeLines(index, diff, file, side) {
    const key = side + ':' + file;
    if (!index.code.has(key)) {
      const language = languageOf(index, file), entry = diff[file];
      const readable = language && entry && !entry.binary && entry.full !== false;
      index.code.set(key, readable ? codeOf(sideLines(entry, side), language) : []);
    }
    return index.code.get(key);
  }

  const cutAtType = piece => piece.split(/(?<!:):(?!:)|=(?![=>])/)[0];
  function patternNames(text, { lowerOnly = false } = {}) {
    const names = [];
    for (const found of text.matchAll(IDENTIFIER)) {
      const name = found[0], before = text.slice(0, found.index), after = text.slice(found.index + name.length);
      if (NOT_A_BINDING.has(name) || /(?:\.|::)\s*$/.test(before) || /^\s*(?:\(|\{|::|!)/.test(after)) continue;
      if (lowerOnly && /^[A-Z]/.test(name)) continue;
      names.push(name);
    }
    return names;
  }
  function splitTopLevel(text) {
    const pieces = [];
    let depth = 0, current = '';
    for (const char of text) {
      const arrowHead = char === '>' && /[-=]$/.test(current);
      if ('([{<'.includes(char)) depth += 1;
      if (')]}>'.includes(char) && !arrowHead) depth -= 1;
      if (char === ',' && depth === 0) { pieces.push(current); current = ''; } else current += char;
    }
    return [...pieces, current];
  }
  function parametersOf(text, name) {
    const opens = text.indexOf('(', Math.max(0, text.indexOf(name)));
    if (opens < 0) return [];
    let depth = 0, closes = opens;
    for (; closes < text.length; closes++) {
      if (text[closes] === '(') depth += 1;
      if (text[closes] === ')' && --depth === 0) break;
    }
    return splitTopLevel(text.slice(opens + 1, closes)).flatMap(piece => {
      const pattern = cutAtType(piece).trim().replace(/^(?:\.\.\.|\*{1,2}|&\s*(?:mut\s+)?|mut\s+)/, '').trim();
      if (/^[{[(]/.test(pattern)) return patternNames(pattern);
      const first = pattern.match(/^[A-Za-z_]\w*/);
      return first && !NOT_A_BINDING.has(first[0]) ? [first[0]] : [];
    });
  }
  const LET = /\b(?:let|const|var)\s+(?:mut\s+)?([^=;]+?)\s*(?:=(?![=>])|;|\bin\b|\bof\b|$)/g;
  const CLOSURE = /(?:^|[(,=\s])(?:move\s+)?\|([^|]*)\|/g;
  const LOOP = /\bfor\s+\(?\s*([^;=]+?)\s+(?:in|of)\b/g;
  const ALIAS = /\bas\s+([A-Za-z_]\w*)\s*:?\s*$/;
  const ASSIGNED = /^\s*([\w\s,*()[\]]+?)\s*(?::[^=]+)?(?::=|=(?![=>]))/;
  const ARROW_PARAMETERS = /=\s*(?:async\s+)?(\([^()]*\)|[A-Za-z_]\w*)\s*$/;
  const CLOSURE_VALUE = /^\s*(?:move\s+)?\|/;
  function namesBoundIn(code, definition) {
    const block = code.slice(definition.line - 1, definition.end);
    const callables = new Set(parametersOf(block.join('\n'), definition.name)), values = new Set();
    const add = (names, into) => names.forEach(name => into.add(name));
    for (const line of block) {
      for (const found of line.matchAll(LET)) {
        const initialiser = line.slice(found.index + found[0].length);
        add(patternNames(cutAtType(found[1])), CLOSURE_VALUE.test(initialiser) ? callables : values);
      }
      for (const found of line.matchAll(CLOSURE)) splitTopLevel(found[1]).forEach(piece => add(patternNames(cutAtType(piece)), callables));
      for (const found of line.matchAll(LOOP)) add(patternNames(found[1]), values);
      const alias = line.match(ALIAS);
      if (alias) values.add(alias[1]);
      const assigned = line.match(ASSIGNED);
      if (assigned) add(patternNames(assigned[1]), values);
      const arrow = line.indexOf('=>');
      if (arrow < 0) continue;
      const before = line.slice(0, arrow), parameters = before.match(ARROW_PARAMETERS);
      if (parameters) add(patternNames(parameters[1]), callables);
      else add(patternNames(before.split(/\sif\s/)[0], { lowerOnly: true }), values);
    }
    return { callables, values };
  }
  function bindingsOf(index, file, side, code) {
    const declared = (index.byFile.get(file) || {})[side] || [];
    return declared.filter(d => BINDING_BLOCKS.has(d.kind)).map(d => ({ line: d.line, end: d.end, ...namesBoundIn(code, d) }));
  }
  function boundAt(bindings, number) {
    const bound = { callables: new Set(), values: new Set() };
    for (const binding of bindings) {
      if (binding.line > number || number > binding.end) continue;
      binding.callables.forEach(name => bound.callables.add(name));
      binding.values.forEach(name => bound.values.add(name));
    }
    return bound;
  }

  function shapeOf(name, before, after) {
    const pathed = /::\s*$/.test(before) || /^\s*::/.test(after);
    const qualifier = (before.match(/\b(\w+)\s*::\s*$/) || before.match(/\b([A-Z]\w*)\s*\.\s*$/) || [])[1] || '';
    return {
      macro: /^!\s*[([{]/.test(after),
      called: /^\s*(?:::\s*<[^()]*>\s*)?\(/.test(after),
      typed: /^[A-Z]/.test(name),
      pathed,
      qualifier,
    };
  }
  const useShapeOf = shape => (shape.macro ? 'macro' : shape.typed ? 'type' : shape.called ? 'call' : '');
  function accepts(shape, kind) {
    return (shape.macro && kind === 'macro')
      || (shape.called && CALLABLE.has(kind))
      || (shape.typed && TYPE_LIKE.has(kind))
      || shape.pathed;
  }
  function namesDeclaredOn(index, file, side, number) {
    const declared = (index.byFile.get(file) || {})[side] || [];
    return declared.filter(d => d.line === number && !ENCLOSING_ONLY.has(d.kind)).map(d => d.name);
  }
  function linkableIn(index, code, bound, declaredHere) {
    const spans = [], unnamedDeclarations = [...declaredHere];
    for (const found of code.matchAll(IDENTIFIER)) {
      const name = found[0], definitions = index.definitions.get(name);
      const declaration = unnamedDeclarations.indexOf(name);
      if (declaration >= 0) { unnamedDeclarations.splice(declaration, 1); continue; }
      if (!definitions) continue;
      const start = found.index, end = start + name.length;
      const shape = shapeOf(name, code.slice(Math.max(0, start - 80), start), code.slice(end, end + 80));
      if (!definitions.some(definition => accepts(shape, definition.kind))) continue;
      if (bound.callables.has(name) || (bound.values.has(name) && !shape.called && !shape.macro)) continue;
      spans.push({ start, end, name, qualifier: shape.qualifier, shape: useShapeOf(shape) });
    }
    return spans;
  }

  function readHtml(html) {
    let plain = '';
    const starts = [], ends = [], hidden = [];
    for (const found of html.matchAll(HTML_TOKEN)) {
      const token = found[0], at = found.index;
      if (token === '</span>') { hidden.pop(); continue; }
      if (token.startsWith('<span')) { hidden.push(HIDDEN_SPAN.test(token)); continue; }
      if (token.length > 1 && token[0] === '<') continue;
      const masked = hidden.includes(true);
      if (token.length > 1 && token[0] === '&') {
        plain += masked ? ' ' : ENTITIES[token] || '?';
        starts.push(at); ends.push(at + token.length);
        continue;
      }
      for (let k = 0; k < token.length; k++) { plain += masked ? ' ' : token[k]; starts.push(at + k); ends.push(at + k + 1); }
    }
    return { plain, starts, ends };
  }

  function linkIdentifiers(index, lines, file, side) {
    if (!index || !index.fileNumber.has(file)) return lines;
    const read = lines.map(readHtml);
    const bindings = bindingsOf(index, file, side, read.map(line => line.plain));
    const number = index.fileNumber.get(file);
    return lines.map((html, i) => {
      let out = html;
      for (const span of linkableIn(index, read[i].plain, boundAt(bindings, i + 1), namesDeclaredOn(index, file, side, i + 1)).reverse()) {
        const start = read[i].starts[span.start], end = read[i].ends[span.end - 1];
        if (out.slice(start, end).includes('<')) continue;
        out = `${out.slice(0, start)}<a class="sym" data-peek="symbol:${span.name}" data-from="${number}:${side}:${span.qualifier}:${span.shape}" tabindex="-1">${out.slice(start, end)}</a>${out.slice(end)}`;
      }
      return out;
    });
  }

  function useSite(index, from) {
    const [file, side, qualifier, shape] = String(from || '').split(':');
    return { path: index.files[Number(file)] || '', side: side || 'new', qualifier: qualifier || '', shape: shape || '' };
  }

  function sharedDirectories(one, other) {
    const a = one.split('/').slice(0, -1), b = other.split('/').slice(0, -1);
    let shared = 0;
    while (shared < a.length && a[shared] === b[shared]) shared += 1;
    return shared;
  }
  function definitionsOf(index, name, from = {}) {
    const side = from.side || 'new';
    const all = index.definitions.get(name) || [];
    const twinKey = d => [d.path, d.kind, d.qualifier].join('\0');
    const onTheUseSide = new Set(all.filter(d => d.side === side).map(twinKey));
    const shown = all.filter(d => d.side === side || !onTheUseSide.has(twinKey(d)));
    const wanted = KINDS_A_SHAPE_WANTS[from.shape];
    const rank = d => [
      wanted && !wanted.has(d.kind) ? 1 : 0,
      from.qualifier && d.qualifier === from.qualifier ? 0 : 1,
      d.side === side ? 0 : 1,
      d.path === from.path ? 0 : 1,
      -sharedDirectories(d.path, from.path || ''),
      d.changed ? 0 : 1,
    ];
    const compare = (a, b) => {
      const ra = rank(a), rb = rank(b);
      for (let k = 0; k < ra.length; k++) if (ra[k] !== rb[k]) return ra[k] - rb[k];
      return a.path.localeCompare(b.path) || a.line - b.line;
    };
    return [...shown].sort(compare).slice(0, MOST_DEFINITIONS);
  }

  const THROUGH = /(?:([A-Za-z_]\w*)\s*)?(::|\.)\s*$/;
  const CALLED = /^\s*(?:::\s*<[^()]*>\s*)?!?\s*\(/;
  const PATH_ROOTS = new Set(['', 'crate', 'super', 'self']);
  const moduleNames = file => new Set(file.split('/').map((part, k, parts) => (k === parts.length - 1 ? part.replace(/\.[^.]*$/, '') : part).replace(/-/g, '_')));

  function enclosingQualifier(index, file, number) {
    const around = ((index.byFile.get(file) || {}).new || []).filter(d => d.qualifier && d.line <= number && number <= d.end);
    return around.length ? around.reduce((inner, d) => (d.line >= inner.line ? d : inner)).qualifier : '';
  }
  function occurrenceAt(index, file, number, code, start, name) {
    const through = code.slice(Math.max(0, start - 80), start).match(THROUGH);
    if (!through) return { path: file, through: 'bare' };
    const named = through[1] || '';
    if (named === 'Self') return { path: file, through: 'type', qualifier: enclosingQualifier(index, file, number) };
    if (/^[A-Z]/.test(named)) return { path: file, through: 'type', qualifier: named };
    if (through[2] === '.') return { path: file, through: 'method', called: CALLED.test(code.slice(start + name.length)) };
    return PATH_ROOTS.has(named) ? { path: file, through: 'bare' } : { path: file, through: 'module', module: named };
  }
  function canBe(definition, occurrence, others) {
    const nearerIn = file => definition.path !== file && others.some(other => other.path === file && (definition.qualifier || !other.qualifier));
    if (occurrence.through === 'type') return !!definition.qualifier && occurrence.qualifier === definition.qualifier;
    if (occurrence.through === 'module') return !definition.qualifier && moduleNames(definition.path).has(occurrence.module);
    if (occurrence.through === 'method') return definition.qualifier ? occurrence.called && !nearerIn(occurrence.path) : !others.some(other => other.qualifier);
    return !definition.qualifier && !nearerIn(occurrence.path);
  }

  function usesOf(index, diff, definition) {
    const key = [definition.path, definition.side, definition.line, definition.name].join(':');
    if (index.uses.has(key)) return index.uses.get(key);
    const live = (index.definitions.get(definition.name) || []).filter(d => d.side === 'new');
    const others = live.filter(d => d !== definition);
    const language = (languageOf(index, definition.path) || {}).name;
    const declaredAt = new Set(live.map(d => d.path + ':' + d.line));
    const word = new RegExp(`(?<![\\w$])${escapeRegExp(definition.name)}(?![\\w$])`, 'g');
    const uses = [];
    let total = 0;
    for (const file of Object.keys(diff || {})) {
      if (!language || (languageOf(index, file) || {}).name !== language) continue;
      codeLines(index, diff, file, 'new').forEach((line, i) => {
        if (declaredAt.has(file + ':' + (i + 1))) return;
        const occurrences = [...line.matchAll(word)].map(found => occurrenceAt(index, file, i + 1, line, found.index, definition.name));
        if (!occurrences.some(occurrence => canBe(definition, occurrence, others))) return;
        total += 1;
        if (uses.length < MOST_USES) uses.push({ path: file, line: i + 1 });
      });
    }
    const found = { total, uses, sharedBy: live.length };
    index.uses.set(key, found);
    return found;
  }

  function enclosing(index, file, side, start, end) {
    const around = ((index.byFile.get(file) || {})[side] || []).filter(block => block.line <= start && block.end >= end);
    return around.reduce((smallest, block) => (!smallest || block.end - block.line < smallest.end - smallest.line ? block : smallest), null);
  }

  function occurrencesIn(index, diff, file, keys) {
    if (!index.fileNumber.has(file)) return [];
    const found = [], bindings = {};
    for (const key of keys) {
      const [side, line] = key.split(':'), number = Number(line);
      const code = codeLines(index, diff, file, side), text = code[number - 1] || '';
      bindings[side] = bindings[side] || bindingsOf(index, file, side, code);
      for (const span of linkableIn(index, text, boundAt(bindings[side], number), namesDeclaredOn(index, file, side, number))) {
        found.push({ ...span, line: number, reached: occurrenceAt(index, file, number, text, span.start, span.name) });
      }
    }
    return found;
  }

  function usedIn(index, diff, file, keys) {
    return [...new Set(occurrencesIn(index, diff, file, keys).map(occurrence => occurrence.name))];
  }

  function callsAsItself(index, definition, occurrence) {
    const { reached } = occurrence;
    if (definition.qualifier) {
      const others = (index.definitions.get(definition.name) || []).filter(d => d.side === 'new' && d !== definition);
      return canBe(definition, reached, others);
    }
    if (reached.through === 'module') return moduleNames(definition.path).has(reached.module);
    return reached.through === 'bare' && occurrence.shape !== '';
  }

  const SymbolIndex = { of, definitionsOf, usesOf, enclosing, linkIdentifiers, usedIn, occurrencesIn, callsAsItself, useSite };
  if (typeof module === 'object' && module.exports) module.exports = SymbolIndex;
  else root.SymbolIndex = SymbolIndex;
})(typeof window !== 'undefined' ? window : globalThis);
