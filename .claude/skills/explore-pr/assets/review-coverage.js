(function (root) {
  'use strict';

  const lineKey = (side, line) => `${side}:${line}`;

  function changedLinesOf(fileDiff) {
    const changed = [];
    for (const hunk of (fileDiff && fileDiff.hunks) || []) {
      let old = hunk.o, head = hunk.n;
      for (const row of hunk.l) {
        if (row[0] === '+') changed.push({ side: 'new', line: head++ });
        else if (row[0] === '-') changed.push({ side: 'old', line: old++ });
        else { old++; head++; }
      }
    }
    return changed;
  }

  function passageClaim(passage, by) {
    if (!passage.owns) return { path: passage.file, side: passage.side || 'new', start: passage.start, end: passage.end, by };
    return { path: passage.file, keys: keysOf(passage.owns), by };
  }

  const isBulk = passage => passage.weight === 'bulk';

  function bulkClaims(passage, by) {
    return Object.entries(passage.covers || {}).filter(([, lines]) => lines.length)
      .map(([path, lines]) => ({ path, keys: keysOf(lines), by: { ...by, confirms: true } }));
  }

  const decisionsIn = content => [((content.design || {}).decisions || []), ...(content.chapters || []).map(chapter => chapter.decisions || [])].flat();

  function loggedClaims(content) {
    const plan = (content.decisionLog || {}).plan;
    return plan ? decisionsIn(content).filter(decision => (decision.logLines || []).length).map(decision => ({
      path: plan, keys: keysOf(decision.logLines), by: { target: 'design:' + decision.id, label: 'Decision ' + decision.id, confirms: true },
    })) : [];
  }

  function readingClaimsIn(content) {
    const claims = [];
    (content.chapters || []).forEach((chapter, i) => (chapter.passages || []).forEach((passage, j) => {
      const by = { target: 'passage:' + passage.id, label: `Passage ${passage.number || `${i + 1}.${j + 1}`}` };
      claims.push(...(isBulk(passage) ? bulkClaims(passage, by) : [passageClaim(passage, by)]));
    }));
    claims.push(...loggedClaims(content));
    (content.ledger || []).forEach(row => claims.push({
      path: row.file, side: 'new', start: row.start ?? row.line, end: row.end ?? row.line,
      by: { target: 'ledger:' + row.id, label: row.id },
    }));
    (content.files || []).forEach(file => claims.push({
      path: file.path, whole: true, by: { target: 'file:' + file.path, label: 'All files' },
    }));
    return claims;
  }

  const reads = (claim, side, line) => claim.whole
    || (claim.keys ? claim.keys.has(lineKey(side, line)) : claim.side === side && claim.start <= line && line <= claim.end);
  const readersOf = (claims, side, line) => claims.filter(claim => reads(claim, side, line));
  const labelsOf = claims => [...new Set(claims.map(claim => claim.by.label))];

  function unreadRanges(lines) {
    const ranges = [];
    for (const { side, line } of lines) {
      const last = ranges[ranges.length - 1];
      if (last && last.side === side && last.end === line - 1) last.end = line;
      else ranges.push({ side, start: line, end: line });
    }
    return ranges;
  }

  function fileCoverage(path, fileDiff, claims) {
    const own = claims.filter(claim => claim.path === path);
    const changed = changedLinesOf(fileDiff);
    const readBy = {};
    const unread = [];
    for (const { side, line } of changed) {
      const readers = readersOf(own, side, line);
      if (readers.length) readBy[lineKey(side, line)] = labelsOf(readers);
      else unread.push({ side, line });
    }
    const read = changed.length - unread.length;
    const wholeFileRead = own.some(claim => claim.whole);
    const state = changed.length
      ? (read === changed.length ? 'read' : read ? 'partial' : 'unread')
      : (wholeFileRead ? 'read' : 'unread');
    return { changed: changed.length, read, state, unread: unreadRanges(unread), readBy };
  }

  const lineOfKey = key => { const [side, line] = key.split(':'); return { side, line: Number(line) }; };

  function linesClaimedBy(claim, fileDiff) {
    if (claim.whole) return changedLinesOf(fileDiff);
    if (claim.keys) return [...claim.keys].map(lineOfKey);
    const lines = [];
    for (let line = claim.start; line <= claim.end; line++) lines.push({ side: claim.side, line });
    return lines;
  }

  function coveredElsewhere(claim, claims, fileDiff) {
    const others = claims.filter(other => other.path === claim.path && other.by.target !== claim.by.target);
    const lines = linesClaimedBy(claim, fileDiff);
    if (!lines.length) return [];
    const readers = [];
    for (const { side, line } of lines) {
      const found = readersOf(others, side, line);
      if (!found.length) return [];
      readers.push(...found);
    }
    return labelsOf(readers);
  }

  function rangesOf(numbers) {
    const ranges = [];
    for (const n of [...new Set(numbers)].sort((a, b) => a - b)) {
      const last = ranges[ranges.length - 1];
      if (last && last[1] === n - 1) last[1] = n;
      else ranges.push([n, n]);
    }
    return ranges;
  }

  function numbersOf(lines, side) {
    const numbers = [];
    for (const entry of lines) {
      const [entrySide, span] = entry.split(':');
      if (entrySide !== side) continue;
      const [start, end = start] = span.split('-').map(Number);
      for (let n = start; n <= end; n++) numbers.push(n);
    }
    return numbers;
  }

  const keysOf = lines => new Set(['new', 'old'].flatMap(side => numbersOf(lines, side).map(number => lineKey(side, number))));

  function withLinesMarked(lines, side, numbers, marked) {
    const out = [];
    for (const each of ['new', 'old']) {
      const current = new Set(numbersOf(lines, each));
      if (each === side) numbers.forEach(n => (marked ? current.add(n) : current.delete(n)));
      out.push(...rangesOf([...current]).map(([start, end]) => `${each}:${start}${end !== start ? '-' + end : ''}`));
    }
    return out;
  }

  function lineMarkClaims(path, lines, by) {
    return ['new', 'old'].flatMap(side => rangesOf(numbersOf(lines, side)).map(([start, end]) => ({ path, side, start, end, by })));
  }

  const spanText = (side, start, end) => `${side}:${start}${end !== start ? '-' + end : ''}`;
  const asLines = (side, numbers) => rangesOf(numbers).map(([start, end]) => spanText(side, start, end));

  function claimedLines(claim, fileDiff) {
    if (!claim.whole && !claim.keys) return [spanText(claim.side, claim.start, claim.end)];
    const lines = linesClaimedBy(claim, fileDiff);
    return ['new', 'old'].flatMap(side => asLines(side, lines.filter(each => each.side === side).map(each => each.line)));
  }

  function nowAt(runs, number) {
    for (const [from, to, length] of runs || []) if (from <= number && number < from + length) return to + number - from;
    return null;
  }

  function carriedOver(lines, fileLineage) {
    if (fileLineage === 'same') return lines || [];
    if (!fileLineage) return [];
    return ['new', 'old'].flatMap(side => asLines(side, numbersOf(lines || [], side)
      .map(number => nowAt(fileLineage[side], number)).filter(number => number !== null)));
  }

  const recordedEarlier = (record, head) => !!(record && record.head && head && record.head !== head);
  const lineageOf = (record, lineage, path) => ((lineage || {})[record.head] || {})[path];

  const claimedOn = (record, path) => (readLinesRecorded(record.claimed)
    ? (record.claimed.find(entry => entry.path === path) || {}).lines || []
    : record.claimed);

  function standingClaim(claim, record, head, lineage) {
    if (!recordedEarlier(record, head)) return claim;
    const carried = carriedOver(claimedOn(record, claim.path), lineageOf(record, lineage, claim.path));
    return { path: claim.path, keys: keysOf(carried), by: claim.by };
  }

  function changedSince(claim, record, head, lineage, fileDiff) {
    if (!recordedEarlier(record, head)) return 0;
    const standing = standingClaim(claim, record, head, lineage);
    const changed = new Set(changedLinesOf(fileDiff).map(each => lineKey(each.side, each.line)));
    return linesClaimedBy(claim, fileDiff)
      .filter(each => changed.has(lineKey(each.side, each.line)) && !standing.keys.has(lineKey(each.side, each.line))).length;
  }

  function filesChangedSince(paths, recordHead, head, lineage) {
    if (!recordedEarlier({ head: recordHead }, head)) return [];
    const then = (lineage || {})[recordHead] || {};
    return paths.filter(path => !then[path] || (then[path] !== 'same' && then[path].changed !== false));
  }

  const commitPath = (commit, file) => `commit:${commit.sha}:${file.path}`;
  const inWholeDiff = fate => fate.includes(':');

  const commitLinesMemo = new WeakMap();
  function commitLines(commit) {
    const known = commitLinesMemo.get(commit);
    if (known) return known;
    const rows = [];
    for (const file of commit.files || []) {
      let i = 0;
      for (const hunk of file.hunks || []) {
        let old = hunk.o, head = hunk.n;
        for (const row of hunk.l) {
          if (row[0] === '+' || row[0] === '-') {
            const side = row[0] === '+' ? 'new' : 'old', line = side === 'new' ? head : old, fate = file.fate[i++];
            rows.push(inWholeDiff(fate)
              ? { file, side, line, fate, counted: true, path: file.headPath, key: fate }
              : { file, side, line, fate, counted: false, path: commitPath(commit, file), key: lineKey(side, line) });
          }
          if (row[0] !== '+') old++;
          if (row[0] !== '-') head++;
        }
      }
    }
    commitLinesMemo.set(commit, rows);
    return rows;
  }

  function commitFileClaims(commit, file, by) {
    return [
      { path: file.headPath, keys: new Set(file.fate.filter(inWholeDiff)), by },
      { path: commitPath(commit, file), whole: true, by },
    ];
  }

  function commitClaims(commit, by) {
    return (commit.files || []).flatMap(file => commitFileClaims(commit, file, by));
  }

  function readersAt(claims, path, side, line) {
    return labelsOf(claims.filter(claim => claim.path === path && reads(claim, side, line)));
  }

  function commitCoverage(commit, claims) {
    const rows = commitLines(commit);
    const counted = rows.filter(row => row.counted);
    const byPath = new Map();
    claims.forEach(claim => (byPath.get(claim.path) || byPath.set(claim.path, []).get(claim.path)).push(claim));
    const isRead = row => {
      const [side, line] = row.key.split(':');
      return (byPath.get(row.path) || []).some(claim => reads(claim, side, Number(line)));
    };
    const read = counted.filter(isRead).length;
    const state = counted.length ? (read === counted.length ? 'read' : read ? 'partial' : 'unread') : (rows.length && rows.every(isRead) ? 'read' : 'unread');
    return { changed: counted.length, read, superseded: rows.length - counted.length, state };
  }

  function commitReadLines(commit, file = null) {
    const byPath = new Map();
    for (const row of commitLines(commit)) {
      if (!row.counted || (file && row.file !== file)) continue;
      const [side, line] = row.key.split(':');
      const sides = byPath.get(row.path) || byPath.set(row.path, { new: [], old: [] }).get(row.path);
      sides[side].push(Number(line));
    }
    return [...byPath].map(([path, sides]) => ({ path, lines: ['new', 'old'].flatMap(side => asLines(side, sides[side])) }));
  }

  const readLinesRecorded = claimed => Array.isArray(claimed) && claimed.every(entry => entry && typeof entry === 'object' && entry.path);

  function orphanedCommitClaims(record, head, lineage, by) {
    if (!readLinesRecorded(record.claimed)) return [];
    return record.claimed.map(({ path, lines }) => {
      const standing = recordedEarlier(record, head) ? carriedOver(lines, lineageOf(record, lineage, path)) : lines || [];
      return { path, keys: keysOf(standing), by };
    }).filter(claim => claim.keys.size);
  }

  function familyEchoes(content) {
    const echoes = {};
    (content.chapters || []).forEach(chapter => (chapter.passages || []).forEach(passage => {
      const [first, ...later] = passage.cases || [];
      later.forEach(laterCase => {
        const echoed = echoes[passage.file] || (echoes[passage.file] = new Map());
        for (let line = laterCase.head[0]; line <= laterCase.head[1]; line++) echoed.set(lineKey('new', line), lineKey('new', first.line));
        laterCase.runs.filter(run => run.kind === 'same').forEach(({ lines: [from, to], first: [firstFrom] }) => {
          for (let line = from; line <= to; line++) echoed.set(lineKey('new', line), lineKey('new', firstFrom + line - from));
        });
      });
    }));
    return echoes;
  }

  function withEchoes(claims, echoes) {
    const echoClaims = claims.flatMap(claim => {
      const echoed = echoes[claim.path];
      if (!echoed) return [];
      const keys = new Set([...echoed].filter(([, source]) => {
        const { side, line } = lineOfKey(source);
        return reads(claim, side, line);
      }).map(([key]) => key));
      return keys.size ? [{ path: claim.path, keys, by: { ...claim.by, label: `${claim.by.label}, as in the first case` } }] : [];
    });
    return [...claims, ...echoClaims];
  }

  const NOTHING_TO_REVIEW = 'nothing';
  function commitProgress(commit, claims) {
    if (commit.merge) return { changed: 0, read: 0, superseded: 0, state: NOTHING_TO_REVIEW };
    const coverage = commitCoverage(commit, claims);
    return coverage.changed ? coverage : { ...coverage, state: NOTHING_TO_REVIEW };
  }

  function originsOf(commits) {
    const origins = {};
    for (const commit of commits) {
      for (const row of commitLines(commit).filter(each => each.counted)) {
        (origins[row.path] = origins[row.path] || {})[row.key] = commit.sha;
      }
    }
    return origins;
  }

  function chunksOf(kinds) {
    const chunks = [];
    let open = null;
    kinds.forEach((kind, index) => {
      if (kind === 'changed') {
        if (open) open.last = index;
        else open = { first: index, last: index };
      } else if (kind !== 'annotation' && open) {
        chunks.push(open);
        open = null;
      }
    });
    if (open) chunks.push(open);
    return chunks;
  }

  const chunkInHand = (unreadPerChunk, cursorAt) => (cursorAt >= 0 ? cursorAt : unreadPerChunk.findIndex(unread => unread > 0));

  function percentRead({ changed, read, state }) {
    if (!changed) return state === 'read' || state === NOTHING_TO_REVIEW ? 100 : 0;
    if (read === changed) return 100;
    return read ? Math.min(99, Math.max(1, Math.round(100 * read / changed))) : 0;
  }

  const ReviewCoverage = {
    changedLinesOf, readingClaimsIn, fileCoverage, coveredElsewhere,
    familyEchoes, withEchoes, withLinesMarked, lineMarkClaims, claimedLines, carriedOver, standingClaim, changedSince, filesChangedSince, commitLines, commitFileClaims, commitClaims, commitCoverage, commitProgress, commitReadLines, orphanedCommitClaims, readersAt, originsOf, chunksOf, chunkInHand, percentRead,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReviewCoverage;
  else root.ReviewCoverage = ReviewCoverage;
})(typeof window !== 'undefined' ? window : globalThis);
