// Usage: node smoke.js PAGE.html [--hosted DIR] [--shots DIR]
// Set CHROME to choose the browser.
//
// Opens a built explore-pr page from file:// in headless Chrome, visits every
// route the page registers and every chapter, and fails on any uncaught error,
// unresolved code slice, heading with nothing under it, or sideways scroll at
// phone width. It then reads a passage and checks
// that All files counts and marks its lines as read and the rest as unread, and
// marks that passage's file reviewed and checks it shows as already read.
// With commits, it marks a line in By commit and finds it read in All files,
// gives a file a verdict and finds its lines read in By commit, and marks one
// line at a time in All files, checking a mark link sits above each run of
// unread lines (in a file with three changed lines in a row; with none, that
// check is skipped) and that the n key jumps to the next unread line. Needs Node
// 22+ (global WebSocket). It unfolds a run of unchanged lines in a file
// opened by link and in one picked from the file list. In All files it checks
// the navigator draws every file in a directory tree, that collapsing a folder
// hides its files and opening one reveals it, that a Role facet narrows the
// tree to that role and counts what it shows without moving the controls or
// the tree, that opening a facet moves no other facet, that grouping by None
// lists every file flat and sorted across them all, that the search and
// facets stay in place while the list scrolls, that choosing a file
// keeps the list's scroll and brings the file just below the top bar, that a
// folder's checkbox selects its files for one bulk verdict that leaves a file
// with an Issue alone and that Undo reverses, that the shortcuts move between
// files and chunks, mark a chunk and undo it, raise an issue noting the chunk,
// open and close their list, move on after a verdict and step between
// commits, that By commit opens only the selected commit, that j crosses
// into the next commit, that a commit's chevron opens it without selecting it,
// that a verdict on a file in a commit reads only that
// file's lines, that the pane shows one file or the whole commit, that a line
// too long to read is cut short, that the file list widens and resets, that
// risk edges show only when asked for, that on a touch screen every
// selection checkbox shows without a hover, that a
// !term search excludes
// paths, and that a verdict updates a folder's totals in place. Last, it renders prose
// naming a passage and its chapter, and checks both become links and that the
// passage's link opens its chapter at that passage. It checks that a passage
// names everything it carries, that each name opens what it names, and that
// every line a passage says to focus on is marked in its code. A passage's
// notes share one panel style, and its terms wrap side by side. Its strip names
// everything it shows, domain terms its text uses included unless an
// abstraction there already names them, badging what the
// tour shows there first, and the passage holds no cards or controls but its own;
// each chapter names what it introduces, its terms included, in one strip, and
// lists its invariants, risks, findings and tests one line each, each opening
// in place. It also records a file verdict,
// pretends it was given at an earlier head, and checks that rewritten lines are
// unread again and announced, that untouched ones stay read, and that only a
// new verdict, not a note, moves the record to this head. A verdict recorded
// under a `stop:` target is on its passage after a reload, its head and
// claimed lines kept and counted once in the banner, and a `stop-` address
// lands on its passage. Every line a passage owns is drawn in its code
// in the tour, and a passage that owns only removed lines takes a verdict
// there, records the lines it owns, and reads its removed rows in All files.
// Each chapter reads as frames of whole files: every changed row of a frame's
// file is drawn once in a passage's segment beside its margin note, or folded,
// and a fold of lines read elsewhere names the passage that owns them.
// Unfolding changed lines in the tour, or the whole file, draws no "Mark N
// lines below read" link there; All files keeps it. j and k
// step between passages, bringing each below the top bar; r reads one and
// moves on, and All files shows its lines read; R reads a run of routine
// passages, drawn as one block with one "Read all", in one gesture; unfolding
// above a frame's first passage shows the file's opening lines; and at phone
// width every note sits above its code with nothing scrolling sideways.
// Every diagram the
// kit drew is put through the kit's own checks: text inside its box, no box
// across another or across an arrow, tracing, and a linked box opening its link.
// A decision named in the design opens in a popover without leaving the page,
// a verdict given there marks every link to it, and Esc or a click elsewhere
// closes it. Following a link from part-way down a view and going Back returns
// the view to where it was scrolled, while a new view opens at its top. Every
// link to an item that takes a verdict carries a painted mark as tall as its
// text, centred on its capital letters whether open or filled, as is every
// "new here" badge, the readiness
// gates link each outstanding item, and the rail marks each chapter. At phone
// width the top bar keeps to one line, a catalogue's filters fold and stick
// below it, an item opened by its address lands below both, and a peek unfolds
// below its paragraph with no card inside it drawing an edge of its own. In
// every kind of peek, and in the invariants catalogue, an item's text keeps
// most of the width, with its review control flowed beneath it, and a comma in
// a list of tests stays on the line of the test before it.
// An identifier in a tour code row peeks to its definition without moving the
// page, lists where the PR uses it, a use opens the file at that line, Esc
// returns focus to it, and at phone width the card opens in a row of its own
// with the code inside it drawn as code; a line number still marks its line
// and selecting text opens nothing. Opening a definition from its peek, or
// one in an unchanged stretch of a changed file, centres its line in All
// files, lit until the next click or key; a definition the PR leaves alone
// links to its lines on GitHub; and no popover the screen holds scrolls.
// A chapter's tests part opens with a pin map listing what the chapter
// declares or its tests pin, each with its mark, and flags what nothing pins;
// each run of test passages sharing a first pin is headed by that item; a
// verdict given from the map shows in Invariants; and Tests, filtered to the
// unpinned, lists what nothing pins.
// The first test passage in reading order that uses a helper or names a
// fixture carries a "First used here" strip, and no later passage does: a
// helper peeks to its definition beside the note of the passage that owns
// it, or its declaration and doc comment when that passage is routine; a
// fixture links to its passage.
// A family of near-identical tests tables its cases in its margin note; in
// every case after the first the tokens that differ are marked and the rest
// dimmed, every row still drawn, and in All files one read of the passage
// reads every case. A ✓ value is a toggle: chosen, it lights its tokens in
// the code without moving the page, one value at a time, until chosen again.
// Each catalogue in Reference draws one card per item, and a verdict given to a
// decision there marks it at the passage that first carries it. The design reads as
// its article: every section drawn, every excerpt's code resolved, the sign-off
// at the end and no catalogue of cards. Findings lists every observation, its
// source filter narrows the list, and a chapter's finding opens in Findings.
// Readiness draws the gates its model works out, turns the design gate when a
// decision is disagreed with, its high-risk gate opens All files on exactly
// the high-risk files still to read, and its verdict control drives the top bar. Your
// notes saves what is typed in its freeform box and in a card's note, puts the
// freeform notes first in the export, and keeps the focus while it saves.
// Given a short review of three passages and two files confirmed together,
// Where you are shows a pace for the passages' layer and names the lines
// confirmed in bulk, the time left agrees with the attention map and the Files
// meter, and Your notes copies the records as JSON. A verdict given while the
// Overview is shown recounts Where you are and the chapter's sign-off. What is
// opened, a file, a peek, a passage held in view or a question composer, is
// recorded, kept in local storage when the page is opened as a file and
// written to the store's activity collection only for its owner, and a
// refused activity write stops recording without touching the banner or
// review saving.
// In All files a moved block's unchanged rows are drawn as moved, its first
// row links to where it came from, and the rows it left read as moved away.
// On a partial deck the rail and the tour list each pending chapter as being
// written, its address opens its placeholder, the Overview names it, and a
// decision awaiting it says so on its card. Each of those, the Overview's
// chapter table and the Chapters gate draw it as a grey skeleton, hidden from
// screen readers, in a busy region that still says what is being written; the
// skeleton pulses slowly, and holds still when motion is reduced. Code that
// arrives late stands in as a skeleton that says it is loading, gone once the
// code is drawn, and a deck with nothing pending draws no skeleton at all.
// Reloading returns to the view and scroll left, the last view when the
// address is lost, and the item an address names. A chapter's tour reopened
// by its host at a new version, its address kept but not its history, comes
// back to the scroll left, as a reload does when the code arrives late; with
// tab storage refused it opens on the address without an error; an item
// addressed as the page unloads is landed on. A chapter
// missing from what the last visit saw is announced once, with the Overview
// still counting what was given before the reload, and a decision revised
// since its verdict says so until the verdict is given again. A change a
// stalled store never took is sent once, after a reload, to a store that
// accepts it.
// Served beside a host page that swaps versions as claude.ai does, booting
// the new version in a second frame held hidden (by visibility, display or
// size), revealing it, then hiding and removing the old one, with one shared
// owner store that answers the new frame before or after the old one's
// teardown: the old frame writes no place it could not see, and the new one
// lands on the kept passage, even past a stored place nobody could have seen.
// A hand-drawn figure scaled to its panel keeps its strokes at the width they
// were drawn, so a small drawing is not blown up into heavy lines.
// Following a passage's link to a line and going back marks the passage once,
// with no edge drawn beside its notes' own, until the reader next clicks.
// A question asked under a passage shows there at once and is written to the
// owner's asks collection, never to reviews, or kept in local storage and
// listed in Your notes and in its records copy; markup in it shows as text.
// Keep in the deck marks a seeded answer's question kept, and every decision
// and finding card offers Ask.
// Given the hosted layout's folder, it serves that on 127.0.0.1 and visits every
// route at 1280 and 390 pixels, failing when an element with the `hidden`
// attribute is displayed, or the page has a gap round it, is in quirks mode, is
// not read as UTF-8 or is laid out wider than the screen.
// A view with figures is captured at full height, in tiles 5,000 px tall when it
// is taller (`design-1.png`, `design-2.png`, …). A DevTools call that gets no
// reply within two minutes fails the check instead of hanging it.

const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { shotPath } = require('../../diagram-kit/lib/browser.js');
const { DRAWING_CHECKS, SELF_DRAWN_CHECKS, TRACING_CHECK } = require('../../diagram-kit/lib/page-checks.js');
const { CALL_DEADLINE_MS, tilesOf, withinDeadline } = require('./capture.js');

const CHROME_CANDIDATES = [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  'google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser',
];
const sleep = ms => new Promise(r => setTimeout(r, ms));

const USAGE = 'usage: node smoke.js PAGE.html [--hosted DIR] [--shots DIR]';

function args(argv) {
  const out = { page: null, hosted: null, shots: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--shots') out.shots = argv[++i];
    else if (argv[i] === '--hosted') {
      out.hosted = argv[++i];
      if (!out.hosted) throw new Error(`--hosted needs the folder build.py wrote\n${USAGE}`);
    }
    else if (argv[i].startsWith('--')) throw new Error(`unknown option ${argv[i]}\n${USAGE}`);
    else out.page = argv[i];
  }
  if (!out.page) throw new Error(USAGE);
  return out;
}

function findChrome(preferred) {
  for (const candidate of [preferred, ...CHROME_CANDIDATES].filter(Boolean)) {
    if (candidate.includes('/')) { if (fs.existsSync(candidate)) return candidate; continue; }
    try { return execFileSync('which', [candidate], { encoding: 'utf8' }).trim(); } catch { /* not on PATH */ }
  }
  return null;
}

async function devtools(chrome) {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-smoke-'));
  const proc = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 80 && !fs.existsSync(portFile); i++) await sleep(100);
  const port = fs.readFileSync(portFile, 'utf8').split('\n')[0];
  let targets = [];
  for (let i = 0; i < 40 && !targets.some(t => t.type === 'page'); i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch { await sleep(100); }
  }
  const ws = new WebSocket(targets.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const pending = new Map();
  const errors = [];
  ws.onmessage = message => {
    const data = JSON.parse(message.data);
    if (data.id && pending.has(data.id)) { pending.get(data.id)(data); pending.delete(data.id); }
    if (data.method === 'Runtime.exceptionThrown') errors.push(data.params.exceptionDetails.exception?.description || data.params.exceptionDetails.text);
    if (data.method === 'Runtime.consoleAPICalled' && data.params.type === 'error') errors.push(data.params.args.map(a => a.value ?? a.description).join(' '));
  };
  const send = (method, params = {}) => {
    const n = ++id;
    const reply = new Promise(resolve => { pending.set(n, resolve); ws.send(JSON.stringify({ id: n, method, params })); });
    return withinDeadline(reply, CALL_DEADLINE_MS, method).finally(() => pending.delete(n));
  };
  const evaluate = async expression => {
    const { result } = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    return result.exceptionDetails ? { thrown: result.exceptionDetails.exception?.description || result.exceptionDetails.text } : result.result.value;
  };
  const close = async () => {
    ws.close();
    const exited = new Promise(resolve => proc.once('exit', resolve));
    proc.kill();
    await exited;
    try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* a leftover temp profile is harmless */ }
  };
  return { send, evaluate, errors, close };
}

const COVERAGE_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = () => new Promise(r => setTimeout(r, 500));
  const changed = (file, passage) => (api.diff[file]?.hunks || []).some(h => {
    let o = h.o, n = h.n;
    return h.l.some(l => { const hit = l[0] === '+' ? passage.side !== 'old' && n >= passage.start && n <= passage.end : l[0] === '-' ? passage.side === 'old' && o >= passage.start && o <= passage.end : false; if (l[0] !== '+') o++; if (l[0] !== '-') n++; return hit; });
  });
  const chapter = api.content.chapters.find(c => (c.passages || []).some(p => changed(p.file, p)));
  if (!chapter) return { skipped: 'no passage spans a changed line' };
  const passage = chapter.passages.find(p => changed(p.file, p));
  const forget = target => api.store.put(target, target.split(':')[0], { status: '' }, {});
  api.store.put('passage:' + passage.id, 'passage', { status: 'ok' }, {});
  api.openFile(passage.file, passage.start, passage.side || 'new');
  await settle();
  const bar = document.querySelector('[data-coverage-of="' + CSS.escape(passage.file) + '"]');
  const passageReachesFiles = !!bar && +bar.dataset.read > 0;
  const changedRows = document.querySelectorAll('#file-code tr.add, #file-code tr.del').length;
  const readRows = document.querySelectorAll('#file-code tr.add.read, #file-code tr.del.read').length;
  const unreadRows = document.querySelectorAll('#file-code tr.add.unread, #file-code tr.del.unread').length;
  const linesMarked = readRows > 0 && readRows + unreadRows === changedRows;
  forget('passage:' + passage.id);
  api.store.put('file:' + passage.file, 'file', { status: 'ok' }, {});
  location.hash = 'tour-' + chapter.id;
  await settle();
  const control = document.querySelector('.ctl[data-ctl="' + CSS.escape('passage:' + passage.id) + '"]');
  const fileReachesPassages = !!control && control.classList.contains('via');
  forget('file:' + passage.file);
  return { passage: passage.id, passageReachesFiles, linesMarked, fileReachesPassages };
})()`;

const PLACEMENT_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = () => new Promise(r => setTimeout(r, 500));
  const ownsRemovalsAlone = p => Array.isArray(p.owns) && p.owns.length && p.owns.every(span => span.startsWith('old:'));
  const keysOf = spans => (spans || []).flatMap(span => {
    const [side, range] = span.split(':'), [first, last = first] = range.split('-').map(Number);
    return Array.from({ length: last - first + 1 }, (_, k) => side + ':' + (first + k));
  });
  const rowOf = key => { const [side, number] = key.split(':'); return side === 'old' ? 'tr.del[data-o="' + number + '"]' : 'tr.add[data-n="' + number + '"]'; };
  const ownedRowsUnshown = [];
  for (const each of api.content.chapters) {
    location.hash = 'tour-' + each.id;
    await settle();
    for (const p of each.passages || []) {
      for (const leg of window.ReadingFrames.legsOf(p)) {
        const frame = document.querySelector('#main .frame[data-frame-file="' + CSS.escape(leg.file) + '"] .segment[data-passage="' + CSS.escape(p.id) + '"]');
        const element = p.weight === 'bulk' ? frame : document.getElementById('passage-' + p.id);
        const toRead = new Set(keysOf(leg.toRead));
        keysOf(leg.owns).forEach(key => {
          const shown = element && (element.querySelector(rowOf(key)) || (!toRead.has(key) && element.querySelector('tr.gap.covered')));
          if (!shown) ownedRowsUnshown.push(p.id + ' ' + leg.file + ' ' + key);
        });
      }
    }
  }
  const chapter = api.content.chapters.find(c => (c.passages || []).some(ownsRemovalsAlone));
  if (!chapter) return { ownedRowsUnshown };
  const passage = chapter.passages.find(ownsRemovalsAlone), target = 'passage:' + passage.id;
  location.hash = 'tour-' + chapter.id;
  await settle();
  const button = document.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]');
  if (!button) return { passage: passage.id, ownedRowsUnshown, verdictGiven: false };
  button.click();
  await settle();
  const record = api.store.get(target);
  const verdictGiven = record.status === 'ok';
  const claimsWhatItOwns = JSON.stringify(record.claimed) === JSON.stringify(passage.owns);
  api.openFile(passage.file, null, 'new');
  await settle();
  const rows = keysOf(passage.owns).map(key => document.querySelector('#file-code tr[data-lk="' + key + '"]'));
  const removedRowsRead = rows.every(row => row && row.classList.contains('read'));
  api.store.put(target, 'passage', { status: '' }, {});
  return { passage: passage.id, ownedRowsUnshown, verdictGiven, claimsWhatItOwns, removedRowsRead };
})()`;

const HEADINGS_OVER_NOTHING = `headingsOverNothing: [...document.querySelectorAll('main .stack > .eyebrow')].filter(heading => {
  const under = [];
  for (let next = heading.nextElementSibling; next; next = next.nextElementSibling) under.push(next);
  return !under.some(element => element.textContent.trim() || element.querySelector('button, input, textarea, svg, img'));
}).map(heading => heading.textContent)`;

const REGIONS_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 500) => new Promise(resolve => setTimeout(resolve, ms));
  const chapters = api.content.chapters.filter(c => (c.passages || []).some(p => p.weight === 'bulk'));
  if (!chapters.length) return { skipped: 'no bulk passage' };
  const keysOf = spans => (spans || []).flatMap(span => {
    const [side, range] = span.split(':'), [first, last = first] = range.split('-').map(Number);
    return Array.from({ length: last - first + 1 }, (_, k) => side + ':' + (first + k));
  });
  const EVIDENCED = ['reviewed-record', 'moved', 'fixture'];
  const cardless = [], evidenceless = [];
  for (const chapter of chapters) {
    location.hash = 'tour-' + chapter.id; await settle();
    chapter.passages.filter(p => p.weight === 'bulk').forEach(p => {
      const card = document.querySelector('#passage-' + CSS.escape(p.id) + ' .margin-note');
      if (!card || !card.querySelector('.claim-said') || !card.querySelector('.ctl[data-kind="bulk"]')) cardless.push(p.id);
      if (card && EVIDENCED.includes(p.claim.kind) && !card.querySelector('.claim-evidence .loc, .claim-evidence a, .claim-evidence button')) evidenceless.push(p.id);
    });
  }
  const passage = chapters.flatMap(c => c.passages).find(p => p.weight === 'bulk' && Object.values(p.toRead).some(s => s.length) && Object.values(p.covers).some(s => s.length));
  if (!passage) return { cardless, evidenceless, skipped: 'no bulk passage both covers and leaves lines to read' };
  const [path] = Object.keys(passage.toRead).filter(file => passage.toRead[file].length);
  const target = 'passage:' + passage.id;
  location.hash = 'tour-' + passage.chapter; await settle();
  const button = document.querySelector('#passage-' + CSS.escape(passage.id) + ' .ctl button[data-v="ok"]');
  if (button) { button.click(); await settle(); }
  const record = api.store.get(target);
  const paths = Object.keys(passage.covers).filter(file => passage.covers[file].length);
  const claimed = paths.length === 1 ? passage.covers[paths[0]] : paths.map(file => ({ path: file, lines: passage.covers[file] }));
  const recordedAsBulk = record.status === 'ok' && record.kind === 'bulk';
  const claimsWhatItCovers = JSON.stringify(record.claimed) === JSON.stringify(claimed);
  const said = (document.querySelector('#passage-' + CSS.escape(passage.id) + ' .ctl button[aria-pressed="true"]') || {}).textContent;
  api.openFile(path, null, 'new'); await settle();
  const row = key => document.querySelector('#file-code tr[data-lk="' + key + '"]');
  const coveredFolded = !!document.querySelector('#file-code tr.gap.covered');
  document.querySelectorAll('#file-code tr.gap.covered button[data-unfold]').forEach(unfold => unfold.click());
  await settle();
  const coveredRead = keysOf(passage.covers[path]).every(key => row(key) && row(key).classList.contains('read'));
  const toReadUnread = keysOf(passage.toRead[path]).every(key => row(key) && row(key).classList.contains('unread'));
  const first = keysOf(passage.toRead[path])[0];
  const number = row(first) && row(first).querySelector('td.ln');
  if (number) { number.click(); await settle(); }
  const markReads = !!row(first) && row(first).classList.contains('read');
  api.store.put('lines:' + path, 'lines', { status: '', lines: [] }, {});
  api.store.put(target, 'bulk', { status: '' }, {});
  return { passage: passage.id, cardless, evidenceless, recordedAsBulk, said, claimsWhatItCovers, coveredFolded, coveredRead, toReadUnread, markReads };
})()`;

const COMMITS_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = () => new Promise(r => setTimeout(r, 600));
  if (!(api.content.commits || []).length) return { skipped: 'no commits' };
  for (let i = 0; i < 30 && !Object.keys(api.commits || {}).length; i++) await settle();
  const commits = Object.values(window.ExplorePR.api.commits);
  const counted = commits.flatMap(c => window.ReviewCoverage.commitLines(c).filter(r => r.counted && api.diff[r.path]).map(r => ({ ...r, sha: c.sha })));
  const holdsARunOfThree = path => window.ReviewCoverage.changedLinesOf(api.diff[path]).some((l, i, all) => i >= 2 && [1, 2].every(back => all[i - back].side === l.side && all[i - back].line === l.line - back));
  const runnable = counted.find(r => holdsARunOfThree(r.path));
  const row = runnable || counted[0];
  if (!row) return { skipped: 'no commit line in the whole diff' };
  const sel = (lp, lk) => 'tr[data-lp="' + CSS.escape(lp) + '"][data-lk="' + lk + '"]';
  const forget = target => api.store.put(target, target.split(':')[0], { status: '', lines: [] }, {});
  location.hash = 'commits'; await settle();
  api.openCommit(row.sha, row.file.headPath || row.file.path); await settle();
  document.querySelector('#commit-code ' + sel(row.path, row.key) + ' td.ln').click(); await settle();
  api.openFile(row.path, +row.key.split(':')[1], row.key.startsWith('old') ? 'old' : 'new'); await settle();
  const commitReachesFiles = !!document.querySelector('#file-code ' + sel(row.path, row.key) + '.read');
  forget('lines:' + row.path);
  api.store.put('file:' + row.path, 'file', { status: 'ok' }, {});
  location.hash = 'commits'; await settle();
  api.openCommit(row.sha, row.file.headPath || row.file.path); await settle();
  const filesReachCommits = !!document.querySelector('#commit-code ' + sel(row.path, row.key) + '.read');
  forget('file:' + row.path);
  api.openFile(row.path, null, 'new'); await settle();
  const before = document.querySelectorAll('#file-code tr.read').length;
  const unread = document.querySelector('#file-code tr.unread[data-lk] td.ln');
  if (unread) unread.click();
  await settle();
  const linesMarkOneByOne = document.querySelectorAll('#file-code tr.read').length === before + 1;
  const marked = [...document.querySelectorAll('#file-code tr[data-lk]')];
  const middle = marked.find((tr, i) => tr.classList.contains('unread') && marked[i - 1]?.classList.contains('unread') && marked[i + 1]?.classList.contains('unread') && tr.previousElementSibling === marked[i - 1] && tr.nextElementSibling === marked[i + 1]);
  if (middle) { middle.querySelector('td.ln').click(); await settle(); }
  const runStartsIn = table => {
    const rows = [...table.rows], unreadRun = i => rows[i].matches('tr.unread[data-lk]');
    return rows.map((_, i) => i).filter(i => unreadRun(i) && !(i > 0 && (unreadRun(i - 1) || rows[i - 1].matches('tr.anno') && i > 1 && unreadRun(i - 2)))).map(i => rows[i - 1]);
  };
  const above = [...document.querySelectorAll('#file-code table')].flatMap(runStartsIn);
  const linkAboveEachUnreadRun = !runnable ? null : !!middle && above.every(row => row && row.matches('tr.blk'))
    && document.querySelectorAll('#file-code tr.blk').length === above.length;
  document.querySelectorAll('tr.flash').forEach(tr => tr.classList.remove('flash'));
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'n', bubbles: true }));
  await new Promise(r => setTimeout(r, 50));
  const nextUnreadKey = !!document.querySelector('#file-code tr.unread.flash');
  forget('lines:' + row.path);
  return { sha: row.sha, line: row.path + ' ' + row.key, commitReachesFiles, filesReachCommits, linesMarkOneByOne, linkAboveEachUnreadRun, nextUnreadKey };
})()`;

const REFERENCES_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const api = window.ExplorePR.api;
  const chapters = api.content.chapters || [];
  const last = [...chapters].reverse().find(chapter => (chapter.passages || []).length);
  if (!last) return { skipped: 'no chapter with a passage' };
  const passage = last.passages[last.passages.length - 1];
  location.hash = 'overview'; await settle();
  const holder = document.createElement('p');
  holder.innerHTML = api.md('See \`' + passage.id + '\` in chapter \`' + last.id + '\`.', true);
  document.querySelector('#main .view').prepend(holder);
  const [toPassage, toChapter] = holder.querySelectorAll('a.ref');
  const named = !!toPassage && !!toChapter && !holder.querySelector('code') && toPassage.textContent.includes(passage.title || passage.number || passage.id) && toChapter.textContent === (last.title || last.id);
  if (!named) return { named, html: holder.innerHTML };
  toPassage.click(); await settle();
  const target = document.getElementById('passage-' + passage.id);
  const top = target ? target.getBoundingClientRect().top : null;
  return { named, opensChapter: location.hash === '#tour-' + last.id + '/passage-' + encodeURIComponent(passage.id), reachesPassage: top !== null && top >= -2 && top < innerHeight };
})()`;

const EVIDENCE_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const api = window.ExplorePR.api;
  const chapters = api.content.chapters || [];
  const evidence = window.PassageEvidence.index(api.content);
  const termsInText = window.PassageTerms.index(api.content, () => '');
  const chapter = chapters.find(each => (each.passages || []).some(passage => evidence.carriedBy(passage).length));
  if (!chapter) return { skipped: 'no passage carries anything the page declares' };
  const passage = chapter.passages.find(each => evidence.carriedBy(each).length);
  location.hash = 'tour-' + chapter.id; await settle();
  const shown = document.getElementById('passage-' + passage.id);
  const links = shown ? [...shown.querySelectorAll('.carries a.carried:not(.k-term)')] : [];
  const named = links.length === evidence.carriedBy(passage).length;
  const pointed = chapters.flatMap(each => each.passages || []).filter(each => (each.focus || []).some(focus => focus.why));
  const focusMarked = pointed.every(each => {
    const there = document.getElementById('passage-' + each.id);
    return !there || !there.querySelector('.code table') || !!there.querySelector('tr.focus + tr.point');
  });
  const LISTED = ['Invariants', 'Risks', 'Findings here', 'Tests named here'];
  const NOTES = ['.fit', '.why', '.stop-risk', '.check'];
  const panelOf = note => { const style = getComputedStyle(note); return [style.backgroundColor, style.borderLeftWidth, style.paddingLeft, style.borderTopRightRadius].join(' '); };
  const notesUnpanelled = [], termsFullWidth = [];
  const stripMissing = [], gridKept = [], passagesHoldCards = [], badgesWrong = [], termsMissing = [], sectionsNotListed = [], glossaryKept = [], termsNotInStrip = [], twinTerms = [];
  const definedTerms = new Map(window.PassageTerms.defined(api.content).map(term => [term.term.toLowerCase(), term]));
  for (const each of chapters) {
    location.hash = 'tour-' + each.id; await settle();
    const introduces = (each.passages || []).some(one => evidence.introducedAt(one).length) || (each.decisions || []).length || (each.abstractions || []).length || (each.domain || []).length;
    if (introduces && !document.querySelector('#main .design-strip')) stripMissing.push(each.id);
    if (document.querySelector('#main .abs-grid')) gridKept.push(each.id);
    document.querySelectorAll('#main [data-passage] .ctl:not([data-ctl^="passage:"]), #main [data-passage] .introduced').forEach(held => passagesHoldCards.push((held.closest('[data-passage]') || {}).id));
    (each.passages || []).forEach(one => {
      const there = document.getElementById('passage-' + one.id);
      if (!there) return;
      there.querySelectorAll('.carries a.carried:not(.k-term)').forEach(link => {
        const id = link.dataset.peek.slice(link.dataset.peek.indexOf(':') + 1);
        const firstShownHere = evidence.shownAt(id)[0] === one.id;
        if (firstShownHere !== !!link.querySelector('.new-here')) badgesWrong.push(one.id + ' ' + id);
      });
      const notes = NOTES.map(selector => there.querySelector('.margin-note ' + selector)).filter(Boolean);
      const panels = new Set(notes.map(panelOf));
      if (panels.size > 1 || notes.some(note => getComputedStyle(note).backgroundColor === 'rgba(0, 0, 0, 0)')) notesUnpanelled.push(one.id + ' ' + [...panels].join(' | '));
      const strip = there.querySelector('.carries');
      const termLinks = [...there.querySelectorAll('.carries a.k-term')];
      if (strip && termLinks.length > 1 && termLinks.every(link => link.getBoundingClientRect().width > strip.clientWidth * 0.9)) termsFullWidth.push(one.id);
      const shownAbstractions = [...there.querySelectorAll('.carries a.k-abstraction')].map(link => link.title);
      window.PassageTerms.withoutNamed(termsInText.at(one), shownAbstractions).forEach(term => {
        if (!there.querySelector('.carries a.carried.k-term[data-peek="' + CSS.escape('term:' + term.term) + '"]')) termsMissing.push(one.id + ' ' + term.term);
      });
    });
    [...document.querySelectorAll('#main .section')].forEach(section => {
      const heading = (section.querySelector('h2') || {}).textContent;
      if (!LISTED.includes(heading)) return;
      const items = [...section.querySelectorAll('ul.item-list > li')];
      if (section.querySelector('table, .inv, .ctl') || !items.length || items.some(item => !item.querySelector('a[data-peek]'))) sectionsNotListed.push(each.id + ' ' + heading);
    });
    if (document.querySelector('#main .glossary')) glossaryKept.push(each.id);
    document.querySelectorAll('#main .carries, #main .design-strip').forEach(strip => {
      const abstractions = [...strip.querySelectorAll('a.k-abstraction')].map(link => link.title);
      strip.querySelectorAll('a.k-term').forEach(link => {
        const term = definedTerms.get(link.dataset.peek.slice('term:'.length).toLowerCase());
        if (term && !window.PassageTerms.withoutNamed([term], abstractions).length) twinTerms.push(each.id + ' ' + term.term);
      });
    });
    const definedHere = [...new Map((each.domain || []).map(term => [term.term.toLowerCase(), term])).values()];
    const stripped = document.querySelectorAll('#main .design-strip a.carried.k-term').length;
    const twinned = window.PassageTerms.withoutNamed(definedHere, [...document.querySelectorAll('#main .design-strip a.k-abstraction')].map(link => link.title));
    if (stripped !== twinned.length) termsNotInStrip.push(each.id + ' ' + stripped + '/' + twinned.length);
  }
  location.hash = 'tour-' + chapter.id; await settle();
  const again = [...document.getElementById('passage-' + passage.id).querySelectorAll('.carries a.carried')];
  if (!named) return { named, focusMarked, notesUnpanelled, termsFullWidth, passagesHoldCards, badgesWrong, termsMissing, sectionsNotListed, glossaryKept, termsNotInStrip, twinTerms, stripMissing, gridKept };
  again[0].click(); await settle();
  const peek = document.querySelector('.peek:not([hidden])[data-peek-of="' + CSS.escape(again[0].dataset.peek) + '"]');
  const reachesWhatItCarries = !!peek && !!peek.querySelector('article, .inv') && location.hash === '#tour-' + chapter.id;
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  return { passage: passage.id, named, focusMarked, reachesWhatItCarries, notesUnpanelled, termsFullWidth, passagesHoldCards, badgesWrong, termsMissing, sectionsNotListed, glossaryKept, termsNotInStrip, twinTerms, stripMissing, gridKept };
})()`;

const FRAMES_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  const press = key => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  const forget = id => api.store.put('passage:' + id, 'passage', { status: '' }, {});
  const keysOfRows = file => {
    const keys = [];
    (api.diff[file]?.hunks || []).forEach((hunk, at) => {
      let o = hunk.o, n = hunk.n;
      if (at > 0) keys.push(null);
      hunk.l.forEach(line => {
        if (line[0] === '+') keys.push('new:' + n++);
        else if (line[0] === '-') keys.push('old:' + o++);
        else { keys.push(null); o++; n++; }
      });
    });
    return keys;
  };
  const rangeOf = button => button.dataset.unfold.split('-').map(Number);
  const unplaced = [], drawnTwice = [], elsewhereWrong = [], noteless = [], frameless = [];
  for (const chapter of api.content.chapters) {
    location.hash = 'tour-' + chapter.id; await settle();
    if ((chapter.passages || []).length && !document.querySelector('#main .frame')) frameless.push(chapter.id);
    for (const frame of document.querySelectorAll('#main .frame')) {
      const file = frame.dataset.frameFile, keys = keysOfRows(file), drawn = new Map();
      frame.querySelectorAll('.segment[data-passage] tr[data-lk]').forEach(row => drawn.set(row.dataset.lk, (drawn.get(row.dataset.lk) || 0) + 1));
      const folded = new Set();
      frame.querySelectorAll('tr.gap button[data-unfold]').forEach(button => {
        const [first, last] = rangeOf(button), named = button.closest('tr').dataset.elsewhere;
        keys.slice(first, last).filter(Boolean).forEach(key => {
          folded.add(key);
          if (named && api.passageAt(file, ...key.split(':')) !== null && api.passageAt(file, ...key.split(':')).id !== named) elsewhereWrong.push(file + ' ' + key);
        });
      });
      keys.filter(Boolean).forEach(key => {
        if ((drawn.get(key) || 0) > 1) drawnTwice.push(file + ' ' + key);
        if (!drawn.get(key) && !folded.has(key)) unplaced.push(file + ' ' + key);
      });
      frame.querySelectorAll('.segment[data-passage]').forEach(segment => { if (!segment.querySelector(':scope > .margin-note')) noteless.push(segment.dataset.passage); });
    }
  }
  const result = { unplaced, drawnTwice, elsewhereWrong, noteless, frameless };
  const chapter = api.content.chapters.find(each => (each.passages || []).length > 1);
  if (!chapter) return result;
  location.hash = 'tour-' + chapter.id; await settle();
  window.scrollTo(0, 0); await settle();
  const topBar = () => document.querySelector('.topbar').getBoundingClientRect().bottom;
  const segments = () => [...document.querySelectorAll('#main .segment[data-passage]')];
  press('j'); await settle();
  press('j'); await settle();
  const second = segments()[1];
  const top = second.getBoundingClientRect().top;
  result.jMoves = top > topBar() && top < topBar() + 40 && second.classList.contains('current');
  press('k'); await settle();
  result.kReturns = segments()[0].classList.contains('current');
  const read = chapter.passages[0];
  press('r'); await settle();
  result.rReads = api.store.get('passage:' + read.id).status === 'ok' && segments()[1].classList.contains('current');
  api.openFile(read.file, read.start, read.side || 'new'); await settle();
  const ownedRows = (read.owns || []).flatMap(span => {
    const [side, range] = span.split(':'), [first, last = first] = range.split('-').map(Number);
    return Array.from({ length: last - first + 1 }, (_, k) => document.querySelector('#file-code tr[data-lk="' + side + ':' + (first + k) + '"]'));
  });
  result.readInFiles = ownedRows.length > 0 && ownedRows.every(row => row && row.classList.contains('read'));
  forget(read.id);
  const startsARun = (p, i, all) => p.weight === 'routine' && (all[i + 1] || {}).weight === 'routine' && api.frameOf(p.id).passages.includes(all[i + 1].id);
  const runChapter = api.content.chapters.find(each => (each.passages || []).some(startsARun));
  if (runChapter) {
    const first = runChapter.passages.find(startsARun);
    location.hash = 'tour-' + runChapter.id + '/passage-' + first.id; await settle(700);
    const block = document.getElementById('passage-' + first.id).closest('.routine-run');
    const run = block ? [...block.querySelectorAll('.segment[data-passage]')].map(segment => segment.dataset.passage) : [];
    result.runIsOneBlock = run.length > 1 && block.querySelectorAll('[data-read-run]').length === 1;
    press('R'); await settle();
    const records = run.map(id => api.store.get('passage:' + id));
    result.runReadInOneGesture = run.length > 1 && records.every(record => record.status === 'ok') && new Set(records.map(record => record.updatedAt)).size === 1;
    run.forEach(forget);
  }
  for (const each of api.content.chapters) {
    location.hash = 'tour-' + each.id; await settle();
    const opening = [...document.querySelectorAll('#main .frame > .interlude:nth-child(2) tr.gap:first-child button[data-unfold^="0-"]')][0];
    if (!opening) continue;
    const frame = opening.closest('.frame');
    opening.click(); await settle();
    result.unfoldsOpening = !!frame.querySelector('tr[data-n="1"]');
    break;
  }
  return result;
})()`;

const FILES_PLAN_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  const passages = api.passages();
  if (!passages.some(p => p.owns)) return { skipped: 'no passage owns its lines' };
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  const chapterOf = id => api.content.chapters.find(c => (c.passages || []).some(p => p.id === id));
  const misdrawn = [], misnumbered = [], mislinked = [], drawnTwice = [];
  location.hash = 'files'; await settle();
  for (const file of api.content.files) {
    const expected = passages.filter(p => window.ReadingFrames.legOn(p, file.path)).map(p => p.id).sort();
    api.openFile(file.path, null, 'new'); await settle();
    const segments = [...document.querySelectorAll('#file-code .segment[data-passage]')];
    const drawn = segments.map(segment => segment.dataset.passage).sort();
    if (JSON.stringify(drawn) !== JSON.stringify(expected)) misdrawn.push(file.path + ': ' + drawn.join(' ') + ' for ' + expected.join(' '));
    segments.forEach(segment => {
      const p = passages.find(each => each.id === segment.dataset.passage), number = segment.querySelector('.margin-note .stop-num');
      if (!number || number.textContent.trim() !== String(p.number)) misnumbered.push(p.id);
      const tour = '#tour-' + chapterOf(p.id).id + '/passage-' + p.id;
      if (!number || number.getAttribute('href') !== tour) mislinked.push(p.id + ' ' + (number && number.getAttribute('href')));
    });
    const keys = [...document.querySelectorAll('#file-code tr[data-lk]')].map(row => row.dataset.lk);
    keys.filter((key, i) => keys.indexOf(key) !== i).forEach(key => drawnTwice.push(file.path + ' ' + key));
  }
  const result = { misdrawn, misnumbered, mislinked, drawnTwice };
  const read = passages.find(p => p.owns && p.owns.length);
  const target = 'passage:' + read.id;
  api.openFile(read.file, null, 'new'); await settle();
  const button = document.querySelector('#file-code .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]');
  if (button) { button.click(); await settle(); }
  location.hash = 'tour-' + chapterOf(read.id).id; await settle();
  const inTour = document.querySelector('#main .segment[data-passage="' + CSS.escape(read.id) + '"] .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]');
  result.readShowsInTour = !!button && api.store.get(target).status === 'ok' && !!inTour && inTour.getAttribute('aria-pressed') === 'true';
  api.store.put(target, 'passage', { status: '' }, {});
  location.hash = 'files'; await settle();
  choose('groupBy', 'none'); choose('sortBy', 'reading'); await settle();
  const firstShown = document.querySelector('#nav-tree .nav-file');
  result.readingOrderFirst = !!firstShown && firstShown.dataset.file === passages[0].file;
  const weight = passages.find(p => p.weight === 'routine') ? 'routine' : passages[0].weight || 'essential';
  const facet = document.querySelector('#nav-facets [data-facet="weight"]');
  const box = facet && facet.querySelector('[data-facet-value="' + weight + '"]');
  if (box) { box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); await settle(); }
  const holding = new Set(passages.filter(p => (p.weight || 'essential') === weight).flatMap(p => window.ReadingFrames.legsOf(p).map(leg => leg.file)));
  const shown = [...document.querySelectorAll('#nav-tree .nav-file')].map(row => row.dataset.file);
  result.weightNarrows = !!box && shown.length === holding.size && shown.every(path => holding.has(path));
  document.querySelector('[data-clear-facets]').click();
  choose('groupBy', 'tree'); choose('sortBy', 'path'); await settle();
  return result;
})()`;

const PHONE_FRAMES_PROBE = `(async () => {
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  const notesBelowCode = [], sideways = [];
  for (const chapter of window.ExplorePR.api.content.chapters) {
    location.hash = 'tour-' + chapter.id; await settle();
    if (document.documentElement.scrollWidth > innerWidth) sideways.push(chapter.id);
    document.querySelectorAll('#main .segment[data-passage]').forEach(segment => {
      const note = segment.querySelector(':scope > .margin-note'), code = segment.querySelector(':scope > .code');
      if (note && code && note.getBoundingClientRect().bottom > code.getBoundingClientRect().top + 1) notesBelowCode.push(segment.dataset.passage);
    });
  }
  return { notesBelowCode, sideways };
})()`;

const PEEK_PROBE = `(async () => {
  const settle = (ms = 300) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api;
  if (!window.ExplorePR.routes().includes('design')) return { skipped: 'no design view' };
  location.hash = 'overview'; await settle();
  location.hash = 'design'; await settle();
  const link = document.querySelector('#main a[data-peek^="decision:"]');
  if (!link) return { skipped: 'no decision linked from the design' };
  const target = 'design:' + link.dataset.peek.slice('decision:'.length);
  const kept = api.store.get(target).status || '';
  link.scrollIntoView({ block: 'center' }); await settle();
  link.click(); await settle();
  const pop = document.querySelector('.peek.peek-pop:not([hidden])');
  const opensInPlace = location.hash === '#design' && !!pop && !!pop.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"]');
  if (!opensInPlace) return { opensInPlace };
  const box = pop.getBoundingClientRect();
  const popoverInView = box.top >= 0 && box.bottom <= innerHeight + 1 && box.left >= 0 && box.right <= innerWidth + 1;
  pop.querySelector('button[data-v="question"]').click(); await settle();
  const marks = [...document.querySelectorAll('.verdict-mark[data-mark-of="' + CSS.escape(target) + '"]')];
  const markFollows = marks.length > 1 && marks.every(mark => mark.dataset.tone === 'warn');
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  const escapeCloses = !document.querySelector('.peek.peek-pop:not([hidden])');
  link.click(); await settle();
  document.querySelector('#main h1').click(); await settle();
  const outsideCloses = !document.querySelector('.peek.peek-pop:not([hidden])');
  api.store.put(target, 'design', { status: kept }, {}); await settle();
  return { opensInPlace, popoverInView, markFollows, escapeCloses, outsideCloses };
})()`;

const STOP_RECORD_SEED = `(() => {
  const api = window.ExplorePR.api, store = api.store;
  const chapter = (api.content.chapters || []).find(each => (each.passages || []).length);
  if (!chapter) return { skipped: 'no chapter with a passage' };
  const passage = chapter.passages[chapter.passages.length - 1];
  const seeded = { target: 'stop:' + passage.id, kind: 'stop', status: 'question', note: 'Smoke: kept since it was a stop', head: 'e'.repeat(40), claimed: ['new:' + passage.start], updatedAt: new Date().toISOString() };
  const kept = Object.fromEntries(store.docs);
  delete kept['passage:' + passage.id];
  const earlierVerdicts = Object.values(kept).filter(record => record.status && record.head && record.head !== api.content.pr.head).length + 1;
  localStorage.setItem(store.key, JSON.stringify({ ...kept, [seeded.target]: seeded }));
  location.hash = 'tour-' + chapter.id + '/stop-' + encodeURIComponent(passage.id);
  return { chapter: chapter.id, passage: passage.id, seeded, earlierVerdicts };
})()`;

const passagesProbe = seed => `(async () => {
  const settle = ms => new Promise(resolve => setTimeout(resolve, ms));
  await settle(1000);
  const seed = ${JSON.stringify(seed)}, store = window.ExplorePR.api.store;
  const copied = store.get('passage:' + seed.passage);
  const verdictCarried = copied.kind === 'passage' && copied.status === seed.seeded.status && copied.note === seed.seeded.note
    && copied.head === seed.seeded.head && JSON.stringify(copied.claimed) === JSON.stringify(seed.seeded.claimed);
  const landing = document.getElementById('passage-' + seed.passage);
  const top = landing ? landing.getBoundingClientRect().top : null;
  const belowTheBars = landing ? parseFloat(getComputedStyle(landing).scrollMarginTop) : 0;
  const atTheBottom = scrollY >= document.documentElement.scrollHeight - innerHeight - 1;
  const landsOnPassage = top !== null && (Math.abs(top - belowTheBars) <= 2 || (atTheBottom && top > belowTheBars && top < innerHeight));
  const announced = (document.querySelector('#store-banner').textContent.match(/(\\d+) verdicts? (?:was|were) recorded/) || [])[1];
  const bannerCountsOnce = window.ExplorePR.api.content.pr.head ? Number(announced) === seed.earlierVerdicts : null;
  ['stop:', 'passage:'].forEach(prefix => store.docs.delete(prefix + seed.passage));
  localStorage.setItem(store.key, JSON.stringify(Object.fromEntries(store.docs)));
  return { passage: seed.passage, verdictCarried, landsOnPassage, bannerCountsOnce, announced };
})()`;

const MOVES_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = () => new Promise(resolve => setTimeout(resolve, 600));
  const moved = Object.entries(api.diff || {}).find(([, file]) => (file.moves || []).length);
  if (!moved) return { skipped: 'no file has moves' };
  const [destination, file] = moved, move = file.moves[0];
  api.openFile(destination, move.start, 'new'); await settle();
  const inMove = tr => +tr.dataset.n >= move.start && +tr.dataset.n <= move.end;
  const movedRows = [...document.querySelectorAll('#file-code tr.add.moved')].filter(inMove);
  const unchangedLines = move.runs.reduce((sum, [, , length]) => sum + length, 0);
  const link = movedRows[0] && movedRows[0].querySelector('[data-open]');
  const linksToSource = !!link && link.dataset.open === move.from.path && +link.dataset.line === move.from.start && link.dataset.side === 'old';
  if (link) { link.click(); await settle(); }
  const pane = document.getElementById('file-code');
  const opensSource = !!pane && pane.dataset.path === move.from.path;
  const movedAway = document.querySelectorAll('#file-code tr.del.moved-away').length;
  return { destination, from: move.from.path, unchangedLines, movedRows: movedRows.length, everyUnchangedLineMoved: movedRows.length === unchangedLines, linksToSource, opensSource, sourceMovedAway: movedAway > 0 };
})()`;

const MERGED_FINDINGS_SEED = `(() => {
  const api = window.ExplorePR.api, store = api.store;
  const leader = (api.content.findings || []).find(finding => (finding.duplicates || []).length);
  if (!leader) return { skipped: 'no finding with duplicates' };
  const member = leader.duplicates[0];
  const recorded = (id, status, updatedAt) => ({ target: 'finding:' + id, kind: 'finding', status, note: '', label: id, head: api.content.pr.head, updatedAt });
  const seeded = [recorded(leader.id, 'fix-now', '2026-01-01T10:00:00Z'), recorded(member.id, 'reject', '2026-01-01T09:00:00Z')];
  const kept = Object.fromEntries(store.docs);
  localStorage.setItem(store.key, JSON.stringify({ ...kept, ...Object.fromEntries(seeded.map(record => [record.target, record])) }));
  location.hash = 'findings';
  return { leader: leader.id, members: leader.duplicates.map(duplicate => duplicate.id), member: member.id, kept };
})()`;

const mergedFindingsProbe = seed => `(async () => {
  const settle = ms => new Promise(resolve => setTimeout(resolve, ms));
  await settle(1000);
  const seed = ${JSON.stringify(seed)}, store = window.ExplorePR.api.store;
  location.hash = 'overview'; await settle(300);
  location.hash = 'findings'; await settle(500);
  const card = document.getElementById('f-' + seed.leader);
  const namesEachMember = !!card && seed.members.every(id => card.querySelector('[data-also-raised-as="' + CSS.escape(id) + '"]'));
  const noCardForAMember = seed.members.every(id => !document.getElementById('f-' + id));
  const disagreement = card && card.querySelector('[data-merged-verdict="' + CSS.escape(seed.member) + '"]');
  const showsDisagreement = !!disagreement && /Reject/.test(disagreement.textContent);
  location.hash = 'notes'; await settle(500);
  const listedInNotes = document.getElementById('notes-md').value.includes(seed.member + ' (merged into ' + seed.leader + ')');
  localStorage.setItem(store.key, JSON.stringify(seed.kept));
  [seed.leader, seed.member].map(id => 'finding:' + id).forEach(target => { if (seed.kept[target]) store.docs.set(target, seed.kept[target]); else store.docs.delete(target); });
  return { leader: seed.leader, namesEachMember, noCardForAMember, showsDisagreement, listedInNotes };
})()`;

const LAYOUT_PROBE = `(async () => {
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  location.hash = 'overview'; await settle();
  const pageScrollbarShown = innerWidth - document.documentElement.clientWidth > 0;
  const crampedCode = [], overgrownCode = [];
  for (const chapter of window.ExplorePR.api.content.chapters || []) {
    location.hash = 'tour-' + chapter.id; await settle(700);
    for (const segment of document.querySelectorAll('.segment[data-passage]')) {
      const note = segment.querySelector(':scope > .margin-note'), code = segment.querySelector(':scope > .code');
      if (!note || !code) continue;
      const room = Math.max(note.getBoundingClientRect().height, code.scrollHeight + code.offsetHeight - code.clientHeight);
      if (code.scrollHeight > code.clientHeight + 1) crampedCode.push(segment.id);
      if (code.getBoundingClientRect().height > room + 2) overgrownCode.push(segment.id);
    }
  }
  const needlessScrolls = [], symbolPeeks = [];
  const views = ['design', ...(window.ExplorePR.api.content.chapters || []).map(chapter => 'tour-' + chapter.id)];
  const peekScrollsNeedlessly = async (link, label) => {
    link.scrollIntoView({ block: 'center' }); await settle(150);
    link.click(); await settle();
    const card = document.querySelector('.peek.peek-pop');
    if (!card) return null;
    const limit = parseFloat(getComputedStyle(card).maxHeight);
    const heldTo = card.style.maxHeight;
    card.style.maxHeight = 'none';
    const whole = card.getBoundingClientRect().height;
    card.style.maxHeight = heldTo;
    const screenRoom = innerHeight - document.querySelector('.topbar').getBoundingClientRect().bottom - 24;
    const lines = card.querySelectorAll('.code tr').length;
    if (whole <= screenRoom && (whole > limit || card.scrollHeight > card.clientHeight + 1)) needlessScrolls.push(label + ' ' + whole + ' in ' + limit);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle(150);
    return lines;
  };
  for (const kind of ['decision', 'invariant', 'risk', 'finding']) {
    let link = null;
    for (const view of views) {
      location.hash = view; await settle(500);
      link = document.querySelector('#main a[data-peek^="' + kind + ':"]');
      if (link) break;
    }
    if (link) await peekScrollsNeedlessly(link, kind);
  }
  for (const view of views.slice(1)) {
    location.hash = view; await settle(500);
    const names = new Set();
    const links = [...document.querySelectorAll('#main .segment .code td.src a.sym')].filter(link => !names.has(link.dataset.peek) && names.add(link.dataset.peek)).slice(0, 12);
    for (const link of links) {
      const lines = await peekScrollsNeedlessly(link, link.dataset.peek);
      if (lines !== null) symbolPeeks.push(lines);
    }
    if (symbolPeeks.length) break;
  }
  const symbolDefinitionLines = symbolPeeks.length ? [Math.min(...symbolPeeks), Math.max(...symbolPeeks)] : [];
  return { pageScrollbarShown, crampedCode, overgrownCode, needlessScrolls, symbolDefinitionLines };
})()`;

const RESTORE_PROBE = `(async () => {
  const settle = (ms = 300) => new Promise(resolve => setTimeout(resolve, ms));
  const routes = window.ExplorePR.routes();
  const from = routes.includes('design') ? 'design' : 'overview';
  location.hash = 'files'; await settle();
  location.hash = from; await settle(700);
  const inProse = [...document.querySelectorAll('#main a[href^="#tour-"]:not([data-peek])')].filter(link => link instanceof HTMLElement);
  const link = inProse.sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top)[0]
    || document.querySelector('#rail a[href="#files"]');
  link.scrollIntoView({ block: 'center' }); await settle();
  const before = scrollY;
  if (before < 100) return { skipped: 'nothing to scroll past in ' + from };
  link.click(); await settle(700);
  const left = location.hash !== '#' + from;
  const landsWhereItLeads = link.getAttribute('href').includes('/') || scrollY === 0;
  history.back(); await settle(1200);
  const restores = location.hash === '#' + from && Math.abs(scrollY - before) <= 2;
  document.querySelector('#rail a[href="#files"]').click(); await settle();
  const newViewAtTop = scrollY === 0;
  return { left, landsWhereItLeads, restores, newViewAtTop, before, after: scrollY };
})()`;

const MARKS_PROBE = `(async () => {
  const settle = (ms = 300) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api;
  const routes = window.ExplorePR.routes();
  const views = ['design', 'tour-' + ((api.content.chapters || [])[0] || {}).id, 'readiness', 'findings', 'decisions'].filter(view => routes.includes(view) || view.startsWith('tour-'));
  const unfilled = [], unmarked = [];
  const ACTIONABLE = '#main a[data-peek^="decision:"], #main a[data-peek^="invariant:"], #main a[data-peek^="finding:"], #main a[href*="/passage-"]:not(.k-abstraction), #main a.ref[href^="#tour-"]';
  const offTheLine = [];
  const BASELINE_TOLERANCE = 1.5, SIZE_TOLERANCE = 1.5;
  const KIND_OF_TARGET = { design: 'design', inv: 'invariant', passage: 'passage', chapter: 'chapter', finding: 'finding', ledger: 'ledger' };
  const baselineBeside = element => {
    const box = element.getBoundingClientRect();
    const probe = document.createElement('span');
    probe.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline';
    element.before(probe);
    if (Math.abs(probe.getBoundingClientRect().left - box.left) > 1) element.after(probe);
    const line = probe.getBoundingClientRect().top;
    probe.remove();
    return line;
  };
  const glyphs = document.createElement('canvas').getContext('2d');
  const capHeightOf = element => { glyphs.font = getComputedStyle(element).font; return glyphs.measureText('H').actualBoundingBoxAscent; };
  const measureOnTheLine = (view, state) => document.querySelectorAll('#main .verdict-mark[data-tone], #main .new-here').forEach(element => {
    const box = element.getBoundingClientRect();
    if (!box.height) return;
    const text = element.parentElement, textSize = parseFloat(getComputedStyle(text).fontSize);
    const capsCentre = baselineBeside(element) - capHeightOf(text) / 2;
    const offset = (box.top + box.bottom) / 2 - capsCentre;
    if (Math.abs(offset) > BASELINE_TOLERANCE || box.height > textSize + SIZE_TOLERANCE || (element.matches('.verdict-mark') && box.height < textSize - SIZE_TOLERANCE)) {
      offTheLine.push(view + ' ' + state + ' ' + (element.dataset.markOf || 'new here') + ' ' + offset.toFixed(1) + 'px');
    }
  });
  for (const view of views) {
    location.hash = view; await settle();
    document.querySelectorAll('.verdict-mark[data-mark-of]').forEach(mark => { if (!mark.dataset.tone) unfilled.push(view + ' ' + mark.dataset.markOf); });
    measureOnTheLine(view, 'open');
    const targets = [...new Set([...document.querySelectorAll('#main .verdict-mark[data-mark-of]')].map(mark => mark.dataset.markOf))];
    const kept = targets.map(target => [target, api.store.get(target).status || '']);
    targets.forEach(target => {
      const kind = KIND_OF_TARGET[target.slice(0, target.indexOf(':'))];
      api.store.put(target, kind, { status: api.kinds[kind].opts[0][0] }, {});
    });
    await settle();
    measureOnTheLine(view, 'filled');
    kept.forEach(([target, status]) => api.store.put(target, KIND_OF_TARGET[target.slice(0, target.indexOf(':'))], { status }, {}));
    await settle();
    document.querySelectorAll(ACTIONABLE).forEach(link => { if (!link.querySelector('.verdict-mark[data-tone]')) unmarked.push(view + ' ' + link.getAttribute('href')); });
  }
  location.hash = 'readiness'; await settle();
  const MARKED_GATES = ['design', 'findings', 'invariants', 'ledger', 'chapters', 'accepted-risks'];
  const outstanding = [...document.querySelectorAll('#gates [data-gate]')].filter(gate => MARKED_GATES.includes(gate.dataset.gate))
    .flatMap(gate => [...gate.querySelectorAll('li:not(.muted)')])
    .filter(item => !item.querySelector('a[data-being-written]'));
  const outstandingLinked = outstanding.every(item => !!item.querySelector('a .verdict-mark[data-tone]'));
  const railMarked = [...document.querySelectorAll('#rail a.sub:not(.pending)')].every(link => !!link.querySelector('.verdict-mark[data-tone]'));
  return { unfilled: unfilled.slice(0, 10), unmarked: unmarked.slice(0, 10), offTheLine: offTheLine.slice(0, 10), outstandingLinked, outstandingCount: outstanding.length, railMarked };
})()`;

const PHONE_PROBE = `(async () => {
  const settle = (ms = 300) => new Promise(resolve => setTimeout(resolve, ms));
  const routes = window.ExplorePR.routes();
  const bar = () => document.querySelector('.topbar').getBoundingClientRect();
  const shown = el => !!el && el.getClientRects().length > 0;
  const result = {};
  location.hash = 'overview'; await settle();
  result.topBarOneLine = bar().height <= 60;
  const catalogue = ['decisions', 'invariants', 'findings'].find(route => routes.includes(route));
  if (catalogue) {
    location.hash = catalogue; await settle();
    const filters = () => document.querySelector('#main .filters');
    const toggle = filters().querySelector('.filters-toggle');
    result.filtersFolded = shown(toggle) && [...filters().querySelectorAll('select')].every(select => !shown(select));
    if (toggle) toggle.click(); await settle();
    result.filtersUnfold = [...filters().querySelectorAll('select')].every(select => shown(select));
    if (toggle) filters().querySelector('.filters-toggle').click(); await settle();
    window.scrollTo(0, 900); await settle();
    result.filtersBelowTopBar = filters().getBoundingClientRect().top >= bar().bottom - 1;
    const cards = [...document.querySelectorAll('#main article[id], #main .inv[id]')];
    const middle = cards[Math.floor(cards.length / 2)];
    if (middle) {
      location.hash = catalogue + '/' + encodeURIComponent(middle.id); await settle(900);
      const card = document.getElementById(middle.id).getBoundingClientRect();
      const covered = Math.max(bar().bottom, filters().getBoundingClientRect().bottom);
      result.itemBelowBars = card.top >= covered - 1 && card.top < innerHeight;
      result.landing = { card: card.top, covered };
    }
  }
  if (routes.includes('design')) {
    location.hash = 'design'; await settle();
    const link = document.querySelector('#main a[data-peek]');
    if (link) {
      link.scrollIntoView({ block: 'center' }); await settle();
      link.click(); await settle();
      const inline = document.querySelector('#main .peek.peek-inline');
      result.peeksInline = !!inline && !document.querySelector('.peek.peek-pop:not([hidden])')
        && inline.getBoundingClientRect().top > link.getBoundingClientRect().top && location.hash === '#design';
      link.click(); await settle();
      result.peekCloses = !document.querySelector('#main .peek.peek-inline');
    }
  }
  const abstractionView = ['design', 'abstractions'].find(route => routes.includes(route));
  if (abstractionView) {
    location.hash = abstractionView; await settle();
    const link = document.querySelector('#main a[data-peek^="abstraction:"]');
    if (link) {
      link.click(); await settle();
      const cards = [...document.querySelectorAll('.peek > :not(.peek-foot)')];
      result.peekedCardsUnedged = cards.length > 0 && cards.every(card => getComputedStyle(card).boxShadow === 'none');
      link.click(); await settle();
    }
  }
  const FULL_WIDTH_SHARE = 0.75;
  const textShare = (text, within) => text.getBoundingClientRect().width / (within.clientWidth - parseFloat(getComputedStyle(within).paddingLeft) - parseFloat(getComputedStyle(within).paddingRight));
  const pendingKinds = new Set(['decision', 'abstraction', 'invariant', 'risk', 'finding', 'test', 'term']);
  const cramped = [];
  for (const view of ['design', ...(window.ExplorePR.api.content.chapters || []).map(chapter => 'tour-' + chapter.id)]) {
    if (!pendingKinds.size) break;
    if (view === 'design' && !routes.includes('design')) continue;
    location.hash = view; await settle();
    for (const kind of [...pendingKinds]) {
      const link = document.querySelector('#main a[data-peek^="' + kind + ':"]');
      if (!link) continue;
      pendingKinds.delete(kind);
      link.click(); await settle();
      const peek = document.querySelector('.peek');
      const text = peek && peek.querySelector('.md');
      if (text && textShare(text, peek) < FULL_WIDTH_SHARE) cramped.push(kind + ' ' + Math.round(100 * textShare(text, peek)) + '%');
      link.click(); await settle();
    }
  }
  result.peekTextFullWidth = !cramped.length;
  result.crampedPeeks = cramped;
  if (routes.includes('invariants')) {
    location.hash = 'invariants'; await settle();
    const invariant = document.querySelector('#main .inv');
    if (invariant) result.invariantTextFullWidth = textShare(invariant.querySelector('.md'), invariant) >= FULL_WIDTH_SHARE;
    const walker = document.createTreeWalker(document.querySelector('#main'), NodeFilter.SHOW_TEXT, { acceptNode: node => (node.textContent.trim() === ',' && node.previousElementSibling ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP) });
    const strayCommas = [];
    for (let comma = walker.nextNode(); comma; comma = walker.nextNode()) {
      const range = document.createRange(); range.selectNodeContents(comma);
      const at = [...range.getClientRects()].pop(), item = [...comma.previousElementSibling.getClientRects()].pop();
      if (at && item && Math.abs(at.bottom - item.bottom) > 4) strayCommas.push(comma.previousElementSibling.textContent);
    }
    result.commasStayWithTheirItem = !strayCommas.length;
    result.strayCommas = strayCommas.slice(0, 3);
  }
  return result;
})()`;

const READINESS_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const api = window.ExplorePR.api, store = api.store, content = api.content;
  const drawnGates = () => [...document.querySelectorAll('#gates [data-gate]')].map(gate => gate.dataset.gate + ':' + gate.dataset.state);
  location.hash = 'readiness'; await settle();
  const expected = window.Readiness.gates(content, target => store.get(target), path => api.coverageOf(path)).map(gate => gate.id + ':' + gate.state);
  const gatesMatch = JSON.stringify(drawnGates()) === JSON.stringify(expected);
  const decision = window.Catalogue.of(content).decisions.find(each => each.item.id);
  let designTurns = null;
  if (decision) {
    const target = 'design:' + decision.item.id, kept = store.get(target);
    store.put(target, 'design', { status: 'disagree' }, {}); await settle();
    designTurns = drawnGates().includes('design:not-met');
    store.put(target, 'design', { status: kept.status || '' }, {}); await settle();
  }
  const approve = () => document.querySelector('#main .ctl[data-ctl="decision"] button[data-v="approve"]');
  const before = store.get('decision').status || '';
  approve().click(); await settle();
  const chipFollows = document.getElementById('decision-chip').textContent === 'Approve';
  store.put('decision', 'decision', { status: before }, {});
  const highRisk = content.files.filter(f => f.risk === 'high' && (api.coverageOf(f.path) || {}).state !== 'read').map(f => f.path);
  let highRiskOpens = null;
  if (highRisk.length) {
    location.hash = 'readiness'; await settle();
    document.querySelector('#gates [data-gate="high-risk"] [data-jump]').click(); await settle(700);
    const shown = [...document.querySelectorAll('#nav-tree .nav-file')].map(row => row.dataset.file);
    highRiskOpens = location.hash === '#files' && shown.length === highRisk.length && shown.every(path => highRisk.includes(path));
    document.querySelector('[data-clear-facets]').click(); await settle();
  }
  return { gatesMatch, designTurns, chipFollows, highRiskOpens };
})()`;

const FINDINGS_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const content = window.ExplorePR.api.content;
  const observed = content.findings.filter(finding => finding.source && finding.source !== 'review');
  if (!observed.length) return { skipped: 'no observations' };
  location.hash = 'overview'; await settle();
  location.hash = 'findings'; await settle();
  const listed = observed.every(finding => document.getElementById('f-' + finding.id));
  const source = document.querySelector('[data-ff="source"]');
  source.value = 'reading-pass'; source.dispatchEvent(new Event('change', { bubbles: true })); await settle();
  const narrowed = document.querySelectorAll('#main article.finding').length === content.findings.filter(finding => finding.source === 'reading-pass').length;
  document.querySelector('[data-ff="source"]').value = '';
  document.querySelector('[data-ff="source"]').dispatchEvent(new Event('change', { bubbles: true })); await settle();
  const chapter = content.chapters.find(each => content.findings.some(finding => finding.chapter === each.id));
  location.hash = 'tour-' + chapter.id; await settle();
  const link = document.querySelector('#main .item-list a[data-peek^="finding:"]');
  const wanted = link.dataset.peek.slice('finding:'.length);
  link.click(); await settle();
  const peek = document.querySelector('.peek:not([hidden])[data-peek-of="finding:' + CSS.escape(wanted) + '"]');
  const peeksAtItsFinding = !!peek && !!peek.querySelector('.ctl[data-ctl="finding:' + CSS.escape(wanted) + '"]');
  if (!peeksAtItsFinding) return { listed, narrowed, peeksAtItsFinding };
  peek.querySelector('[data-jump="findings"]').click(); await settle();
  const shown = [...document.querySelectorAll('#main article.finding')].map(article => article.id);
  const opensItsFinding = location.hash === '#findings/f-' + encodeURIComponent(wanted) && shown.length === 1 && shown[0] === 'f-' + wanted;
  return { listed, narrowed, peeksAtItsFinding, opensItsFinding };
})()`;

const DESIGN_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const article = (window.ExplorePR.api.content.design || {}).article || [];
  if (!article.length) return { skipped: 'no design article' };
  location.hash = 'design'; await settle();
  const excerpts = article.flatMap(section => section.blocks || []).filter(block => block.kind === 'code').length;
  return {
    sections: document.querySelectorAll('#main .article-section').length === article.length,
    excerptsResolved: document.querySelectorAll('#main .excerpt .code table').length === excerpts && !document.querySelector('#main [data-pending-slice]'),
    signOff: !!document.querySelector('#main .ctl[data-ctl="design-overall"]'),
    noCatalogue: !document.querySelector('#main .abs-grid'),
  };
})()`;

const NOTES_PROBE = `(async () => {
  const settle = ms => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api, store = api.store;
  const passage = (api.content.chapters || []).flatMap(chapter => chapter.passages || [])[0];
  const kept = { general: store.get('notes:general'), passage: passage && store.get('passage:' + passage.id) };
  const type = (box, text) => { box.focus(); box.value = text; box.dispatchEvent(new Event('input', { bubbles: true })); };
  location.hash = 'notes'; await settle(300);
  const general = document.getElementById('general-notes');
  type(general, 'Smoke: ask about the lock');
  await settle(900);
  const exported = document.getElementById('notes-md').value;
  const generalSaved = store.get('notes:general').note === 'Smoke: ask about the lock';
  const generalExported = /\\n## General notes\\n\\nSmoke: ask about the lock\\n/.test(exported) && exported.indexOf('## General notes') === exported.indexOf('## ');
  const generalKeepsFocus = document.activeElement === general;
  general.blur();
  let cardSaved = null, cardKeepsFocus = null;
  if (passage) {
    store.put('passage:' + passage.id, 'passage', { status: 'question' }, { label: 'Smoke passage' }); await settle(300);
    const note = document.querySelector('.ctl[data-ctl="' + CSS.escape('passage:' + passage.id) + '"] textarea[data-note]');
    type(note, 'Smoke: why here?');
    await settle(900);
    cardSaved = store.get('passage:' + passage.id).note === 'Smoke: why here?';
    cardKeepsFocus = document.activeElement === note;
    note.blur();
  }
  const restore = (target, kind, record) => store.put(target, kind, { status: record.status || '', note: record.note || '' }, {});
  restore('notes:general', 'notes', kept.general);
  if (passage) restore('passage:' + passage.id, 'passage', kept.passage);
  return { generalSaved, generalExported, generalKeepsFocus, cardSaved, cardKeepsFocus };
})()`;

const CATALOGUE_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const api = window.ExplorePR.api;
  const catalogue = window.Catalogue.of(api.content);
  const expected = {
    decisions: ['article.decision', catalogue.decisions.length],
    abstractions: ['.abs', catalogue.abstractions.length],
    invariants: ['.inv, tr[id^="risk-"]', catalogue.invariants.length + catalogue.risks.length],
    tests: ['tr.test-row', catalogue.tests.length],
  };
  const routes = window.ExplorePR.routes();
  const counted = {};
  for (const [route, [cards, count]] of Object.entries(expected)) {
    if (!routes.includes(route)) continue;
    location.hash = route; await settle();
    const drawn = document.querySelectorAll('#main ' + cards.split(', ').join(', #main ')).length;
    counted[route] = drawn === count || { drawn, count };
  }
  const evidence = window.PassageEvidence.index(api.content);
  const decision = catalogue.decisions.find(each => each.item.id && evidence.shownAt(each.item.id).length);
  if (!decision) return { counted, skipped: 'no decision a passage carries' };
  const target = 'design:' + decision.item.id;
  const firstPassage = evidence.shownAt(decision.item.id)[0];
  const chapter = api.content.chapters.find(each => (each.passages || []).some(passage => passage.id === firstPassage));
  const control = () => document.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"]');
  location.hash = 'decisions'; await settle();
  control().querySelector('button[data-v="question"]').click(); await settle();
  location.hash = 'tour-' + chapter.id; await settle();
  const mark = document.querySelector('#passage-' + CSS.escape(firstPassage) + ' .carries .verdict-mark[data-mark-of="' + CSS.escape(target) + '"]');
  const verdictTravels = !!mark && mark.dataset.tone === 'warn';
  api.store.put(target, 'design', { status: '' }, {});
  return { counted, verdictTravels };
})()`;

const HEADS_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, content = api.content;
  const settle = () => new Promise(r => setTimeout(r, 500));
  const file = content.files.find(f => window.ReviewCoverage.changedLinesOf((api.diff || {})[f.path]).length);
  if (!file || !content.pr.head) return { skipped: 'no head, or no file with a changed line' };
  const path = file.path, target = 'file:' + path, earlier = 'earlier-head';
  const bar = () => document.querySelector('[data-coverage-of="' + CSS.escape(path) + '"]');
  const since = () => document.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"] [data-since-note]');
  const recordedAt = (head, lineage) => {
    content.lineage = { ...(content.lineage || {}), [earlier]: { [path]: lineage } };
    store.docs.set(target, { ...store.get(target), head });
    store.version++;
    api.rerender();
  };
  store.put(target, 'file', { status: 'ok' }, {});
  const saved = store.get(target);
  const stamped = saved.head === content.pr.head && Array.isArray(saved.claimed) && saved.claimed.length > 0;
  api.openFile(path); await settle();
  const readAtHead = +bar().dataset.read;
  recordedAt(earlier, { new: [], old: [], changed: true }); api.openFile(path); await settle();
  const rewrittenUnread = readAtHead > 0 && +bar().dataset.read === 0;
  const marked = !!since() && !since().hidden && since().textContent.includes(earlier.slice(0, 7));
  const banner = document.querySelector('#store-banner');
  const announced = !!banner && !banner.hidden && /moved/.test(banner.textContent);
  recordedAt(earlier, 'same'); api.openFile(path); await settle();
  const untouchedCarried = +bar().dataset.read === readAtHead && !!since() && since().hidden;
  store.put(target, 'file', { note: 'checked' }, {});
  const noteKeepsHead = store.get(target).head === earlier;
  store.put(target, 'file', { status: 'issue' }, {});
  const verdictRestamps = store.get(target).head === content.pr.head;
  store.put(target, 'file', { status: '', note: '' }, {});
  delete content.lineage[earlier];
  return { stamped, rewrittenUnread, marked, announced, untouchedCarried, noteKeepsHead, verdictRestamps };
})()`;

const DIAGRAMS_PROBE = `(async () => {
  const settle = () => new Promise(resolve => setTimeout(resolve, 300));
  const seen = {};
  let tracing = { skipped: 'no diagram with an arrow' };
  for (const route of [...window.ExplorePR.figureViews(), ...window.ExplorePR.customViews()]) {
    location.hash = route; await settle();
    for (let waited = 0; waited < 40 && document.querySelector('[data-drawing]'); waited++) await settle();
    if (document.querySelector('[data-drawing]')) { seen[route] = ['a diagram was still being drawn after 12 seconds']; continue; }
    if (!document.querySelector('svg.dk, .dk-drawn')) continue;
    const checked = await ${DRAWING_CHECKS};
    [...checked.diagrams, ...${SELF_DRAWN_CHECKS}].forEach(each => { seen[each.id] = each.problems; });
    const traced = await ${TRACING_CHECK};
    if (!traced.skipped) tracing = traced;
    const link = document.querySelector('svg.dk .node-link');
    if (link && !('linkOpens' in seen)) {
      const before = location.hash;
      link.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      await settle();
      seen.linkOpens = location.hash !== before || !!document.querySelector('#file-pane');
    }
  }
  const { linkOpens = null, ...problems } = seen;
  if (!Object.keys(problems).length) return { skipped: 'no kit diagram on the page' };
  return { problems, tracing, linkOpens };
})()`;

const NAVIGATOR_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  location.hash = 'files'; await settle();
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  choose('groupBy', 'tree'); choose('sortBy', 'path'); await settle();
  const fileRows = () => [...document.querySelectorAll('#nav-tree .nav-file')];
  const shownPaths = () => fileRows().map(row => row.dataset.file);
  const folderHolding = path => [...document.querySelectorAll('#nav-tree .nav-folder')].find(row => path.startsWith(row.dataset.toggleNode.replace(/^folder::/, '')));
  const nested = api.content.files.find(f => f.path.includes('/'));
  if (!nested) return { skipped: 'no file in a directory' };
  const everyFileDrawn = shownPaths().length === api.content.files.length;
  const folder = folderHolding(nested.path);
  const treeDrawn = !!folder && everyFileDrawn;
  folder.click(); await settle();
  const collapseHides = !shownPaths().includes(nested.path);
  api.openFile(nested.path, null, 'new'); await settle(700);
  const openingReveals = shownPaths().includes(nested.path);
  const layers = [...new Set(api.content.files.map(f => f.layer))];
  const layer = layers.find(id => api.content.files.some(f => f.layer !== id)) || layers[0];
  const role = document.querySelector('#nav-facets [data-facet="layer"]');
  role.open = true;
  const box = role.querySelector('[data-facet-value="' + CSS.escape(layer) + '"]');
  const chip = role.querySelector('summary'), chipTop = chip.getBoundingClientRect().top, treeTop = document.querySelector('#nav-tree').getBoundingClientRect().top;
  box.checked = true; box.dispatchEvent(new Event('change', { bubbles: true })); await settle();
  const controlsStay = chip.isConnected && role.open && chip.getBoundingClientRect().top === chipTop && document.querySelector('#nav-tree').getBoundingClientRect().top === treeTop;
  const ofLayer = new Set(api.content.files.filter(f => f.layer === layer).map(f => f.path));
  const count = +document.querySelector('#nav-facets [data-facet="layer"] [data-facet-value="' + CSS.escape(layer) + '"]').closest('label').querySelector('[data-facet-count]').textContent.replace(/,/g, '');
  const roleNarrows = shownPaths().length === ofLayer.size && shownPaths().every(path => ofLayer.has(path)) && count === ofLayer.size;
  document.querySelector('[data-clear-facets]').click(); await settle();
  const query = document.querySelector('#fq');
  query.value = '!test'; query.dispatchEvent(new Event('input', { bubbles: true })); await settle(700);
  const excludes = shownPaths().length > 0 && shownPaths().every(path => !/test/i.test(path));
  query.value = ''; query.dispatchEvent(new Event('input', { bubbles: true })); await settle(700);
  const inFolder = api.content.files.find(f => f.path.includes('/') && api.coverageOf(f.path) && api.coverageOf(f.path).changed);
  const row = folderHolding(inFolder.path);
  const before = row.querySelector('[data-folder-count-of]').textContent;
  api.store.put('file:' + inFolder.path, 'file', { status: 'ok' }, {}); await settle();
  const totalsInPlace = row.isConnected && row.querySelector('[data-folder-count-of]').textContent !== before;
  api.store.put('file:' + inFolder.path, 'file', { status: '' }, {}); await settle();
  const pillsAt = () => [...document.querySelectorAll('#nav-facets summary')].map(pill => { const at = pill.getBoundingClientRect(); return at.left + ',' + at.top; }).join(' ');
  const pillsBefore = pillsAt();
  const progress = document.querySelector('#nav-facets [data-facet="progress"]');
  progress.querySelector('summary').click(); await settle();
  const pillsStay = progress.open && pillsAt() === pillsBefore;
  document.body.click(); await settle();
  choose('groupBy', 'none'); choose('sortBy', 'size'); await settle();
  const sizes = fileRows().map(row => { const f = api.content.files.find(each => each.path === row.dataset.file); return f.add + f.del; });
  const flattened = !document.querySelector('#nav-tree .nav-folder, #nav-tree .nav-group') && sizes.length === api.content.files.length && sizes.every((n, i) => !i || sizes[i - 1] >= n);
  const nav = document.querySelector('#nav-tree');
  const searchTop = document.querySelector('#fq').getBoundingClientRect().top;
  const listScrolls = nav.scrollHeight > nav.clientHeight;
  nav.scrollTop = nav.scrollHeight;
  const filtersPinned = listScrolls ? nav.scrollTop > 0 && document.querySelector('#fq').getBoundingClientRect().top === searchTop : null;
  nav.scrollTop = Math.min(200, nav.scrollHeight - nav.clientHeight);
  const kept = nav.scrollTop, frame = nav.getBoundingClientRect();
  const inView = fileRows().filter(row => { const at = row.getBoundingClientRect(); return at.top >= frame.top && at.bottom <= frame.bottom; });
  inView[inView.length - 1].click(); await settle();
  const barBottom = document.querySelector('.topbar').getBoundingClientRect().bottom, paneTop = document.querySelector('#file-pane').getBoundingClientRect().top;
  const navigatorStays = nav.scrollTop === kept;
  const paneBelowTopBar = paneTop >= barBottom && paneTop - barBottom <= 16;
  choose('groupBy', 'tree'); choose('sortBy', 'path'); await settle();
  const handle = document.querySelector('.nav-resizer'), drawerWidth = () => Math.round(document.querySelector('.nav-drawer').getBoundingClientRect().width);
  const narrow = drawerWidth();
  handle.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true, cancelable: true })); await settle();
  const widens = drawerWidth() === narrow + 24;
  handle.dispatchEvent(new MouseEvent('dblclick', { bubbles: true })); await settle();
  const resets = drawerWidth() === narrow;
  const edged = () => [...document.querySelectorAll('#nav-tree .fl-item')].filter(row => getComputedStyle(row, '::before').content !== 'none').length;
  const picks = [...document.querySelectorAll('#nav-tree .pick')].map(box => Math.round(box.getBoundingClientRect().left));
  const picksAligned = picks.length > 1 && picks.every(left => left === picks[0]);
  const quietByDefault = edged() === 0;
  document.querySelector('[data-toggle-risk]').click(); await settle();
  const riskEdges = quietByDefault && edged() === document.querySelectorAll('#nav-tree .fl-item').length;
  document.querySelector('[data-toggle-risk]').click(); await settle();
  return { file: nested.path, layer, treeDrawn, collapseHides, openingReveals, roleNarrows, controlsStay, excludes, totalsInPlace, pillsStay, flattened, filtersPinned, navigatorStays, paneBelowTopBar, widens, resets, riskEdges, picksAligned };
})()`;

const BULK_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  location.hash = 'files'; await settle();
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  choose('groupBy', 'tree'); choose('sortBy', 'path'); await settle();
  const filesIn = row => api.content.files.map(f => f.path).filter(path => path.startsWith(row.dataset.toggleNode.replace(/^folder::/, '')));
  const folder = [...document.querySelectorAll('#nav-tree .nav-folder')].find(row => filesIn(row).length >= 2);
  if (!folder) return { skipped: 'no folder holding two files' };
  const paths = filesIn(folder), flagged = paths[0];
  api.store.put('file:' + flagged, 'file', { status: 'issue' }, {}); await settle();
  const before = Object.fromEntries(paths.map(path => [path, api.store.get('file:' + path).status || '']));
  const row = () => document.querySelector('#nav-tree [data-toggle-node="' + CSS.escape(folder.dataset.toggleNode) + '"]');
  row().parentElement.querySelector('.pick').click(); await settle();
  const barShown = !document.querySelector('#bulk-bar').hidden && document.querySelector('#bulk-count').textContent.startsWith(String(paths.length));
  document.querySelector('#bulk-bar [data-bulk="ok"]').click(); await settle();
  const issueKept = api.store.get('file:' + flagged).status === 'issue';
  const othersReviewed = paths.slice(1).every(path => api.store.get('file:' + path).status === 'ok');
  const [read, changed] = row().querySelector('[data-folder-count-of]').textContent.replace(/,/g, '').split('/').map(Number);
  const folderRead = changed > 0 && read === changed;
  const toast = document.querySelector('#undo-toast');
  const toastSays = !toast.hidden && /with an Issue left as it was/.test(toast.textContent) && !!toast.querySelector('[data-undo]');
  const selectionCleared = document.querySelector('#bulk-bar').hidden;
  toast.querySelector('[data-undo]').click(); await settle();
  const undone = paths.every(path => (api.store.get('file:' + path).status || '') === before[path]);
  api.store.put('file:' + flagged, 'file', { status: '' }, {}); await settle();
  return { folder: folder.dataset.toggleNode, files: paths.length, barShown, issueKept, othersReviewed, folderRead, toastSays, selectionCleared, undone };
})()`;

const KEYS_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 350) => new Promise(r => setTimeout(r, ms));
  const press = (key, on = document.body) => on.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  location.hash = 'files'; await settle();
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  choose('groupBy', 'none'); choose('sortBy', 'path'); await settle();
  const rows = () => [...document.querySelectorAll('#nav-tree .nav-file')];
  const current = () => (document.querySelector('#nav-tree .nav-file[aria-current="true"]') || {}).dataset?.file;
  const unreadFiles = rows().map(row => row.dataset.file).filter(path => { const cov = api.coverageOf(path); return cov && cov.changed && cov.read === 0; });
  if (unreadFiles.length < 3) return { skipped: 'fewer than three unread files' };
  const start = unreadFiles[0];
  rows().find(row => row.dataset.file === start).click(); await settle();
  const order = rows().map(row => row.dataset.file), at = order.indexOf(start);
  press('j'); await settle();
  const jMoves = current() === order[at + 1];
  press('k'); await settle();
  const kReturns = current() === start;
  press(']'); await settle();
  const cursor = () => [...document.querySelectorAll('#file-code tr.chunk-cursor')];
  const chunkCursor = cursor().length > 0;
  press('m'); await settle();
  const chunkMarked = cursor().length > 0 && cursor().every(tr => tr.classList.contains('read'));
  press('z'); await settle();
  const markUndone = cursor().every(tr => tr.classList.contains('unread'));
  press('i'); await settle();
  const note = document.querySelector('#file-pane .ctl[data-ctl="file:' + CSS.escape(start) + '"] textarea');
  const issueNoted = api.store.get('file:' + start).status === 'issue' && /^(head|base) \\d+/.test(note.value) && note.value.endsWith(': ') && document.activeElement === note;
  press('Escape', note); await settle();
  const fieldLeft = document.activeElement !== note;
  press('z'); await settle(900);
  const issueUndone = !api.store.get('file:' + start).status;
  api.store.put('file:' + start, 'file', { note: '' }, {}); await settle();
  press('?'); await settle();
  const helpOpens = !document.querySelector('#keys-help').hidden && document.querySelectorAll('#keys-help dt').length > 10;
  press('Escape'); await settle();
  const helpCloses = document.querySelector('#keys-help').hidden;
  press('r'); await settle();
  const advances = api.store.get('file:' + start).status === 'ok' && current() !== start && unreadFiles.includes(current());
  press('z'); await settle();
  api.store.put('file:' + start, 'file', { status: '' }, {}); await settle();
  press('x'); await settle();
  const xSelects = !document.querySelector('#bulk-bar').hidden;
  press('Escape'); await settle();
  const escapeDeselects = document.querySelector('#bulk-bar').hidden;
  const shownBefore = rows().length;
  api.store.put('file:' + order[0], 'file', { status: 'ok' }, {}); await settle();
  press('u'); await settle();
  const uNarrows = rows().length < shownBefore && !rows().some(row => row.dataset.file === order[0]);
  press('u'); await settle();
  api.store.put('file:' + order[0], 'file', { status: '' }, {}); await settle();
  choose('groupBy', 'tree'); await settle();
  press('g'); await settle();
  const gCycles = document.querySelector('[data-nav-pref="groupBy"]').value === 'none' && !document.querySelector('#nav-tree .nav-folder');
  choose('groupBy', 'tree'); await settle();
  const treeRow = document.querySelector('#nav-tree .fl-item[tabindex="0"]');
  treeRow.focus();
  const lastRow = [...document.querySelectorAll('#nav-tree .fl-item')].pop() === treeRow;
  press(lastRow ? 'ArrowUp' : 'ArrowDown', treeRow); await settle();
  const arrowMoves = document.activeElement !== treeRow && document.activeElement.classList.contains('fl-item');
  const folder = document.querySelector('#nav-tree .nav-folder[aria-expanded="true"]');
  folder.focus();
  press('ArrowLeft', folder); await settle();
  const arrowCollapses = document.querySelector('#nav-tree [data-toggle-node="' + CSS.escape(folder.dataset.toggleNode) + '"]').getAttribute('aria-expanded') === 'false';
  press('ArrowRight', document.activeElement); await settle();
  press('f'); await settle();
  const fFocusesList = !!document.activeElement.closest('#nav-tree') && document.activeElement.getAttribute('aria-current') === 'true';
  press('c', document.activeElement); await settle();
  const cFocusesCode = document.activeElement === document.querySelector('#file-pane');
  let commitKeys = null, commitFileKeys = null;
  if ((api.content.commits || []).length > 1) {
    location.hash = 'commits'; await settle(700);
    const selected = () => document.querySelector('#nav-tree .nav-commit[aria-current="true"]').dataset.commit;
    const before = selected();
    press('J'); await settle();
    const after = selected();
    press('K'); await settle();
    commitKeys = after !== before && selected() === before;
    const many = Object.values(api.commits).find(c => !c.merge && c.files.length > 1);
    if (many) {
      api.openCommit(many.sha); await settle(700);
      const inCommit = api.navigator.order().filter(key => key.startsWith(many.sha + ':'));
      press('j'); await settle();
      const block = document.querySelector('#commit-code > .code');
      const bar = document.querySelector('.topbar').getBoundingClientRect().bottom, top = block.getBoundingClientRect().top;
      commitFileKeys = api.navigator.current() === inCommit[1] && block.dataset.commitFile === inCommit[1].slice(many.sha.length + 1) && top >= bar && top - bar <= 16;
    }
  }
  return { file: start, jMoves, kReturns, chunkCursor, chunkMarked, markUndone, issueNoted, fieldLeft, issueUndone, helpOpens, helpCloses, advances, xSelects, escapeDeselects, uNarrows, gCycles, arrowMoves, arrowCollapses, fFocusesList, cFocusesCode, commitKeys, commitFileKeys };
})()`;

const MARK_KEY_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  const press = key => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  const kindOf = tr => tr.matches('tr[data-lk]') ? 'changed' : tr.matches('tr.anno, tr.blk') ? 'annotation' : tr.matches('tr.gap') ? 'gap' : 'context';
  const chunksIn = block => [...block.querySelectorAll('table')].flatMap(table => window.ReviewCoverage.chunksOf([...table.rows].map(kindOf))
    .map(({ first, last }) => [...table.rows].slice(first, last + 1).filter(tr => tr.matches('tr[data-lk]'))));
  const read = rows => rows.every(tr => tr.classList.contains('read'));
  location.hash = 'files'; await settle();
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  choose('groupBy', 'none'); await settle();
  const navRow = path => document.querySelector('#nav-tree .nav-file[data-file="' + CSS.escape(path) + '"]');
  const unread = api.content.files.map(f => f.path).filter(path => { const cov = api.coverageOf(path); return cov && cov.changed && !cov.read && navRow(path); });
  let path = null, other = null;
  for (const each of unread) {
    navRow(each).click(); await settle(250);
    if (chunksIn(document.querySelector('#file-code')).length >= 2) { path = each; break; }
  }
  if (!path) return { skipped: 'no unread file with two chunks' };
  other = unread.find(each => each !== path);
  const [first] = chunksIn(document.querySelector('#file-code'));
  api.store.put('lines:' + path, 'lines', { lines: first.map(tr => tr.dataset.lk), status: 'marked' }, {}); await settle();
  navRow(other).click(); await settle();
  navRow(path).click(); await settle();
  press('m'); await settle();
  const [firstAfter, secondAfter] = chunksIn(document.querySelector('#file-code'));
  const firstStaysMarked = read(firstAfter);
  const marksFirstUnreadChunk = read(secondAfter);
  api.store.put('lines:' + path, 'lines', { lines: [], status: '' }, {}); await settle();
  let marksInCurrentCommitFile = null;
  const commits = Object.values(api.commits || {});
  const twoUnreadFiles = commits.find(c => !c.merge && c.files.filter(file => window.ReviewCoverage.commitCoverage({ ...c, files: [file] }, []).changed > 0).length >= 2);
  if (twoUnreadFiles) {
    location.hash = 'commits'; await settle(700);
    api.openCommit(twoUnreadFiles.sha); await settle(700);
    const whole = document.querySelector('[data-commit-pane="whole"]');
    if (whole && whole.getAttribute('aria-pressed') !== 'true') { whole.click(); await settle(700); }
    const readIn = () => [...document.querySelectorAll('#commit-code > .code')].map(block => [block.dataset.commitFile, block.querySelectorAll('tr.read[data-lk]').length]);
    press('j'); await settle();
    const currentFile = api.navigator.current().slice(twoUnreadFiles.sha.length + 1);
    const before = Object.fromEntries(readIn());
    press('m'); await settle();
    const grew = readIn().filter(([file, count]) => count > before[file]).map(([file]) => file);
    marksInCurrentCommitFile = grew.length === 1 && grew[0] === currentFile;
    press('z'); await settle();
  }
  return { file: path, firstStaysMarked, marksFirstUnreadChunk, marksInCurrentCommitFile };
})()`;

const RECHECKS_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, head = api.content.pr.head;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  const finding = (api.content.findings || [])[0];
  if (!finding) return { skipped: 'no finding' };
  const target = 'finding:' + finding.id;
  const kept = { ...store.get(target) }, keptRechecks = api.content.rechecks;
  api.content.rechecks = [{ target, outcome: 'addressed', said: 'Probe: now bounded.', head }];
  store.put(target, 'finding', { status: 'fix-now', head: 'e'.repeat(40) }, { label: 'Probe finding' }, { preserveHead: true });
  location.hash = 'overview'; await settle();
  const announced = /re-checked/i.test((document.querySelector('#store-banner') || {}).textContent || '');
  location.hash = 'notes'; await settle();
  const control = document.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"]');
  const shownWithTheItem = !!control && /Addressed/.test(control.textContent) && control.textContent.includes('Probe: now bounded.');
  const summary = document.querySelector('[data-since-last-pass]');
  const summarised = !!summary && /1 addressed/i.test(summary.textContent);
  const exported = /Re-checked at [0-9a-f]{7}: Addressed — Probe: now bounded\\./.test(document.getElementById('notes-md').value);
  api.content.rechecks = keptRechecks;
  if (kept.target) store.put(target, 'finding', { status: kept.status || '', note: kept.note || '', head: kept.head, claimed: kept.claimed }, {}, { preserveHead: true });
  else store.docs.delete(target);
  location.hash = 'overview'; await settle();
  return { announced, shownWithTheItem, summarised, exported };
})()`;

const VANISHED_COMMIT_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, head = api.content.pr.head;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 30 && !Object.keys(api.commits || {}).length; i++) await settle();
  const commit = Object.values(api.commits || {}).find(c => !c.merge && window.ReviewCoverage.commitLines(c).some(row => row.counted && api.diff[row.path]));
  if (!commit) return { skipped: 'no commit with a line in the whole diff' };
  const target = 'commit:' + commit.sha;
  store.put(target, 'commit', { status: 'ok' }, { label: 'probe' }); await settle();
  const claimed = store.get(target).claimed;
  const stamped = Array.isArray(claimed) && claimed.length > 0 && claimed.every(entry => entry.path && entry.lines.length);
  const recorded = window.ReviewCoverage.commitReadLines(commit);
  store.put(target, 'commit', { status: '' }, {}); await settle();
  const path = recorded[0].path;
  const readBefore = api.coverageOf(path).read;
  const vanished = 'commit:' + 'f'.repeat(40);
  store.put(vanished, 'commit', { status: 'ok', head, claimed: recorded }, { label: 'vanished' }, { preserveHead: true }); await settle();
  const vanishedCommitStillReads = api.coverageOf(path).read > readBefore;
  store.put(vanished, 'commit', { status: '' }, {}, { preserveHead: true }); store.docs.delete(vanished); await settle();
  return { commit: commit.sha, stamped, vanishedCommitStillReads };
})()`;

const REGIVEN_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, head = api.content.pr.head;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  const press = key => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  const EARLIER = 'e'.repeat(40);
  if (!head) return { skipped: 'no head to give a verdict again at' };
  location.hash = 'files'; await settle();
  const choose = (pref, value) => { const select = document.querySelector('[data-nav-pref="' + pref + '"]'); select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); };
  choose('groupBy', 'none'); await settle();
  const path = api.content.files.map(f => f.path).find(p => document.querySelector('#nav-tree .nav-file[data-file="' + CSS.escape(p) + '"]'));
  if (!path) return { skipped: 'no file listed' };
  const target = 'file:' + path;
  const givenEarlier = () => store.put(target, 'file', { status: 'ok', head: EARLIER }, { label: path }, { preserveHead: true });
  const record = () => store.get(target);
  const atThisHead = () => record().status === 'ok' && record().head === head;
  const open = async () => { document.querySelector('#nav-tree .nav-file[data-file="' + CSS.escape(path) + '"]').click(); await settle(); };
  await open();
  givenEarlier(); await settle();
  press('r'); await settle();
  const keyGivesAgain = atThisHead();
  givenEarlier(); await open();
  document.querySelector('#file-pane .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]').click(); await settle();
  const buttonGivesAgain = atThisHead();
  document.querySelector('#file-pane .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]').click(); await settle();
  const buttonStillTakesBack = !record().status;
  givenEarlier(); await settle();
  document.querySelector('[data-pick-file="' + CSS.escape(path) + '"]').click(); await settle();
  document.querySelector('#bulk-bar [data-bulk="ok"]').click(); await settle();
  const bulkGivesAgain = atThisHead();
  store.put(target, 'file', { status: '' }, {}); await settle();
  return { file: path, keyGivesAgain, buttonGivesAgain, buttonStillTakesBack, bulkGivesAgain };
})()`;

const STAND_IN_FAULTS = `(view => {
  const spoken = element => {
    const copy = element.cloneNode(true);
    copy.querySelectorAll('[aria-hidden="true"]').forEach(hidden => hidden.remove());
    return (element.getAttribute('aria-label') || '') + copy.textContent.trim();
  };
  return {
    unlabelled: [...document.querySelectorAll('[aria-busy="true"]')].filter(region => !spoken(region)).map(() => view),
    unhidden: [...document.querySelectorAll('.skeleton')].filter(shape => !shape.closest('[aria-hidden="true"]')).map(() => view),
    strayed: [...document.querySelectorAll('.skeleton')].filter(shape => !shape.closest('[aria-busy="true"]')).map(() => view),
  };
})`;

const PENDING_PROBE = `(async () => {
  const content = window.ExplorePR.api.content;
  const pending = window.DeckRelease.pendingChapters(content);
  if (!pending.length) return { skipped: 'nothing pending' };
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  const linkTo = (selector, chapter) => document.querySelector(selector + '[href="#tour-' + CSS.escape(chapter.id) + '"]');
  const beingWritten = element => !!element && /being written/i.test(element.textContent);
  const skeletoned = element => !!element && !!element.querySelector('.skeleton');
  const faults = { unlabelled: [], unhidden: [], strayed: [] };
  const noteFaults = view => Object.entries((${STAND_IN_FAULTS})(view)).forEach(([kind, found]) => faults[kind].push(...found));
  const unskeletoned = [];
  const expectSkeleton = (surface, chapter, element) => { if (!skeletoned(element)) unskeletoned.push(surface + ':' + chapter.id); };
  location.hash = 'overview'; await settle(700);
  noteFaults('overview');
  const progressRow = label => [...document.querySelectorAll('#where-you-are tr')].find(tr => tr.cells[0].textContent === label);
  const progressUnmarked = ['Chapters signed off', 'Passages read', 'Invariants checked'].filter(label => {
    const cell = (progressRow(label) || { cells: [] }).cells[1];
    return !(cell && cell.querySelector('[aria-busy="true"] .skeleton') && /being written/i.test(cell.textContent));
  });
  const unrailed = pending.filter(chapter => !beingWritten(linkTo('#rail a.sub.pending', chapter))).map(chapter => chapter.id);
  const unnamedInOverview = pending.filter(chapter => !linkTo('#main [data-being-written] a', chapter)).map(chapter => chapter.id);
  pending.forEach(chapter => {
    expectSkeleton('rail', chapter, linkTo('#rail a.sub.pending', chapter));
    const row = linkTo('#main tr.pending a', chapter);
    expectSkeleton('overview', chapter, row && row.closest('tr'));
  });
  location.hash = 'tour'; await settle();
  noteFaults('tour');
  const untoured = [
    ...(window.ExplorePR.routes().includes('tour') ? [] : ['tour']),
    ...(/\\b0 (chapters|passages)\\b/.test((document.querySelector('#main .lede') || {}).textContent || '') ? ['lede'] : []),
    ...pending.filter(chapter => !beingWritten(linkTo('#main a.chapter-card.pending', chapter))).map(chapter => chapter.id),
  ];
  pending.forEach(chapter => expectSkeleton('tour', chapter, linkTo('#main a.chapter-card.pending', chapter)));
  location.hash = 'readiness'; await settle();
  noteFaults('readiness');
  pending.forEach(chapter => {
    const listed = linkTo('#main [data-gate="chapters"] a[data-being-written]', chapter);
    expectSkeleton('readiness', chapter, listed && listed.closest('li'));
  });
  const placeholderless = [];
  for (const chapter of pending) {
    location.hash = 'tour-' + chapter.id; await settle();
    noteFaults('tour-' + chapter.id);
    const shown = document.querySelector('#main [data-pending-chapter="' + CSS.escape(chapter.id) + '"]');
    const heading = (document.querySelector('#main h1') || {}).textContent;
    if (!beingWritten(shown) || heading !== chapter.title || document.querySelectorAll('#main [data-pending-slice]').length) placeholderless.push(chapter.id);
    expectSkeleton('chapter', chapter, document.querySelector('#main [aria-busy="true"]'));
    expectSkeleton('figure', chapter, document.querySelector('#main [aria-busy="true"] .figure-stand-in'));
  }
  const filesOfPending = (content.files || []).filter(file => window.DeckRelease.pendingChapterOf(content, file.path));
  const unclaimedFiles = [];
  if (filesOfPending.length) {
    location.hash = 'map'; await settle(700);
    noteFaults('map');
    filesOfPending.forEach(file => {
      const chapter = window.DeckRelease.pendingChapterOf(content, file.path);
      const cell = document.querySelector('#main [data-read-of="' + CSS.escape(file.path) + '"]');
      const claimed = cell && linkTo('#main tr a[data-being-written]', chapter) && cell.closest('tr').querySelector('[aria-busy="true"] .skeleton + a[href="#tour-' + CSS.escape(chapter.id) + '"]');
      if (!claimed) unclaimedFiles.push('map:' + file.path);
    });
    const [file] = filesOfPending, chapter = window.DeckRelease.pendingChapterOf(content, file.path);
    const opener = document.querySelector('#main [data-read-of="' + CSS.escape(file.path) + '"]').closest('tr').querySelector('[data-open]');
    opener.click(); await settle(900);
    noteFaults('files');
    if (!document.querySelector('#main [aria-busy="true"] .skeleton + a[href="#tour-' + CSS.escape(chapter.id) + '"]')) unclaimedFiles.push('files:' + file.path);
  }
  const awaitingChecks = (content.findings || []).map(finding => [finding, window.DeckRelease.awaitingCheck(content, finding)]).filter(([, chapter]) => chapter);
  const uncheckedUnsaid = [];
  if (awaitingChecks.length) {
    location.hash = 'findings'; await settle(900);
    noteFaults('findings');
    awaitingChecks.forEach(([finding, chapter]) => {
      const said = document.querySelector('#f-' + CSS.escape(finding.id) + ' [data-awaits-check="' + CSS.escape(chapter.id) + '"]');
      if (!(said && said.closest('[aria-busy="true"]') && said.querySelector('a[href="#tour-' + CSS.escape(chapter.id) + '"]'))) uncheckedUnsaid.push(finding.id);
      expectSkeleton('finding', chapter, said && said.closest('[aria-busy="true"]'));
    });
  }
  const evidence = window.PassageEvidence.index(content);
  const decisions = [...((content.design || {}).decisions || []), ...(content.chapters || []).flatMap(chapter => chapter.decisions || [])];
  const awaiting = decisions.filter(d => d.id && window.DeckRelease.awaitingChapter(content, d, evidence.shownAt(d.id)));
  location.hash = 'decisions'; await settle(700);
  noteFaults('decisions');
  const unsaid = awaiting.filter(d => {
    const card = document.getElementById('dec-' + d.id);
    const chapter = window.DeckRelease.awaitingChapter(content, d, []);
    const said = card && card.querySelector('[data-awaits="' + CSS.escape(chapter.id) + '"]');
    expectSkeleton('decision', chapter, said && said.closest('[aria-busy="true"]'));
    return !(said && said.querySelector('a[href="#tour-' + CSS.escape(chapter.id) + '"]'));
  }).map(d => d.id);
  return { pending: pending.map(chapter => chapter.id), unrailed, untoured, placeholderless, unnamedInOverview, progressUnmarked, unclaimedFiles, awaitingChecks: awaitingChecks.map(([finding]) => finding.id), uncheckedUnsaid, awaiting: awaiting.map(d => d.id), unsaid, unskeletoned, ...faults };
})()`;

const OVERVIEW_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  const chapter = api.content.chapters[0], finding = api.content.findings[0];
  if (!chapter || !finding) return { skipped: 'no chapter and finding to give verdicts' };
  const counted = label => {
    const where = [...document.querySelectorAll('#main .eyebrow')].find(e => e.textContent === 'Where you are');
    const row = where && [...where.parentElement.querySelectorAll('tr')].find(tr => tr.cells[0].textContent === label);
    return row ? row.cells[1].textContent.trim() : null;
  };
  const signOff = () => {
    const link = [...document.querySelectorAll('#main tr a[href="#tour-' + CSS.escape(chapter.id) + '"]')].pop();
    return link ? link.closest('tr').lastElementChild.textContent.trim() : null;
  };
  const shown = () => ({ chapters: counted('Chapters signed off'), findings: counted('Findings triaged'), signOff: signOff() });
  const give = (target, kind, status) => store.put(target, kind, { status }, {});
  location.hash = 'overview'; await settle(700);
  const before = shown();
  give('chapter:' + chapter.id, 'chapter', 'understood');
  give('finding:' + finding.id, 'finding', 'fix-now');
  await settle();
  const given = shown();
  give('chapter:' + chapter.id, 'chapter', '');
  give('finding:' + finding.id, 'finding', '');
  await settle();
  const takenBack = shown();
  const plusOne = text => text && text.replace(/^\\d+/, n => String(+n + 1));
  return {
    before, given, takenBack,
    chaptersRecounted: given.chapters === plusOne(before.chapters),
    findingsRecounted: given.findings === plusOne(before.findings),
    signOffShown: given.signOff === 'Signed off',
    takenBackRecounted: JSON.stringify(takenBack) === JSON.stringify(before),
  };
})()`;

const SAVING_PROBE = `(async () => {
  const store = window.ExplorePR.api.store;
  const settle = (ms = 300) => new Promise(r => setTimeout(r, ms));
  const refusal = code => Object.assign(new Error(code), { code });
  const saved = new Map();
  let flakyRefusals = 2;
  const fakeDb = { collection: () => ({ doc: id => ({ set: async doc => {
    if (doc.target === 'notes:probe-refused') throw refusal('invalid_argument');
    if (doc.target === 'notes:probe-flaky' && flakyRefusals-- > 0) throw refusal('unavailable');
    saved.set(id, doc);
  } }) }) };
  const before = { mode: store.mode, db: store.db, canWrite: store.canWrite };
  const savedTarget = target => [...saved.values()].some(doc => doc.target === target);
  const banner = () => (document.querySelector('#store-banner') || {}).textContent || '';
  location.hash = 'overview'; await settle();
  Object.assign(store, { mode: 'db', db: fakeDb });
  store.put('notes:probe-refused', 'notes', { note: 'refused' }, {}); await settle();
  const stillWritable = store.canWrite === true;
  const refusalAnnounced = /could not be saved/i.test(banner());
  store.put('notes:probe-after', 'notes', { note: 'after' }, {}); await settle();
  const laterWritesSaved = savedTarget('notes:probe-after');
  store.put('notes:probe-flaky', 'notes', { note: 'flaky' }, {}); await settle(150);
  const waitingAnnounced = /waiting to be saved/i.test(banner());
  await settle(2500);
  const retriedUntilSaved = savedTarget('notes:probe-flaky');
  const waitingCleared = !/waiting to be saved/i.test(banner());
  const longTarget = 'lines:' + 'deep/'.repeat(60) + 'file.rs';
  store.put(longTarget, 'lines', { lines: [], status: '' }, {}); await settle();
  const longEntry = [...saved].find(([, doc]) => doc.target === longTarget);
  const longIdFits = !!longEntry && longEntry[0].length <= 200;
  for (const target of ['notes:probe-refused', 'notes:probe-after', 'notes:probe-flaky', longTarget]) {
    store.docs.delete(target); store.pending.delete(target); if (store.setAside) store.setAside.delete(target);
  }
  Object.assign(store, before);
  location.hash = 'notes'; await settle(); location.hash = 'overview'; await settle();
  return { stillWritable, refusalAnnounced, laterWritesSaved, waitingAnnounced, retriedUntilSaved, waitingCleared, longIdFits };
})()`;

const ASK_PROBE = `(async () => {
  const explorer = window.ExplorePR, api = explorer.api, asks = explorer.asks;
  if (!asks || !window.Asking) return { askingMissing: true };
  const chapter = (api.content.chapters || []).find(each => (each.passages || []).length);
  if (!chapter) return { skipped: 'no chapter with a passage' };
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  const go = async route => { location.hash = route; await settle(800); };
  const threadOf = target => document.querySelector('#main [data-ask-thread="' + CSS.escape(target) + '"]');
  const questionsUnder = target => [...((threadOf(target) || document.createElement('div')).querySelectorAll('[data-ask-question]'))].map(each => each.textContent);
  const askAt = async (target, text) => {
    const thread = threadOf(target);
    if (!thread) return false;
    thread.querySelector('[data-ask-open]').click();
    thread.querySelector('[data-ask-draft]').value = text;
    thread.querySelector('[data-ask-send]').click();
    await settle();
    return true;
  };
  const offersAsk = async (route, card) => {
    if (!explorer.routes().includes(route)) return null;
    await go(route);
    const cards = [...document.querySelectorAll('#main ' + card)];
    return cards.length ? cards.every(each => !!each.querySelector('[data-ask-thread] [data-ask-open]')) : null;
  };
  const cardsOfferAsk = async () => ({ decision: await offersAsk('decisions', 'article.decision'), finding: await offersAsk('findings', 'article.finding[id^="f-"]') });
  const routeOf = target => {
    const [kind, id] = [target.slice(0, target.indexOf(':')), target.slice(target.indexOf(':') + 1)];
    if (kind === 'passage') { const owner = (api.content.chapters || []).find(each => (each.passages || []).some(one => one.id === id)); return owner && 'tour-' + owner.id; }
    return { design: 'decisions', finding: 'findings', chapter: 'tour-' + id }[kind] || null;
  };
  const passage = 'passage:' + chapter.passages[0].id, question = 'Smoke: why does this passage exist?';
  const writes = {};
  const fakeDb = { collection: name => ({
    onSnapshot(next) { setTimeout(() => next({ metadata: { fromCache: false }, docs: [] }), 50); return () => {}; },
    doc: id => ({ set: async body => { (writes[name] = writes[name] || []).push({ id, body: JSON.parse(JSON.stringify(body)) }); } }),
  }) };
  const localKey = api.store.key + ':asks';
  const keptLocally = localStorage.getItem(localKey);
  try {
    await asks.start(fakeDb, { isOwner: async () => true }); await settle(200);
    await go('tour-' + chapter.id);
    const asked = await askAt(passage, question);
    const dbWritten = (writes.asks || []).some(write => write.body.target === passage && write.body.question === question);
    const neverReviews = !writes.reviews;
    const shownAtOnce = questionsUnder(passage).includes(question);
    const askedItem = [...((threadOf(passage) || document.createElement('div')).querySelectorAll('[data-ask-id]'))].find(item => item.querySelector('[data-ask-question]').textContent === question);
    const awaitingAnswer = askedItem && askedItem.querySelector('[data-answer-awaited][aria-busy="true"]');
    const answerStoodIn = !!awaitingAnswer && !!awaitingAnswer.querySelector('.skeleton[aria-hidden="true"]') && /waiting for an answer/i.test(awaitingAnswer.textContent);
    const answer = (api.content.answers || []).find(each => routeOf(each.target) && !each.folded);
    let keepSet = null;
    if (answer) {
      asks.save({ id: answer.ask, target: answer.target, label: 'Smoke', where: null, question: answer.question, askedAt: answer.answeredAt, head: '', keep: false, withdrawn: false });
      await go(routeOf(answer.target));
      const keep = document.querySelector('#main [data-ask-id="' + CSS.escape(answer.ask) + '"] [data-ask-keep]');
      if (keep) { keep.click(); await settle(); }
      const written = (writes.asks || []).filter(write => write.body.id === answer.ask).pop();
      keepSet = !!keep && !!written && written.body.keep === true;
    }
    const inDb = await cardsOfferAsk();

    localStorage.removeItem(localKey);
    await asks.start(null, null);
    const markup = '<img src=x onerror=alert(1)>';
    await go('tour-' + chapter.id);
    await askAt(passage, markup);
    const storedLocally = (JSON.parse(localStorage.getItem(localKey) || '[]')).some(ask => ask.target === passage && ask.question === markup);
    const thread = threadOf(passage);
    const shownAsText = questionsUnder(passage).includes(markup) && !!thread && !thread.querySelector('[data-ask-list] img');
    await go('notes');
    const section = document.querySelector('#questions-for-claude');
    const inNotes = !!section && !section.hidden && section.textContent.includes(markup) && !section.querySelector('img')
      && document.querySelector('#notes-md').value.includes('## Questions for Claude');
    let copiedAsks = [];
    try { copiedAsks = JSON.parse(document.querySelector('#records-json').value).asks || []; } catch (e) { copiedAsks = []; }
    const inRecords = copiedAsks.some(entry => entry.data && entry.data.target === passage && entry.data.question === markup);
    const inLocal = await cardsOfferAsk();
    return {
      passage, asked, dbWritten, neverReviews, shownAtOnce, answerStoodIn, keepSet, storedLocally, shownAsText, inNotes, inRecords,
      decisionOffersAsk: [inDb.decision, inLocal.decision].includes(false) ? false : inDb.decision && inLocal.decision,
      findingOffersAsk: [inDb.finding, inLocal.finding].includes(false) ? false : inDb.finding && inLocal.finding,
    };
  } finally {
    if (keptLocally === null) localStorage.removeItem(localKey); else localStorage.setItem(localKey, keptLocally);
    sessionStorage.removeItem(api.store.key + ':drafts');
    await asks.start(null, null);
  }
})()`;

const ACTIVITY_PROBE = `(async () => {
  const explorer = window.ExplorePR, activity = explorer.activity, store = explorer.api.store;
  if (!activity || !window.ReviewActivity) return { activityMissing: true };
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  const pastTheMinimum = () => settle(window.ReviewActivity.MIN_SPAN_MS + 700);
  const refusal = code => Object.assign(new Error(code), { code });
  const fakeDb = refused => {
    const writes = {};
    const collection = name => ({
      doc: id => ({ set: async body => {
        if (refused && name === 'activity') { (writes.refused = writes.refused || []).push(id); throw refusal(refused); }
        (writes[name] = writes[name] || []).push({ id, body: JSON.parse(JSON.stringify(body)) });
      } }),
      limit: () => ({ get: async () => ({ docs: [] }) }),
      get: async () => ({ docs: [] }),
    });
    return { writes, collection };
  };
  const person = owner => ({ isOwner: async () => owner });
  const leave = async () => { window.dispatchEvent(new PageTransitionEvent('pagehide')); await settle(); };
  const go = async route => { location.hash = route; await settle(700); };
  const itemsWritten = db => (db.writes.activity || []).flatMap(write => write.body.spans.map(span => span.item));
  const bannerNow = () => { const el = document.querySelector('#store-banner'); return el ? el.hidden + '|' + el.textContent : ''; };
  const standalone = activity.mode === 'local';
  try {
    await go('map');
    await pastTheMinimum();
    await leave();
    let kept = [];
    try { kept = JSON.parse(localStorage.getItem(activity.key()) || '[]'); } catch (e) { kept = []; }
    const keptLocally = standalone && kept.some(visit => (visit.spans || []).some(span => span.route === 'map'));

    const owned = fakeDb();
    await go('files');
    await activity.start(owned, person(true));
    const current = (document.querySelector('#nav-tree .nav-file[aria-current="true"]') || {}).dataset?.file;
    const row = [...document.querySelectorAll('#nav-tree .nav-file[data-file]')].find(each => each.dataset.file !== current);
    if (row) row.click();
    await pastTheMinimum();
    let peeked = null;
    for (const route of ['design', ...explorer.api.content.chapters.map(c => 'tour-' + c.id)]) {
      if (!explorer.routes().includes(route) && !route.startsWith('tour-')) continue;
      await go(route);
      const link = document.querySelector('#main a[data-peek^="decision:"]');
      if (!link) continue;
      link.click();
      peeked = 'design:' + link.dataset.peek.slice('decision:'.length);
      await pastTheMinimum();
      break;
    }
    const chapter = explorer.api.content.chapters[0];
    let passage = null;
    if (chapter) {
      await go('tour-' + chapter.id);
      const [shown] = [...document.querySelectorAll('#main [data-passage]')]
        .sort((a, b) => b.getBoundingClientRect().height - a.getBoundingClientRect().height);
      if (shown) {
        shown.scrollIntoView({ block: 'start' });
        passage = 'passage:' + shown.dataset.passage;
        await pastTheMinimum();
      }
    }
    let composed = null;
    const askOpen = passage && document.querySelector('#main [data-ask-thread="' + CSS.escape(passage) + '"] [data-ask-open]:not([hidden])');
    if (askOpen && explorer.asks.canAsk) {
      askOpen.click();
      composed = 'ask:' + passage;
      await pastTheMinimum();
      askOpen.closest('[data-ask-thread]').querySelector('[data-ask-cancel]').click();
    }
    await leave();
    const ownerWritten = itemsWritten(owned).length > 0;
    const onlyActivity = !owned.writes.reviews;
    const fileNoted = !!row && itemsWritten(owned).includes('file:' + row.dataset.file);
    const peekNoted = peeked === null ? null : itemsWritten(owned).includes(peeked);
    const passageNoted = passage === null ? null : itemsWritten(owned).includes(passage);
    const askNoted = composed === null ? null : itemsWritten(owned).includes(composed);

    const viewed = fakeDb();
    await activity.start(viewed, person(false));
    await go('map');
    await pastTheMinimum();
    await leave();
    const viewerWritesNothing = Object.keys(viewed.writes).length === 0;

    const refusing = fakeDb('quota_exceeded');
    await go('overview');
    const bannerBefore = bannerNow();
    await activity.start(refusing, person(true));
    await pastTheMinimum();
    await leave();
    await go('map');
    await pastTheMinimum();
    await leave();
    const refusalStops = (refusing.writes.refused || []).length === 1 && activity.mode === 'off';
    await go('overview');
    const bannerUnchanged = bannerNow() === bannerBefore;
    const before = { mode: store.mode, db: store.db };
    Object.assign(store, { mode: 'db', db: refusing });
    store.put('notes:probe-activity', 'notes', { note: 'after a refused activity write' }, {}); await settle();
    const reviewsStillSave = (refusing.writes.reviews || []).some(write => write.body.target === 'notes:probe-activity');
    Object.assign(store, before);
    store.docs.delete('notes:probe-activity'); store.pending.delete('notes:probe-activity');
    return { standalone, keptLocally, ownerWritten, onlyActivity, fileNoted, peekNoted, passageNoted, askNoted, viewerWritesNothing, refusalStops, bannerUnchanged, reviewsStillSave };
  } finally {
    await activity.start(null, null);
    await go('overview');
  }
})()`;

const MAP_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  if (!window.ExplorePR.routes().includes('map')) return { skipped: 'no attention map' };
  location.hash = 'map'; await settle(700);
  const unread = api.content.files.filter(f => { const cov = api.coverageOf(f.path); return cov && cov.changed >= 4 && !cov.read; })
    .sort((a, b) => (b.add + b.del) - (a.add + a.del));
  const file = unread.find(f => document.querySelector('.tm-tile[data-open="' + CSS.escape(f.path) + '"]'));
  if (!file) return { skipped: 'no unread file drawn on the map' };
  const tile = () => document.querySelector('.tm-tile[data-open="' + CSS.escape(file.path) + '"]');
  const readCell = () => document.querySelector('[data-read-of="' + CSS.escape(file.path) + '"]');
  const hoursLeft = () => api.pace().hoursLeft;
  const hoursBefore = hoursLeft();
  api.store.put('file:' + file.path, 'file', { status: 'ok' }, {}); await settle();
  const readTileShown = !!tile() && tile().classList.contains('read') && tile().dataset.readShare === '100';
  const readRowShown = !!readCell() && readCell().textContent.includes('100%');
  const hoursAfter = hoursLeft();
  const hoursFall = hoursBefore > 0 ? hoursAfter < hoursBefore : null;
  api.store.put('file:' + file.path, 'file', { status: '' }, {}); await settle();
  const changed = window.ReviewCoverage.changedLinesOf(api.diff[file.path]);
  const half = changed.slice(0, Math.floor(changed.length / 2)).map(line => line.side + ':' + line.line);
  api.store.put('lines:' + file.path, 'lines', { lines: half, status: 'marked' }, {}); await settle();
  const share = Number(tile() && tile().dataset.readShare);
  const partTileShown = share > 0 && share < 100 && !tile().classList.contains('read');
  api.store.put('lines:' + file.path, 'lines', { lines: [], status: '' }, {}); await settle();
  return { file: file.path, readTileShown, readRowShown, hoursBefore, hoursAfter, hoursFall, partTileShown };
})()`;

const PACE_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, coverage = window.ReviewCoverage;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  if (typeof api.pace !== 'function') return { paceMissing: true };
  const fileOf = Object.fromEntries(api.content.files.map(f => [f.path, f]));
  const linesOf = c => coverage.claimedLines(c, api.diff[c.path]).flatMap(span => {
    const [side, range] = span.split(':'), [first, last = first] = range.split('-').map(Number);
    return Array.from({ length: last - first + 1 }, (_, i) => side + ':' + (first + i));
  });
  const passageClaims = coverage.readingClaimsIn(api.content)
    .filter(c => c.by.target.startsWith('passage:') && !c.by.confirms && fileOf[c.path] && api.diff[c.path])
    .map(c => ({ ...c, lines: linesOf(c) }))
    .filter(c => c.lines.length > 0 && c.lines.length < 400);
  const overlaps = (a, b) => a.path === b.path && a.lines.some(line => b.lines.includes(line));
  const threeIn = layer => passageClaims.filter(c => fileOf[c.path].layer === layer)
    .sort((a, b) => b.lines.length - a.lines.length)
    .reduce((chosen, c) => (chosen.length < 3 && !chosen.some(other => overlaps(other, c)) ? [...chosen, c] : chosen), []);
  const lineCount = claims => claims.reduce((n, c) => n + c.lines.length, 0);
  const layer = [...new Set(passageClaims.map(c => fileOf[c.path].layer))]
    .find(id => threeIn(id).length === 3 && lineCount(threeIn(id)) >= 120);
  if (!layer) return { skipped: 'no layer with three passages of at least 120 lines between them' };
  const passages = threeIn(layer), passagePaths = new Set(passages.map(c => c.path));
  const bulkFiles = api.content.files.filter(f => !passagePaths.has(f.path) && api.diff[f.path] && f.add + f.del > 0).slice(0, 2);
  if (bulkFiles.length < 2) return { skipped: 'no two files apart from the passages' };
  const minutesAgo = minutes => new Date(Date.now() - minutes * 60000).toISOString();
  const injected = [
    ...bulkFiles.map(f => ({ target: 'file:' + f.path, kind: 'file', status: 'ok', note: '',
      claimed: coverage.claimedLines({ path: f.path, whole: true }, api.diff[f.path]), updatedAt: minutesAgo(50) })),
    ...passages.map((c, i) => ({ target: c.by.target, kind: 'passage', status: 'ok', note: '', where: c.path + ':' + c.lines[0].split(':')[1],
      claimed: coverage.claimedLines(c, api.diff[c.path]), updatedAt: minutesAgo(40 - 20 * i) })),
  ];
  const snapshot = new Map(store.docs);
  const restore = async () => { store.docs = snapshot; store.version++; api.rerender(); await settle(); };
  try {
    store.docs = new Map(injected.map(record => [record.target, record]));
    store.version++;
    location.hash = 'overview'; await settle(700);
    api.rerender(); await settle();
    const paceRow = document.querySelector('[data-pace-of="' + CSS.escape(layer) + '"]');
    const paceShown = !!paceRow && /[0-9] lines an hour/.test(paceRow.textContent);
    const bulkNamed = /confirmed in bulk/.test((document.querySelector('[data-confirmed]') || {}).textContent || '');
    const timeLeft = (document.querySelector('[data-time-left]') || {}).textContent;
    const timeLeftIsANumber = timeLeft !== undefined && timeLeft.trim() !== '' && Number.isFinite(Number(timeLeft));
    const hoursLeft = api.pace().hoursLeft;
    const filesMeter = [...document.querySelectorAll('#meters .meter')].find(m => (m.title || '').startsWith('Files:'));
    const meterNamesTimeLeft = !!filesMeter && filesMeter.title.endsWith('; about ' + hoursLeft.toFixed(1) + ' h left at your pace');
    let mapAgrees = null;
    if (window.ExplorePR.routes().includes('map')) {
      location.hash = 'map'; await settle(700);
      mapAgrees = (document.querySelector('[data-hours-left]') || {}).textContent === hoursLeft.toFixed(1);
    }
    location.hash = 'notes'; await settle(700);
    let copied = null;
    try { copied = JSON.parse(document.getElementById('records-json').value).reviews; } catch (e) { copied = null; }
    const recordsCopied = Array.isArray(copied) && injected.every(record => copied.some(entry => entry.data && entry.data.target === record.target && entry.data.updatedAt === record.updatedAt));
    return { layer, paceShown, bulkNamed, timeLeftIsANumber, mapAgrees, meterNamesTimeLeft, recordsCopied };
  } finally {
    await restore();
    location.hash = 'overview'; await settle();
  }
})()`;

const PATH_TIMES_PROBE = `(async () => {
  const api = window.ExplorePR.api, store = api.store, pace = window.ReviewPace;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  const paths = api.content.overview.paths || [];
  if (!paths.length) return { skipped: 'no ways through' };
  const chips = () => [...document.querySelectorAll('[data-path-time]')].map(chip => chip.textContent);
  const LINES_PER_HOUR = 2400, LINES_A_MARK = 200;
  const saving = (size, layer) => (size.lines || []).filter(each => each.layer === layer)
    .reduce((minutes, each) => minutes + 60 * each.n * (1 / (pace.PLANNING_RATES[each.risk] || pace.PLANNING_RATES.skim) - 1 / LINES_PER_HOUR), 0);
  const candidates = paths.flatMap((p, i) => (p.size ? (p.size.lines || []).map(each => ({ i, layer: each.layer, saves: saving(p.size, each.layer) })) : []))
    .filter(each => api.content.files.some(f => f.layer === each.layer))
    .sort((a, b) => b.saves - a.saves);
  const chosen = candidates[0];
  location.hash = 'overview'; await settle(700);
  const before = chips();
  const everyPathTimed = before.length === paths.length && before.every(text => /^about \\d/.test(text));
  if (!chosen || chosen.saves < 2) return { everyPathTimed, skipped: 'no path whose code a faster pace would shorten' };
  const file = api.content.files.find(f => f.layer === chosen.layer);
  const minutesAgo = minutes => new Date(Date.now() - minutes * 60000).toISOString();
  const minutesAMark = 60 * LINES_A_MARK / LINES_PER_HOUR;
  const marks = [0, 1, 2, 3].map(n => ({ target: 'lines:' + file.path, kind: 'lines', status: 'ok', note: '',
    lines: ['new:' + (n * LINES_A_MARK + 1) + '-' + ((n + 1) * LINES_A_MARK)], updatedAt: minutesAgo((3 - n) * minutesAMark) }));
  const snapshot = new Map(store.docs);
  try {
    store.docs = new Map(marks.map((record, n) => [record.target + '#' + n, record]));
    store.version++;
    api.rerender(); await settle();
    const after = chips();
    const measured = api.pace().pace[chosen.layer];
    const expected = pace.pathTimeText(pace.pathMinutes(paths[chosen.i].size, api.pace().pace));
    return {
      everyPathTimed: everyPathTimed && after.every(text => /^about \\d/.test(text)),
      layer: chosen.layer, measured, before: before[chosen.i], after: after[chosen.i],
      shortened: after[chosen.i] === expected && after[chosen.i] !== before[chosen.i]
        && pace.pathMinutes(paths[chosen.i].size, api.pace().pace) < pace.pathMinutes(paths[chosen.i].size, {}),
    };
  } finally {
    store.docs = snapshot; store.version++; api.rerender(); await settle();
  }
})()`;

const COMMIT_PROGRESS_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 30 && !Object.keys(api.commits || {}).length; i++) await settle();
  const commits = Object.values(api.commits || {});
  if (!commits.length) return { skipped: 'no commits' };
  const counted = commit => window.ReviewCoverage.commitLines(commit).filter(row => row.counted).length;
  const row = sha => document.querySelector('#nav-tree [data-toggle-node="commit:' + sha + '"]');
  const looksDone = sha => {
    const [read, changed] = (row(sha).querySelector('[data-folder-count-of]').textContent.replace(/,/g, '').match(/^(\\d+)\\/(\\d+)$/) || []).slice(1).map(Number);
    return { counts: read === changed && changed > 0, fills: row(sha).querySelector('[data-folder-of] i').style.width === '100%' };
  };
  location.hash = 'commits'; await settle(700);
  const readThrough = commits.find(c => !c.merge && counted(c) > 0 && c.files.length <= 3 && c.files.every(file => api.diff[file.headPath]));
  let readThroughFilesLooksDone = null;
  if (readThrough) {
    const paths = readThrough.files.map(file => file.headPath);
    paths.forEach(path => api.store.put('file:' + path, 'file', { status: 'ok' }, {})); await settle();
    const done = looksDone(readThrough.sha);
    readThroughFilesLooksDone = done.counts && done.fills;
    paths.forEach(path => api.store.put('file:' + path, 'file', { status: '' }, {})); await settle();
  }
  const nothingCounted = commits.filter(c => c.merge || !counted(c)).filter(c => row(c.sha));
  const nothingCountedLooksDone = nothingCounted.filter(c => !looksDone(c.sha).fills).map(c => c.sha.slice(0, 8));
  return { readThrough: readThrough && readThrough.sha, readThroughFilesLooksDone, nothingCounted: nothingCounted.length, nothingCountedLooksUndone: nothingCountedLooksDone };
})()`;

const COMMIT_NAVIGATOR_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(r => setTimeout(r, ms));
  const press = key => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }));
  if ((api.content.commits || []).length < 2) return { skipped: 'fewer than two commits' };
  const reviewable = api.content.commits.filter(c => !c.merge && (api.commits[c.sha] || {}).files?.length);
  const pair = reviewable.findIndex((c, i) => reviewable[i + 1] && api.commits[c.sha].files.length > 1);
  if (pair < 0) return { skipped: 'no commit with two files before another' };
  const first = reviewable[pair], second = reviewable[pair + 1];
  api.openCommit(first.sha); await settle(700);
  const expanded = [...document.querySelectorAll('#nav-tree .nav-commit[aria-expanded="true"]')].map(row => row.dataset.commit);
  const onlySelectedOpen = expanded.length === 1 && expanded[0] === first.sha;
  const order = api.navigator.order();
  const lastOfFirst = order.filter(key => key.startsWith(first.sha + ':')).pop();
  const firstOfSecond = order.find(key => key.startsWith(second.sha + ':'));
  api.openCommit(first.sha, lastOfFirst.slice(first.sha.length + 1)); await settle();
  press('j'); await settle();
  const crossesCommits = api.navigator.current() === firstOfSecond;
  const commit = api.commits[first.sha];
  const counted = file => window.ReviewCoverage.commitLines({ ...commit, files: [file] }).filter(row => row.counted && api.diff[row.path]);
  const [marked, other] = commit.files.filter(file => counted(file).length);
  let verdictScoped = null;
  if (marked && other) {
    const path = marked.headPath || marked.path, otherPath = other.headPath || other.path;
    const otherBefore = (api.coverageOf(otherPath) || {}).read;
    const before = (api.coverageOf(path) || {}).read;
    api.openCommit(first.sha, path); await settle();
    press('r'); await settle();
    verdictScoped = api.store.get('commitfile:' + first.sha + ':' + path).status === 'ok'
      && api.coverageOf(path).read > before && (otherPath === path || api.coverageOf(otherPath).read === otherBefore);
    api.store.put('commitfile:' + first.sha + ':' + path, 'commitfile', { status: '' }, {}); await settle();
  }
  api.openCommit(first.sha); await settle();
  const commitRow = sha => document.querySelector('#nav-tree .nav-commit[data-commit="' + sha + '"]');
  commitRow(second.sha).querySelector('.chev').click(); await settle();
  const chevronOpensWithoutSelecting = commitRow(second.sha).getAttribute('aria-expanded') === 'true'
    && commitRow(first.sha).getAttribute('aria-expanded') === 'true' && commitRow(first.sha).getAttribute('aria-current') === 'true';
  commitRow(second.sha).querySelector('.chev').click(); await settle();
  document.querySelector('[data-commit-pane="whole"]').click(); await settle();
  const wholeShowsAll = document.querySelectorAll('#commit-code > .code').length === commit.files.length;
  document.querySelector('[data-commit-pane="one"]').click(); await settle();
  const oneShowsOne = document.querySelectorAll('#commit-code > .code').length === 1;
  const longest = Object.entries(api.diff).map(([path, f]) => [path, Math.max(0, ...(f.hunks || []).flatMap(h => h.l.map(l => l.length)))]).sort((a, b) => b[1] - a[1])[0];
  let longLinesCut = null;
  if (longest && longest[1] > 2000) {
    api.openFile(longest[0], null, 'new'); await settle(700);
    longLinesCut = [...document.querySelectorAll('#file-code td.src')].every(td => td.textContent.length <= 2100) && !!document.querySelector('#file-code td.src .cut');
  }
  return { commit: first.sha, onlySelectedOpen, crossesCommits, verdictScoped, chevronOpensWithoutSelecting, wholeShowsAll, oneShowsOne, longLinesCut };
})()`;

const TOUCH_PROBE = `(async () => {
  location.hash = 'files'; await new Promise(r => setTimeout(r, 500));
  const picks = [...document.querySelectorAll('#nav-tree .pick')];
  return { hoverNone: matchMedia('(hover: none)').matches, mobile: matchMedia('(pointer: coarse)').matches, picks: picks.length, picksShown: picks.length > 0 && picks.every(box => getComputedStyle(box).visibility === 'visible') };
})()`;

const CONTEXT_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  if (!api.symbols || !api.symbols().files.length) return { skipped: 'no file the symbol index reads' };
  if (!(api.content.chapters || []).some(chapter => (chapter.passages || []).length)) return { skipped: 'no passage arrived yet' };
  const sideKey = passage => (passage.side === 'old' ? 'o' : 'n');
  const shownLines = (frame, key) => new Set([...frame.querySelectorAll('tr[data-' + key + ']')].map(row => Number(row.dataset[key])).filter(Boolean));
  const blockOf = passage => window.SymbolIndex.enclosing(api.symbols(), passage.file, passage.side || 'new', passage.start, passage.end);
  const lines = block => Array.from({ length: block.end - block.line + 1 }, (_, k) => block.line + k);
  const frameOn = (file, id) => [...document.querySelectorAll('#main .frame')].find(frame => frame.dataset.frameFile === file && frame.querySelector('[data-passage="' + id + '"]'));
  const namedIn = each => new Set([...each.querySelectorAll('.segment tr.add a.sym, .segment tr.del a.sym')].map(link => link.dataset.peek));
  const peeksTo = async link => {
    link.click(); await settle();
    const peek = document.querySelector('.peek'), peeked = !!peek && peek.dataset.peekOf === link.dataset.peek;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
    return peeked;
  };
  const inAllFiles = async () => {
    const files = { offered: false, wholeFileOffered: false };
    const fileFrame = () => document.querySelector('#file-code .frame[data-view="files"]');
    const openIt = async path => { api.openFile(path, null, 'new'); await settle(); return fileFrame(); };
    const passagesDrawn = frame => [...frame.querySelectorAll('.segment[data-passage]')].map(each => each.dataset.passage).join(' ');
    let offerHere = null, wholeFileIn = null, namedFileIn = null;
    location.hash = 'files'; await settle();
    for (const file of api.content.files) {
      const drawn = await openIt(file.path);
      if (!drawn) continue;
      if (!wholeFileIn && drawn.querySelector('[data-extra="whole-file"] button')) wholeFileIn = file.path;
      if (!namedFileIn && namedIn(drawn).size) namedFileIn = file.path;
      for (const segment of drawn.querySelectorAll('.segment[data-passage]')) {
        const each = api.passages().find(p => p.id === segment.dataset.passage), leg = window.ReadingFrames.legOn(each, file.path) || each, around = blockOf(leg);
        if (!around || !segment.querySelector('[data-extra="enclosing"] button')) continue;
        if (lines(around).every(line => shownLines(drawn, sideKey(leg)).has(line))) files.absentWhenShown = false;
        offerHere = offerHere || { passage: leg, block: around };
      }
    }
    if (offerHere) {
      const { passage, block } = offerHere, key = sideKey(passage), frame = await openIt(passage.file);
      const button = frame.querySelector('[data-passage="' + passage.id + '"] [data-extra="enclosing"] button');
      Object.assign(files, { offered: true, passage: passage.id, label: button.textContent });
      const before = shownLines(frame, key);
      button.click(); await settle();
      const after = shownLines(frame, key);
      files.blockShown = lines(block).every(line => after.has(line));
      files.nothingElseUnfolds = [...after].every(line => before.has(line) || (line >= block.line && line <= block.end));
      const blockRows = [...frame.querySelectorAll('tr[data-' + key + ']')].filter(row => Number(row.dataset[key]) >= block.line && Number(row.dataset[key]) <= block.end);
      files.outlined = blockRows.length > 0 && blockRows.every(row => row.classList.contains('enclosing-outline'));
    }
    if (wholeFileIn) {
      const frame = await openIt(wholeFileIn), folds = frame.querySelectorAll('tr.gap').length, drawn = passagesDrawn(frame);
      const whole = frame.querySelector('[data-extra="whole-file"] button');
      files.wholeFileOffered = true;
      whole.click(); await settle();
      files.wholeFileUnfolds = !frame.querySelector('tr.gap') && /Fold to passages/.test(whole.textContent);
      files.keepsMarkRuns = !api.store.canWrite || !frame.querySelector('tr.unread[data-lk]') || !!frame.querySelector('[data-mark-run]');
      whole.click(); await settle();
      const refolded = fileFrame();
      files.foldsBack = !!refolded && refolded.querySelectorAll('tr.gap').length === folds && passagesDrawn(refolded) === drawn
        && /Whole file/.test(refolded.querySelector('[data-extra="whole-file"] button').textContent);
    }
    if (!namedFileIn) return files;
    const frame = await openIt(namedFileIn), named = namedIn(frame), list = frame.querySelector('[data-extra="definitions"] details');
    const listed = list ? [...list.querySelectorAll('a[data-peek^="symbol:"]')] : [];
    files.namesListed = listed.length === named.size && listed.every(link => named.has(link.dataset.peek));
    if (list) { list.open = true; await settle(100); files.namePeeks = await peeksTo(listed[0]); }
    files.identifierPeeks = await peeksTo(frame.querySelector('.segment td.src a.sym'));
    return files;
  };
  const result = { offered: false, absentWhenShown: null };
  let offer = null;
  for (const chapter of api.content.chapters) {
    location.hash = 'tour-' + chapter.id; await settle(700);
    for (const segment of document.querySelectorAll('#main .segment[data-passage]')) {
      const passage = api.passages().find(p => p.id === segment.dataset.passage), block = blockOf(passage);
      const offered = segment.querySelector('[data-extra="enclosing"] button');
      if (offered && !offer) offer = { chapter: chapter.id, passage, block };
      if (!offered && block && result.absentWhenShown !== false) {
        const shown = shownLines(segment.closest('.frame'), sideKey(passage));
        if (lines(block).every(line => shown.has(line))) result.absentWhenShown = true;
      }
      if (offered && block) {
        const shown = shownLines(segment.closest('.frame'), sideKey(passage));
        if (lines(block).every(line => shown.has(line))) result.absentWhenShown = false;
      }
    }
  }
  if (api.store.canWrite) {
    for (const chapter of api.content.chapters) {
      location.hash = 'tour-' + chapter.id; await settle(700);
      const holdsChangedLines = button => button.closest('tr.gap').dataset.elsewhere || /changed in no passage/.test(button.textContent);
      const folded = [...document.querySelectorAll('#main .reading .interlude [data-unfold]')].filter(holdsChangedLines);
      if (!folded.length) continue;
      folded.forEach(button => button.click()); await settle();
      result.changedLinesUnfoldedInTour = document.querySelectorAll('#main .reading .interlude tr.unread[data-lk]').length;
      result.tourDrawsNoMarkRun = !document.querySelector('#main .reading [data-mark-run]');
      break;
    }
  }
  result.files = await inAllFiles();
  if (!offer) return result;
  const { passage, block } = offer, key = sideKey(passage);
  location.hash = 'tour-' + offer.chapter; await settle(700);
  let frame = frameOn(passage.file, passage.id);
  const button = frame.querySelector('[data-passage="' + passage.id + '"] [data-extra="enclosing"] button');
  Object.assign(result, { offered: true, passage: passage.id, label: button.textContent, block: [block.kind, block.name, block.line, block.end] });
  const before = shownLines(frame, key);
  button.click(); await settle();
  const after = shownLines(frame, key);
  result.blockShown = lines(block).every(line => after.has(line));
  result.nothingElseUnfolds = [...after].every(line => before.has(line) || (line >= block.line && line <= block.end));
  const blockRows = [...frame.querySelectorAll('tr[data-' + key + ']')].filter(row => Number(row.dataset[key]) >= block.line && Number(row.dataset[key]) <= block.end);
  result.outlined = blockRows.length > 0 && blockRows.every(row => row.classList.contains('enclosing-outline'));
  const top = blockRows[0].getBoundingClientRect().top, bar = document.querySelector('.topbar').getBoundingClientRect().bottom;
  result.scrolledBelowBar = top >= bar - 1 && top < bar + 80;
  if (api.store.canWrite) {
    api.store.put('passage:' + passage.id, 'passage', { status: 'ok' }, {}); await settle();
    const owned = new Set((passage.owns || []).flatMap(span => { const [side, range] = span.split(':'), [first, last = first] = range.split('-').map(Number); return Array.from({ length: last - first + 1 }, (_, k) => side + ':' + (first + k)); }));
    const read = [...frame.querySelectorAll('tr.read[data-lk]')].map(row => row.dataset.lk);
    result.claimsOnlyItsLines = read.length > 0 && read.every(each => owned.has(each));
    api.store.put('passage:' + passage.id, 'passage', { status: '' }, {}); await settle();
  }
  location.hash = 'overview'; await settle();
  location.hash = 'tour-' + offer.chapter; await settle(700);
  frame = frameOn(passage.file, passage.id);
  const folds = frame.querySelectorAll('tr.gap').length;
  const whole = frame.querySelector('[data-extra="whole-file"] button');
  if (whole) {
    whole.click(); await settle();
    result.wholeFileUnfolds = !frame.querySelector('tr.gap') && /Fold to passages/.test(whole.textContent);
    result.wholeFileDrawsNoMarkRun = !frame.querySelector('[data-mark-run]');
    whole.click(); await settle();
    const refolded = frameOn(passage.file, passage.id);
    result.foldsBack = !!refolded && refolded.querySelectorAll('tr.gap').length === folds && /Whole file/.test(refolded.querySelector('[data-extra="whole-file"] button').textContent);
  } else result.wholeFileUnfolds = false;
  for (const chapter of api.content.chapters) {
    location.hash = 'tour-' + chapter.id; await settle(700);
    frame = [...document.querySelectorAll('#main .frame')].find(each => namedIn(each).size);
    if (frame) break;
  }
  if (!frame) return result;
  const named = namedIn(frame);
  const list = frame.querySelector('[data-extra="definitions"] details');
  const listed = list ? [...list.querySelectorAll('a[data-peek^="symbol:"]')] : [];
  result.namesListed = named.size > 0 && listed.length === named.size && listed.every(link => named.has(link.dataset.peek));
  if (list) {
    const summary = list.querySelector('summary');
    summary.focus();
    result.tabReachesNames = document.activeElement === summary && listed.every(link => link.tabIndex >= 0 && link.hasAttribute('href'));
    list.open = true; await settle(100);
    listed[0].click(); await settle();
    const peek = document.querySelector('.peek');
    result.namePeeks = !!peek && peek.dataset.peekOf === listed[0].dataset.peek && !!peek.querySelector('[data-uses]');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  }
  return result;
})()`;

const PINS_PROBE = `(async () => {
  const settle = (ms = 300) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api, content = api.content, store = api.store;
  const chapter = content.chapters.find(each => (each.passages || []).some(passage => passage.part === 'tests'));
  if (!chapter) return { skipped: 'no chapter with a tests part' };
  location.hash = 'tour-' + chapter.id; await settle();
  const expected = window.TestPins.pinMap(chapter, content);
  const map = document.querySelector('#main .reading .pin-map');
  const rows = map ? [...map.querySelectorAll('tr[data-pin]')] : [];
  const opensTestsPart = !!map && !!map.previousElementSibling && map.previousElementSibling.matches('.part-head');
  const listed = rows.length === expected.length && rows.every((row, k) => row.dataset.pin === expected[k].id);
  const takesAVerdict = row => !!window.VerdictMarks.targetOf(row.kind, row.id);
  const marked = listed && rows.every((row, k) => !takesAVerdict(expected[k]) || !!row.querySelector('a[data-peek] .verdict-mark[data-mark-of="' + CSS.escape(window.VerdictMarks.targetOf(expected[k].kind, expected[k].id)) + '"]'));
  const unpinned = expected.filter(row => !row.pinned).map(row => row.id);
  const flagged = rows.filter(row => row.classList.contains('unpinned')).map(row => row.dataset.pin);
  const unpinnedFlagged = JSON.stringify(flagged) === JSON.stringify(unpinned);
  const runs = window.TestPins.pinRuns(chapter.passages).filter(run => run.pin);
  const headingBefore = id => {
    const segment = document.getElementById('passage-' + id);
    const holder = segment && segment.parentElement.matches('.routine-run') && !segment.previousElementSibling ? segment.parentElement : segment;
    return holder && holder.previousElementSibling;
  };
  const headed = runs.every(run => { const heading = headingBefore(run.passages[0]); return !!heading && heading.matches('.pin-heading') && heading.dataset.pin === run.pin; });
  const headings = document.querySelectorAll('#main .pin-heading').length;
  const invariant = expected.find(row => row.kind === 'invariant' && !row.pinned);
  if (!invariant || !map) return { opensTestsPart, listed, marked, unpinnedFlagged, headed, headings, runs: runs.length };
  const target = 'inv:' + invariant.id, kept = store.get(target).status || '';
  const link = map.querySelector('tr[data-pin="' + CSS.escape(invariant.id) + '"] a[data-peek]');
  link.scrollIntoView({ block: 'center' }); await settle();
  link.click(); await settle();
  const button = document.querySelector('.peek:not([hidden]) .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="question"]');
  if (button) { button.click(); await settle(); }
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  location.hash = 'invariants'; await settle();
  const pressed = document.querySelector('#inv-' + CSS.escape(invariant.id) + ' .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="question"]');
  const verdictTravels = !!button && !!pressed && pressed.getAttribute('aria-pressed') === 'true';
  store.put(target, 'invariant', { status: kept }, {}); await settle();
  location.hash = 'tests'; await settle();
  const choose = async value => {
    const select = document.querySelector('#main select[data-filter-of="tests"][data-filter-key="pinned"]');
    if (!select) return false;
    select.value = value; select.dispatchEvent(new Event('change', { bubbles: true })); await settle();
    return true;
  };
  const filtered = await choose('no');
  const shownUnpinned = [...document.querySelectorAll('#main .pin-map tr[data-pin]')].map(row => row.dataset.pin);
  const deckUnpinned = window.TestPins.deckPinMap(content).filter(row => !row.pinned).map(row => row.id);
  const testsViewListsUnpinned = filtered && shownUnpinned.includes(invariant.id) && JSON.stringify(shownUnpinned) === JSON.stringify(deckUnpinned);
  await choose('');
  return { opensTestsPart, listed, marked, unpinnedFlagged, headed, headings, runs: runs.length, invariant: invariant.id, verdictTravels, testsViewListsUnpinned };
})()`;

const HAND_DRAWN_FIGURE_PROBE = `(async () => {
  const settle = () => new Promise(r => setTimeout(r, 700));
  for (const view of ['overview', 'design']) {
    location.hash = view; await settle();
    const svg = document.querySelector('#main .fsvg svg');
    if (!svg || !svg.viewBox.baseVal || !svg.viewBox.baseVal.width) continue;
    const scale = svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
    const shapes = [...svg.querySelectorAll('rect, path, line, polyline, polygon, circle, ellipse')].filter(shape => getComputedStyle(shape).stroke !== 'none');
    if (!shapes.length) continue;
    return { view, scale: Math.round(scale * 10) / 10, strokesKeepTheirWidth: shapes.every(shape => getComputedStyle(shape).vectorEffect === 'non-scaling-stroke') };
  }
  return { skipped: 'no hand-drawn figure with strokes' };
})()`;

const RETURN_MARK_PROBE = `(async () => {
  const settle = (ms = 900) => new Promise(r => setTimeout(r, ms));
  const api = window.ExplorePR.api;
  const chapter = api.content.chapters.find(c => (c.passages || []).some(p => !p.weight || p.weight === 'essential'));
  if (!chapter) return { skipped: 'no essential passage' };
  const passage = chapter.passages.find(p => !p.weight || p.weight === 'essential');
  location.hash = 'tour-' + chapter.id + '/passage-' + passage.id; await settle();
  const segment = () => document.getElementById('passage-' + passage.id);
  const leave = segment() && segment().closest('.frame').querySelector('[data-open]');
  if (!leave) return { skipped: 'no link to a line in the frame of the passage' };
  leave.click(); await settle();
  const leftForFile = location.hash === '#files';
  history.back(); await settle(1500);
  const note = segment().querySelector('.margin-note');
  const edged = element => { const style = getComputedStyle(element); return style.boxShadow !== 'none' || parseFloat(style.borderLeftWidth) > 0; };
  const markedOnReturn = segment().classList.contains('arrived');
  const noteDrawsNoEdge = !edged(note) && getComputedStyle(segment()).outlineStyle === 'none';
  document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
  await settle(100);
  const markClears = !segment().classList.contains('arrived') && !segment().classList.contains('current');
  return { passage: passage.id, leftForFile, markedOnReturn, noteDrawsNoEdge, markClears };
})()`;

const FAMILIES_PROBE = `(async () => {
  const settle = (ms = 500) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api;
  const families = api.content.chapters.flatMap(chapter => (chapter.passages || []).filter(passage => passage.cases).map(passage => ({ chapter, passage })));
  if (!families.length) return { skipped: 'no test passage forms a family' };
  const { chapter, passage } = families.find(each => each.passage.familySummary) || families[0];
  const numbers = ([from, to]) => (from === undefined ? [] : Array.from({ length: to - from + 1 }, (_, k) => from + k));
  const lines = c => numbers([c.line, c.end]);
  const [first, ...later] = passage.cases;
  const result = { passage: passage.id, cases: passage.cases.length, view: passage.familyView || 'none' };
  location.hash = 'tour-' + chapter.id; await settle(700);
  const segment = document.querySelector('#main .segment[data-passage="' + CSS.escape(passage.id) + '"]');
  const code = segment && segment.querySelector(':scope > .code');
  if (!code) return { ...result, drawn: false };
  const rowAt = n => code.querySelector('tr[data-n="' + n + '"]');
  const shown = row => !!row && !row.hidden && row.getBoundingClientRect().height > 0;
  result.fullWidth = segment.classList.contains('family-segment') && code.getBoundingClientRect().width >= 0.95 * segment.getBoundingClientRect().width;
  const outcomes = new Set(Object.values((passage.familySummary || {}).byTest || {}).map(entry => entry.outcome));
  const groups = segment.querySelectorAll('.family-groups .family-group').length, rows = segment.querySelectorAll('.family-scenarios tbody tr').length;
  result.summarised = passage.familyView === 'outcomes' ? groups === outcomes.size && !rows
    : passage.familyView === 'scenarios' ? rows === passage.cases.length && !groups
    : !groups && !rows;
  result.everyCase = segment.querySelectorAll('.family-every li').length === (passage.everyCase || []).length;
  result.firstInFull = lines(first).every(n => shown(rowAt(n)) && !rowAt(n).querySelector('.family-diff'));
  const headOf = k => code.querySelector('tr.case-head#family-' + CSS.escape(passage.id) + '-case-' + k);
  result.laterHeaded = later.every((c, k) => { const head = headOf(k + 1); return !!head && !head.querySelector('.family-says') && head.querySelectorAll('.value-chip').length <= 1; });
  result.differingShown = later.every(c => c.runs.every(run => numbers(run.lines).every(n => (run.kind === 'same' ? !!rowAt(n) && rowAt(n).hidden : shown(rowAt(n)))))
    && numbers(c.head).every(n => !rowAt(n) || rowAt(n).hidden));
  result.firstBeside = later.every((c, k) => c.runs.filter(run => run.kind === 'differs').every(run => numbers(run.first)
    .every(n => !!code.querySelector('tr.was[data-was-of="' + (k + 1) + '"][data-first-n="' + n + '"]'))));
  result.differencesMarked = later.every(c => c.differs.every(([line]) => {
    const row = rowAt(line), source = row && row.querySelector('td.src').textContent;
    const expected = c.differs.filter(([at]) => at === line).map(([, from, to]) => source.slice(from, to)).join('');
    return !!row && [...row.querySelectorAll('.family-diff')].map(mark => mark.textContent).join('') === expected;
  }));
  const values = passage.cases.flatMap(c => c.values || []);
  const unfound = values.filter(value => !value.at.length).length;
  result.valuesChecked = !passage.familySummary || (segment.querySelectorAll('.family-summary .value-chip.unfound').length >= Math.min(1, unfound)
    && segment.querySelectorAll('.family-summary .value-chip[data-family-value]').length > 0);
  const chip = segment.querySelector('.family-summary .value-chip[data-family-value]');
  if (chip) {
    chip.dispatchEvent(new MouseEvent('mouseover', { bubbles: true }));
    const lit = [...code.querySelectorAll('.family-value.lit')];
    const said = chip.querySelector('code').textContent.replace(/\\s+/g, '');
    result.valueLights = lit.length > 0 && lit.every(span => said.includes(span.textContent.replace(/\\s+/g, '')));
    chip.dispatchEvent(new MouseEvent('mouseout', { bubbles: true }));
    result.valueDims = !code.querySelector('.family-value.lit');
  } else result.valueLights = result.valueDims = !passage.familySummary;
  const toggles = [...segment.querySelectorAll('.family-summary button.value-chip[aria-pressed]')];
  if (toggles.length) {
    const [one] = toggles, other = toggles.find(each => each.dataset.familyValue !== one.dataset.familyValue);
    const chosen = () => [...code.querySelectorAll('.family-value.chosen')];
    const said = one.querySelector('code').textContent.replace(/\\s+/g, '');
    const before = scrollY;
    one.click(); await settle(200);
    result.valueToggles = one.getAttribute('aria-pressed') === 'true' && chosen().length > 0
      && chosen().every(span => said.includes(span.textContent.replace(/\\s+/g, ''))) && Math.abs(scrollY - before) < 2;
    one.dispatchEvent(new MouseEvent('mouseout', { bubbles: true }));
    result.toggleOutlastsHover = chosen().length > 0;
    if (other) {
      other.click(); await settle(200);
      result.oneValueAtATime = one.getAttribute('aria-pressed') === 'false' && other.getAttribute('aria-pressed') === 'true';
      other.click(); await settle(200);
    } else { one.click(); await settle(200); }
    result.toggleClears = !chosen().length && toggles.every(each => each.getAttribute('aria-pressed') === 'false');
  } else result.valueToggles = result.toggleOutlastsHover = result.toggleClears = !passage.familySummary;
  const goto = segment.querySelector('.family-summary [data-family-goto]');
  if (goto) {
    goto.click(); await settle(400);
    const head = document.getElementById(goto.dataset.familyGoto), top = head.getBoundingClientRect().top;
    result.goesToCase = top >= 0 && top < window.innerHeight / 2;
  } else result.goesToCase = !passage.familySummary;
  const readRows = () => code.querySelectorAll('tr.read').length;
  const fold = code.querySelector('[data-family-fold]');
  if (fold) {
    const folded = () => [...code.querySelectorAll('tr[data-folded="' + CSS.escape(fold.dataset.familyFold) + '"]')];
    const before = readRows();
    fold.click(); await settle(200);
    const opened = folded().every(shown);
    const unchanged = readRows() === before;
    fold.click(); await settle(200);
    result.foldExpands = opened && unchanged && folded().every(row => row.hidden);
  } else result.foldExpands = true;
  const whole = code.querySelector('[data-family-whole]');
  if (whole) {
    whole.click(); await settle(200);
    const caseKey = whole.dataset.familyWhole;
    result.wholeTest = [...code.querySelectorAll('tr[data-in-case="' + CSS.escape(caseKey) + '"]')].every(shown);
    whole.click(); await settle(200);
  } else result.wholeTest = true;
  const marks = 'lines:' + passage.file;
  const kept = api.store.get(marks);
  api.store.put(marks, 'lines', { lines: ['new:' + passage.start + '-' + first.end], status: 'marked' }, { label: 'probe' });
  await settle(400);
  const echoed = [...code.querySelectorAll('tr[data-folded][data-lk]')];
  result.foldedReadWithFirst = echoed.length > 0 && echoed.every(row => row.classList.contains('read'))
    && later.every(c => c.runs.filter(run => run.kind === 'differs').every(run => numbers(run.lines).every(n => !rowAt(n).classList.contains('read'))));
  api.store.put(marks, 'lines', { lines: kept.lines || [], status: kept.status || '' }, { label: 'probe' });
  const target = 'passage:' + passage.id;
  api.openFile(passage.file, first.line, 'new'); await settle(700);
  const read = document.querySelector('#file-code .ctl[data-ctl="' + CSS.escape(target) + '"] button[data-v="ok"]');
  if (read) { read.click(); await settle(); }
  const changedRow = n => document.querySelector('#file-code tr[data-n="' + n + '"][data-lk]');
  result.oneReadClaimsEveryCase = !!read && passage.cases.every(c => lines(c).every(n => !changedRow(n) || changedRow(n).classList.contains('read')));
  result.notedInFiles = !!document.querySelector('#file-code .segment[data-passage="' + CSS.escape(passage.id) + '"] [data-extra="cases"] .cases-note');
  result.markedInFiles = later.every(c => c.differs.every(([line]) => !!document.querySelector('#file-code tr[data-n="' + line + '"] .family-diff')));
  api.store.put(target, 'passage', { status: '' }, {});
  return result;
})()`;

const FIRST_USES_PROBE = `(async () => {
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api;
  if (!api.firstUses) return { listed: false };
  const uses = api.firstUses();
  if (!uses.size) return { skipped: 'no helper or fixture a test passage uses' };
  const chapterOf = id => api.content.chapters.find(chapter => (chapter.passages || []).some(passage => passage.id === id));
  const stripOf = id => document.querySelector('#main .segment[data-passage="' + CSS.escape(id) + '"] [data-extra="first-uses"]');
  const entriesIn = strip => [...strip.querySelectorAll('[data-first-use]')].map(entry => entry.dataset.firstUse);
  const keyOf = use => use.kind + ':' + use.path + ':' + use.line;
  const result = { strips: 0, listed: true, onlyAtFirstUse: true };
  let helper = null, routine = null, fixture = null;
  for (const chapter of api.content.chapters) {
    const firsts = (chapter.passages || []).filter(passage => uses.has(passage.id));
    if (!firsts.length) continue;
    location.hash = 'tour-' + chapter.id; await settle(700);
    result.onlyAtFirstUse = result.onlyAtFirstUse && document.querySelectorAll('#main [data-extra="first-uses"]').length === firsts.length;
    for (const passage of firsts) {
      const strip = stripOf(passage.id), expected = uses.get(passage.id);
      result.strips += strip ? 1 : 0;
      result.listed = result.listed && !!strip && JSON.stringify(entriesIn(strip)) === JSON.stringify(expected.map(keyOf));
      for (const use of expected) {
        if (use.kind === 'helper' && use.explanation && !helper) helper = { chapter: chapter.id, passage: passage.id, use };
        if (use.kind === 'helper' && !use.explanation && use.declaration && !routine) routine = { chapter: chapter.id, passage: passage.id, use };
        if (use.kind === 'fixture' && use.explainedBy && !fixture) fixture = { chapter: chapter.id, passage: passage.id, use };
      }
    }
  }
  const entryOf = async found => {
    location.hash = 'tour-' + found.chapter; await settle(700);
    return stripOf(found.passage).querySelector('[data-first-use="' + CSS.escape(keyOf(found.use)) + '"]');
  };
  if (helper) {
    const entry = await entryOf(helper), link = entry.querySelector('a[data-peek="symbol:' + CSS.escape(helper.use.name) + '"]');
    result.helper = helper.use.name;
    result.explained = entry.textContent.includes(helper.use.explanation.replace(/[\`*_]/g, ''));
    result.linksItsOwner = !!entry.querySelector('a[href*="passage-' + CSS.escape(helper.use.explainedBy) + '"]');
    if (link) {
      link.scrollIntoView({ block: 'center' }); await settle();
      link.click(); await settle();
      const peek = document.querySelector('.peek');
      result.helperPeeks = !!peek && peek.dataset.peekOf === link.dataset.peek && peek.textContent.includes(helper.use.path.split('/').pop() + ':' + helper.use.line);
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
    } else result.helperPeeks = false;
  }
  if (routine) {
    const entry = await entryOf(routine), declaration = entry.querySelector('code.declaration');
    result.routineHelper = routine.use.name;
    result.routineShowsDeclaration = !!declaration && declaration.textContent === routine.use.declaration && (!routine.use.doc || entry.textContent.includes(routine.use.doc.replace(/[\`*_]/g, '')));
  }
  if (fixture) {
    const entry = await entryOf(fixture);
    result.fixture = fixture.use.name;
    result.fixtureLinksItsPassage = !!entry.querySelector('a[href*="passage-' + CSS.escape(fixture.use.explainedBy) + '"]');
  }
  return result;
})()`;

const SYMBOLS_PROBE = `(async () => {
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  const api = window.ExplorePR.api;
  if (!api.symbols) return { linked: false };
  const symbols = api.symbols();
  if (!symbols.files.length) return { skipped: 'no file the symbol index reads' };
  if (!(api.content.chapters || []).some(chapter => (chapter.passages || []).length)) return { skipped: 'no passage arrived yet' };
  const definitionOf = link => window.SymbolIndex.definitionsOf(symbols, link.dataset.peek.slice('symbol:'.length), window.SymbolIndex.useSite(symbols, link.dataset.from))[0];
  const usesOf = link => window.SymbolIndex.usesOf(symbols, api.diff, definitionOf(link)).total;
  let link = null, chapter = null;
  for (const each of api.content.chapters || []) {
    location.hash = 'tour-' + each.id; await settle(700);
    link = [...document.querySelectorAll('#main .segment .code td.src a.sym')].find(usesOf);
    if (link) { chapter = each.id; break; }
  }
  if (!link) return { linked: false };
  const result = { linked: true, chapter, name: link.textContent };
  const style = getComputedStyle(link), cell = getComputedStyle(link.parentElement);
  result.looksLikeCode = style.textDecorationLine === 'none' && style.color === cell.color;
  link.scrollIntoView({ block: 'center' }); await settle();
  const scrolled = scrollY;
  link.click(); await settle();
  const peek = document.querySelector('.peek');
  result.holdsDefinition = !!peek && peek.dataset.peekOf === link.dataset.peek && !!peek.querySelector('.code td.src') && !peek.querySelector('a.sym');
  result.pageStill = Math.abs(scrollY - scrolled) < 2;
  const use = peek && peek.querySelector('[data-uses] button.loc[data-open]');
  result.usesListed = !!use;
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  result.escapeRefocuses = !document.querySelector('.peek') && document.activeElement === link;
  if (use) {
    link.click(); await settle();
    const opened = document.querySelector('.peek [data-uses] button.loc[data-open]');
    const target = { path: opened.dataset.open, line: opened.dataset.line };
    opened.click(); await settle(900);
    const pane = document.querySelector('#file-code');
    result.useOpens = location.hash === '#files' && !!pane && pane.dataset.path === target.path && !!pane.querySelector('tr[data-n="' + target.line + '"]');
  }
  const row = [...document.querySelectorAll('#file-code tr.unread[data-lk]')].find(tr => tr.querySelector('a.sym'));
  if (row && api.store.canWrite) {
    const key = row.dataset.lk;
    row.querySelector('td.ln').click(); await settle();
    const marked = document.querySelector('#file-code tr[data-lk="' + key + '"]');
    result.lineNumberMarks = !!marked && !marked.classList.contains('unread') && !document.querySelector('.peek');
    marked.querySelector('td.ln').click(); await settle();
    const symbol = document.querySelector('#file-code tr[data-lk="' + key + '"] a.sym');
    const range = document.createRange(); range.selectNodeContents(symbol);
    getSelection().removeAllRanges(); getSelection().addRange(range);
    symbol.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); await settle();
    result.selectingOpensNothing = !document.querySelector('.peek');
    getSelection().removeAllRanges();
  }
  const landing = async definition => {
    const row = () => document.querySelector('#file-code tr[data-' + (definition.side === 'old' ? 'o' : 'n') + '="' + definition.line + '"]');
    await settle(2500);
    const box = row() && row().getBoundingClientRect();
    const lands = !!box && !row().hidden && box.top >= innerHeight * 0.2 && box.bottom <= innerHeight * 0.8;
    const staysLit = !!row() && row().classList.contains('flash');
    window.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); await settle(100);
    return { lands, staysLit, clearsOnInput: !!row() && !row().classList.contains('flash') };
  };
  const peekedDefinition = async wanted => {
    for (const each of api.content.chapters || []) {
      location.hash = 'tour-' + each.id; await settle(700);
      const found = [...document.querySelectorAll('#main .segment .code td.src a.sym')].find(each => definitionOf(each) && wanted(definitionOf(each)));
      if (!found) continue;
      found.scrollIntoView({ block: 'center' }); await settle();
      found.click(); await settle();
      return { definition: definitionOf(found), foot: document.querySelector('.peek .peek-foot') };
    }
    return null;
  };
  const changed = await peekedDefinition(definition => definition.changed);
  if (changed) {
    changed.foot.querySelector('[data-open]').click();
    const landed = await landing(changed.definition);
    result.definitionLands = landed.lands;
    result.landingStaysLit = landed.staysLit;
    result.landingClearsOnInput = landed.clearsOnInput;
  }
  const outside = await peekedDefinition(definition => !definition.changed);
  if (outside && api.content.pr.repoUrl) {
    const onGitHub = outside.foot.querySelector('a[href^="http"]');
    result.outsideLinksItsLine = !!onGitHub && onGitHub.getAttribute('href').endsWith('#L' + outside.definition.line + (outside.definition.end > outside.definition.line ? '-L' + outside.definition.end : ''));
  }
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await settle();
  const changedRows = new Map(Object.entries(api.diff).map(([path, file]) => [path, file.hunks.flatMap(hunk => {
    let o = hunk.o, n = hunk.n;
    return hunk.l.map(line => (line[0] === '+' ? { t: 1, n: n++ } : line[0] === '-' ? { t: -1, o: o++ } : { t: 0, o: o++, n: n++ }));
  })]));
  const folded = [...symbols.definitions.values()].flat().find(definition => {
    const rows = changedRows.get(definition.path) || [], key = definition.side === 'old' ? 'o' : 'n';
    const at = rows.find(row => row[key] === definition.line);
    return definition.changed && at && at.t === 0 && rows.every(row => !row.t || Math.abs((row[key] || row.n || row.o) - definition.line) > 40);
  });
  if (folded) {
    location.hash = 'overview'; await settle();
    api.openFile(folded.path, folded.line, folded.side);
    result.foldedDefinitionLands = (await landing(folded)).lands;
  }
  return result;
})()`;

const symbolsPhoneProbe = chapter => `(async () => {
  const settle = (ms = 400) => new Promise(resolve => setTimeout(resolve, ms));
  location.hash = 'tour-' + ${JSON.stringify(chapter)}; await settle(700);
  const link = document.querySelector('#main .segment .code td.src a.sym');
  if (!link) return { inlineInRow: false };
  link.scrollIntoView({ block: 'center' }); await settle();
  link.click(); await settle();
  const peek = document.querySelector('.peek.peek-inline');
  const host = peek && peek.closest('tr.peek-row');
  const inlineInRow = !!host && host.previousElementSibling === link.closest('tr');
  const asCode = cell => { const style = getComputedStyle(cell); return [style.fontFamily, style.whiteSpace, style.paddingLeft].join(' '); };
  const peeked = peek && peek.querySelector('td.src');
  const codeKeepsItsLook = !!peeked && asCode(peeked) === asCode(link.closest('td.src'));
  const noSidewaysScroll = document.documentElement.scrollWidth <= innerWidth;
  link.click(); await settle();
  const closesWithItsRow = !document.querySelector('tr.peek-row');
  return { inlineInRow, codeKeepsItsLook, noSidewaysScroll, widths: [document.documentElement.scrollWidth, innerWidth], closesWithItsRow };
})()`;

const UNFOLD_PROBE = `(async () => {
  const api = window.ExplorePR.api;
  const settle = () => new Promise(r => setTimeout(r, 500));
  const folded = api.content.files.find(f => f.status !== 'added' && window.ReviewCoverage && api.diff[f.path] && (api.diff[f.path].hunks[0]?.l.length || 0) > 30);
  if (!folded) return { skipped: 'no file long enough to fold' };
  const unfolds = async () => {
    const button = document.querySelector('#file-code [data-unfold]');
    if (!button) return null;
    const before = document.querySelectorAll('#file-code tr').length;
    button.click(); await settle();
    return document.querySelectorAll('#file-code tr').length > before;
  };
  api.openFile(folded.path, null, 'new'); await settle();
  const afterOpening = await unfolds();
  const other = api.content.files.find(f => f.path !== folded.path);
  if (other) { document.querySelector('.fl-item[data-file="' + CSS.escape(other.path) + '"]').click(); await settle(); }
  document.querySelector('.fl-item[data-file="' + CSS.escape(folded.path) + '"]').click(); await settle();
  const afterPicking = await unfolds();
  return { file: folded.path, afterOpening, afterPicking };
})()`;

const SMOKE_STORE = 'explore-pr-smoke:store';
const SCRIPTED_STORE = `(() => {
  const behaviour = sessionStorage.getItem('${SMOKE_STORE}');
  if (!behaviour) return;
  window.__smokeWrites = [];
  const reviews = {
    onSnapshot(next) {
      const snapshot = fromCache => ({ metadata: { fromCache }, docs: [] });
      [[true, 0], [false, 50], [false, 150]].forEach(([fromCache, ms]) => setTimeout(() => next(snapshot(fromCache)), ms));
      return () => {};
    },
    doc: () => ({ set: doc => {
      if (behaviour === 'stall') return new Promise(() => {});
      window.__smokeWrites.push(doc.target);
      return Promise.resolve();
    } }),
  };
  window.claude = { use: async name => (name === 'db' ? { collection: () => reviews } : null) };
})()`;

const placeNow = `({ hash: location.hash, scrollY: Math.round(scrollY) })`;
const bannerSays = `(document.querySelector('#store-banner') || {}).textContent || ''`;
const signedOffCount = `(() => {
  const where = [...document.querySelectorAll('#main .eyebrow')].find(e => e.textContent === 'Where you are');
  const row = where && [...where.parentElement.querySelectorAll('tr')].find(tr => tr.cells[0].textContent === 'Chapters signed off');
  return row ? row.cells[1].textContent.trim() : null;
})()`;

async function reloaded(cdp, settleMs = 1800) {
  await cdp.send('Page.reload');
  await sleep(300);
  for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
  await sleep(settleMs);
}

async function placeAcrossReloads(cdp) {
  if (!(await cdp.evaluate("window.ExplorePR.routes().includes('design')"))) return { skipped: 'no design view' };
  await cdp.evaluate("location.hash = 'design'"); await sleep(700);
  await cdp.evaluate('window.scrollTo(0, 600)'); await sleep(1300);
  const left = await cdp.evaluate(placeNow);
  await reloaded(cdp);
  const back = await cdp.evaluate(placeNow);
  await cdp.evaluate("location.hash = ''"); await sleep(700);
  await reloaded(cdp);
  const unaddressed = await cdp.evaluate(placeNow);
  const item = await cdp.evaluate(`(async () => {
    location.hash = 'decisions'; await new Promise(r => setTimeout(r, 700));
    const cards = [...document.querySelectorAll('#main article.decision[id^="dec-"]')];
    return cards.length ? cards[cards.length - 1].id : null;
  })()`);
  let landsOnItem = null;
  if (item) {
    await cdp.evaluate(`location.hash = ${JSON.stringify('decisions/' + item)}`); await sleep(700);
    await reloaded(cdp);
    landsOnItem = await cdp.evaluate(`(() => { const top = document.getElementById(${JSON.stringify(item)}).getBoundingClientRect().top; return top >= -2 && top < innerHeight; })()`);
  }
  return {
    left, back, unaddressed, item,
    returnsToPlace: back.hash === '#design' && Math.abs(back.scrollY - left.scrollY) <= 2,
    lostAddressRestored: unaddressed.hash === '#design' && Math.abs(unaddressed.scrollY - left.scrollY) <= 2,
    landsOnItem,
  };
}

const CODE_ARRIVES_LATE_MS = 2500;
const CODE_ARRIVES_LATE = `(() => {
  let diff;
  Object.defineProperty(window, '__EXPLORE_DIFF', { configurable: true, set(value) { diff = value; }, get() { return undefined; } });
  const fetched = window.fetch.bind(window);
  window.fetch = (url, ...rest) => String(url).endsWith('diff.json')
    ? new Promise(resolve => setTimeout(() => resolve(new Response(JSON.stringify(diff))), ${CODE_ARRIVES_LATE_MS}))
    : fetched(url, ...rest);
})()`;
const TAB_STORAGE_REFUSED = `Object.defineProperty(window, 'sessionStorage', { configurable: true, get() { throw new DOMException('The document is sandboxed', 'SecurityError'); } })`;

let reopenings = 0;
async function reopened(cdp, { byHost = false, before = null, settleMs = 1800, addressLost = false } = {}) {
  const shim = before && (await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: before })).result.identifier;
  if (byHost) {
    const url = await cdp.evaluate(`location.href.replace(/[?#].*$/, '') + '?reopened=${++reopenings}' + ${addressLost ? "''" : 'location.hash'}`);
    await cdp.send('Page.navigate', { url });
    await sleep(300);
    for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
    await sleep(settleMs);
  } else await reloaded(cdp, settleMs);
  if (shim) await cdp.send('Page.removeScriptToEvaluateOnNewDocument', { identifier: shim });
}

async function tourPlaceAcrossHostReopens(cdp) {
  const chapter = await cdp.evaluate('(window.ExplorePR.api.content.chapters[0] || {}).id || null');
  if (!chapter) return { skipped: 'no chapter' };
  const goPartWay = async () => {
    await cdp.evaluate(`location.hash = 'tour-${chapter}'`); await sleep(700);
    await cdp.evaluate('window.scrollTo(0, Math.round((document.documentElement.scrollHeight - innerHeight) / 2))'); await sleep(1300);
    return cdp.evaluate(placeNow);
  };
  await cdp.send('Page.enable');
  const same = (left, back) => back.hash === left.hash && left.scrollY > 0 && Math.abs(back.scrollY - left.scrollY) <= 2;
  const left = await goPartWay();
  await reopened(cdp, { byHost: true });
  const back = await cdp.evaluate(placeNow);
  const leftBeforeLateCode = await goPartWay();
  await reopened(cdp, { before: CODE_ARRIVES_LATE, settleMs: CODE_ARRIVES_LATE_MS + 1800 });
  const backAfterLateCode = await cdp.evaluate(placeNow);
  const errorsBefore = cdp.errors.length;
  await goPartWay();
  await reopened(cdp, { byHost: true, before: TAB_STORAGE_REFUSED });
  const refused = await cdp.evaluate(placeNow);
  const refusedErrors = cdp.errors.slice(errorsBefore);
  await cdp.send('Page.disable');
  await reloaded(cdp);
  await goPartWay();
  const passage = await cdp.evaluate(`(window.ExplorePR.api.content.chapters[0].passages || [])[0]?.id || null`);
  let itemAddressedAsItUnloads = null;
  if (passage) {
    await cdp.evaluate(`history.replaceState(null, '', '#tour-${chapter}/passage-' + ${JSON.stringify(passage)})`);
    await reloaded(cdp);
    itemAddressedAsItUnloads = await cdp.evaluate(`(() => { const top = document.getElementById('passage-' + ${JSON.stringify(passage)}).getBoundingClientRect().top; return top >= -2 && top < innerHeight / 2; })()`);
  }
  return {
    chapter, left, back, leftBeforeLateCode, backAfterLateCode, refused, refusedErrors, itemAddressedAsItUnloads,
    hostReopenReturns: same(left, back),
    lateCodeReturns: same(leftBeforeLateCode, backAfterLateCode),
    refusedStorageOpensAddress: refused.hash === `#tour-${chapter}` && refusedErrors.length === 0,
  };
}

const OWNER_STORE_KEPT = 'explore-pr-smoke:owner-store';
const OWNER_STORE = `(() => {
  const backing = window.localStorage;
  const held = () => JSON.parse(backing.getItem('${OWNER_STORE_KEPT}') || '{}');
  window.__smokeOwnerStore = held;
  const snapshotOf = (id, body) => ({ id, exists: !!body, data: () => body });
  const docsIn = name => Object.entries(held()[name] || {}).map(([id, body]) => snapshotOf(id, body));
  const collection = name => ({
    onSnapshot(next) { setTimeout(() => next({ metadata: { fromCache: false }, docs: docsIn(name) }), 50); return () => {}; },
    limit: () => ({ get: async () => ({ docs: docsIn(name) }) }),
    get: async () => ({ docs: docsIn(name) }),
    doc: id => ({
      get: async () => snapshotOf(id, (held()[name] || {})[id]),
      set: async body => {
        const all = held();
        all[name] = { ...(all[name] || {}), [id]: JSON.parse(JSON.stringify(body)) };
        backing.setItem('${OWNER_STORE_KEPT}', JSON.stringify(all));
      },
    }),
  });
  const owner = { isOwner: async () => true, can: async () => true };
  window.claude = { use: async name => (name === 'db' ? { collection } : name === 'user' ? owner : null) };
})()`;
const FRESH_ORIGIN = `(() => {
  const empty = () => {
    const held = new Map();
    return {
      getItem: key => (held.has(key) ? held.get(key) : null),
      setItem: (key, value) => { held.set(key, String(value)); },
      removeItem: key => { held.delete(key); },
      clear: () => held.clear(),
      key: at => [...held.keys()][at] ?? null,
      get length() { return held.size; },
    };
  };
  const session = empty(), local = empty();
  Object.defineProperty(window, 'sessionStorage', { configurable: true, get: () => session });
  Object.defineProperty(window, 'localStorage', { configurable: true, get: () => local });
})()`;
const LAYOUT_SHIFTED_PX = 240;
const LAYOUT_SHIFTED = `document.addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '#main .view { padding-top: ${LAYOUT_SHIFTED_PX}px; }';
  document.head.appendChild(style);
})`;

async function keptPlaceAcrossVersionSwap(cdp) {
  const chapter = await cdp.evaluate('(window.ExplorePR.api.content.chapters[0] || {}).id || null');
  if (!chapter) return { skipped: 'no chapter' };
  const keptDocs = `(window.__smokeOwnerStore ? window.__smokeOwnerStore() : {}).activity || {}`;
  const anchorTop = id => `(() => { const anchor = document.getElementById(${JSON.stringify(id)}); return anchor ? Math.round(anchor.getBoundingClientRect().top) : null; })()`;
  await cdp.evaluate(`localStorage.removeItem('${OWNER_STORE_KEPT}')`);
  await cdp.send('Page.enable');
  const { identifier: store } = (await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: OWNER_STORE })).result;
  try {
    await reloaded(cdp, 800);
    await cdp.evaluate(`location.hash = 'tour-${chapter}'`); await sleep(700);
    await cdp.evaluate('window.scrollTo(0, Math.round((document.documentElement.scrollHeight - innerHeight) / 2))');
    await sleep(2500);
    const left = await cdp.evaluate(placeNow);
    const kept = (await cdp.evaluate(keptDocs)).place || null;
    const anchorLeftAt = kept && kept.anchor ? await cdp.evaluate(anchorTop(kept.anchor)) : null;
    await reopened(cdp, { byHost: true, before: FRESH_ORIGIN + ';' + LAYOUT_SHIFTED, settleMs: 3500, addressLost: true });
    const back = await cdp.evaluate(placeNow);
    const anchorBackAt = kept && kept.anchor ? await cdp.evaluate(anchorTop(kept.anchor)) : null;
    const found = (await cdp.evaluate(keptDocs))['place-found'] || null;
    return {
      chapter, left, back, kept, anchorLeftAt, anchorBackAt, found,
      keptInStore: !!kept && kept.hash === left.hash && !!kept.anchor && !!kept.savedAt,
      resumedFromStore: back.hash === left.hash && anchorLeftAt !== null && anchorBackAt !== null
        && Math.abs(anchorBackAt - anchorLeftAt) <= 2 && Math.abs(back.scrollY - left.scrollY - LAYOUT_SHIFTED_PX) <= 2,
      foundRecorded: !!found && found.source === 'store' && found.address === '' && found.tabPlace === false,
    };
  } finally {
    await cdp.send('Page.removeScriptToEvaluateOnNewDocument', { identifier: store });
    await cdp.send('Page.disable');
    await cdp.evaluate(`localStorage.removeItem('${OWNER_STORE_KEPT}')`);
    await reloaded(cdp, 600);
  }
}

const SWAP_HOST_PAGE = `<!DOCTYPE html><html><head><title>Version swap host</title><style>
html, body { margin: 0; height: 100%; overflow: hidden; }
iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }
iframe.held-visibility { visibility: hidden; }
iframe.held-display { display: none; }
iframe.held-size { width: 0; height: 0; }
</style></head><body><script>
(() => {
  const docs = {}, log = [], gates = {};
  const gateOf = frame => gates[frame] || (gates[frame] = (() => { let open; const opened = new Promise(resolve => { open = resolve; }); return { opened, open }; })());
  const copy = body => JSON.parse(JSON.stringify(body));
  const snapshotOf = (id, body) => ({ id, exists: !!body, data: () => (body ? copy(body) : undefined) });
  const docsIn = name => Object.entries(docs[name] || {}).map(([id, body]) => snapshotOf(id, body));
  const write = (frame, name, id, body) => {
    log.push({ frame, op: 'set', path: name + '/' + id, body: copy(body), at: performance.now() });
    docs[name] = { ...(docs[name] || {}), [id]: copy(body) };
  };
  const dbFor = frame => ({
    collection: name => ({
      onSnapshot(next) { setTimeout(() => next({ metadata: { fromCache: false }, docs: docsIn(name) }), 50); return () => {}; },
      limit: () => ({ get: async () => ({ docs: docsIn(name) }) }),
      get: async () => ({ docs: docsIn(name) }),
      doc: id => ({
        get: async () => { log.push({ frame, op: 'get', path: name + '/' + id, at: performance.now() }); return snapshotOf(id, (docs[name] || {})[id]); },
        set: async body => write(frame, name, id, body),
      }),
    }),
  });
  const owner = { isOwner: async () => true, can: async () => true };
  window.__swapHost = {
    docs, log, write,
    use: (frame, name) => gateOf(frame).opened.then(() => (name === 'db' ? dbFor(frame) : name === 'user' ? owner : null)),
    answer: frame => gateOf(frame).open(),
    boot(frame, hash, held, shifted) {
      const iframe = document.createElement('iframe');
      iframe.id = frame;
      iframe.className = held ? 'held-' + held : '';
      iframe.dataset.hash = hash;
      if (shifted) iframe.dataset.shifted = 'yes';
      iframe.srcdoc = window.__swapDeck;
      document.body.appendChild(iframe);
    },
    async swap(from, to, held) {
      const old = document.getElementById(from);
      old.className = 'held-' + held;
      document.getElementById(to).className = '';
      await new Promise(resolve => setTimeout(resolve, 30));
      const unloading = old.contentDocument, frameWindow = old.contentWindow;
      Object.defineProperty(unloading, 'visibilityState', { configurable: true, get: () => 'hidden' });
      Object.defineProperty(unloading, 'hidden', { configurable: true, get: () => true });
      unloading.dispatchEvent(new frameWindow.Event('visibilitychange'));
      frameWindow.dispatchEvent(new frameWindow.PageTransitionEvent('pagehide', { persisted: false }));
      log.push({ frame: from, op: 'hidden', at: performance.now() });
      await new Promise(resolve => setTimeout(resolve, 150));
      old.remove();
    },
  };
})();
</script></body></html>`;
const SWAP_FRAME_SHIM = `(() => {
  const ownFrame = window.frameElement;
  const frame = ownFrame.id;
  window.claude = { use: name => window.parent.__swapHost.use(frame, name) };
  history.replaceState(null, '', ownFrame.dataset.hash);
  if (ownFrame.dataset.shifted) document.addEventListener('DOMContentLoaded', () => {
    const style = document.createElement('style');
    style.textContent = '#main .view { padding-top: ${LAYOUT_SHIFTED_PX}px; }';
    document.head.appendChild(style);
  });
})()`;

function swapHost(page) {
  const deck = fs.readFileSync(page, 'utf8').replace(/<head[^>]*>/i, opened => `${opened}<base href="about:srcdoc"><script>${SWAP_FRAME_SHIM}</script>`);
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'explore-pr-swap-'));
  const file = path.join(folder, 'host.html');
  const deckSource = `<script>window.__swapDeck = ${JSON.stringify(deck).replace(/</g, '\\u003c')};</script>`;
  fs.writeFileSync(file, SWAP_HOST_PAGE.replace('<body>', () => `<body>${deckSource}`));
  return { url: pathToFileURL(file).href, close: () => fs.rmSync(folder, { recursive: true, force: true }) };
}

const SWAP_ORDERINGS = { afterTeardown: 'store answers after the old frame is torn down', whileHeld: 'store answers while the new frame is held hidden' };
const SWAP_CASES = [
  ...['display', 'size', 'visibility'].flatMap(held => Object.keys(SWAP_ORDERINGS).map(ordering => ({ held, ordering, shifted: true }))),
  { held: 'display', ordering: 'afterTeardown', shifted: false, unseenStored: true },
];
const UNSEEN_PLACE = { anchor: null, offset: 0, scrollY: 0 };

async function swappedVersion(cdp, url, chapter, { held, ordering, shifted, unseenStored }) {
  const inHost = expression => cdp.evaluate(`(async () => { const host = window.__swapHost; const frame = id => document.getElementById(id); ${expression} })()`);
  const readyIn = async frame => {
    for (let i = 0; i < 80 && !(await inHost(`const w = frame('${frame}')?.contentWindow; return !!(w && w.ExplorePR && w.ExplorePR.routes().length);`)); i++) await sleep(100);
  };
  const anchorTopIn = (frame, anchor) => inHost(`const found = frame('${frame}').contentDocument.getElementById(${JSON.stringify(anchor)}); return found ? Math.round(found.getBoundingClientRect().top) : null;`);
  const placeIn = frame => inHost(`const w = frame('${frame}').contentWindow; return { hash: w.location.hash, scrollY: Math.round(w.scrollY) };`);
  await cdp.send('Page.navigate', { url });
  await sleep(300);
  await inHost(`host.boot('v1', '#overview'); host.answer('v1');`);
  await readyIn('v1');
  await sleep(800);
  await inHost(`frame('v1').contentWindow.location.hash = 'tour-${chapter}';`); await sleep(700);
  await inHost(`const w = frame('v1').contentWindow; w.scrollTo(0, Math.round((w.document.documentElement.scrollHeight - w.innerHeight) / 2));`);
  await sleep(2500);
  const left = await placeIn('v1');
  const kept = await inHost(`return (host.docs.activity || {}).place || null;`);
  const anchor = kept && kept.anchor;
  const anchorLeftAt = anchor ? await anchorTopIn('v1', anchor) : null;
  await inHost(`host.boot('v2', frame('v1').contentWindow.location.hash, '${held}', ${shifted});`);
  await readyIn('v2');
  if (ordering === 'whileHeld') { await inHost(`host.answer('v2');`); await sleep(800); }
  await inHost(`await host.swap('v1', 'v2', '${held}');`);
  if (unseenStored) await inHost(`host.write('v1e', 'activity', 'place', { hash: ${JSON.stringify(left.hash)}, ...${JSON.stringify(UNSEEN_PLACE)}, head: '', savedAt: new Date().toISOString() });`);
  if (ordering === 'afterTeardown') await inHost(`host.answer('v2');`);
  await sleep(3500);
  const back = await placeIn('v2');
  const anchorBackAt = anchor ? await anchorTopIn('v2', anchor) : null;
  await inHost(`const view = frame('v2').contentDocument.querySelector('#main .view'); const late = view.ownerDocument.createElement('div'); late.style.height = '160px'; view.prepend(late);`);
  await sleep(400);
  const anchorAfterLateShiftAt = anchor ? await anchorTopIn('v2', anchor) : null;
  const log = await inHost(`return host.log;`);
  const stored = await inHost(`return host.docs.activity || {};`);
  const unseenWrites = log.filter(entry => entry.op === 'set' && entry.path === 'activity/place' && entry.frame !== 'v1e' && !entry.body.anchor && !(entry.body.scrollY > 0));
  const found = stored['place-found'] || null;
  const heldBySize = held !== 'visibility';
  return {
    held, ordering, shifted, unseenStored: !!unseenStored, left, kept, anchorLeftAt, back, anchorBackAt, anchorAfterLateShiftAt, found, after: stored.place || null,
    unseenWrites: unseenWrites.map(({ frame, body }) => ({ frame, body })),
    keptPassage: !!anchor && anchor.startsWith('passage-'),
    landedOnPassage: back.hash === left.hash && anchorLeftAt !== null && anchorBackAt !== null && Math.abs(anchorBackAt - anchorLeftAt) <= 2,
    heldThroughLateShift: anchorBackAt !== null && anchorAfterLateShiftAt !== null && Math.abs(anchorAfterLateShiftAt - anchorBackAt) <= 2,
    wroteNothingUnseen: unseenWrites.length === 0,
    keptPlaceSurvives: !!unseenStored || (!!stored.place && stored.place.anchor === anchor),
    foundRecorded: !!found && found.hiddenAtBoot === heldBySize
      && found.restoreDeferred === (heldBySize && ordering === 'whileHeld' && found.source === 'store')
      && (unseenStored ? found.rejected === 'unseen' : found.source === 'store' && found.rejected === null),
  };
}

const SWAP_CHECKS = ['keptPassage', 'landedOnPassage', 'heldThroughLateShift', 'wroteNothingUnseen', 'keptPlaceSurvives', 'foundRecorded'];

async function versionSwapInHost(cdp, page) {
  const chapter = await cdp.evaluate('(window.ExplorePR.api.content.chapters[0] || {}).id || null');
  if (!chapter) return { skipped: 'no chapter' };
  const host = swapHost(page);
  const cases = [];
  try {
    for (const each of SWAP_CASES) cases.push(await swappedVersion(cdp, host.url, chapter, each));
  } finally {
    host.close();
    await cdp.send('Page.navigate', { url: pathToFileURL(page).href + '#overview' });
    await sleep(300);
    for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
  }
  return { chapter, cases, failing: cases.flatMap(each => SWAP_CHECKS.filter(check => each[check] !== true).map(check => `${each.held}/${each.ordering}${each.unseenStored ? '/unseen-stored' : ''}: ${check}`)) };
}

async function codeStandIns(cdp) {
  const chapter = await cdp.evaluate('(window.ExplorePR.api.content.chapters[0] || {}).id || null');
  if (!chapter) return { skipped: 'no chapter' };
  await cdp.evaluate(`location.hash = 'tour-${chapter}'`); await sleep(500);
  await cdp.send('Page.enable');
  await reopened(cdp, { before: CODE_ARRIVES_LATE, settleMs: 600 });
  const waiting = await cdp.evaluate(`(() => {
    const standIns = [...document.querySelectorAll('#main [data-code-arriving]')];
    const said = standIns.filter(standIn => standIn.getAttribute('aria-busy') === 'true' && standIn.querySelector('.skeleton') && /loading code/i.test(standIn.textContent));
    return { standIns: standIns.length, said: said.length };
  })()`);
  const hasCommits = await cdp.evaluate('window.ExplorePR.routes().includes("commits")');
  let commitWaiting = null;
  if (hasCommits) {
    await cdp.evaluate(`location.hash = 'commits'`); await sleep(300);
    commitWaiting = await cdp.evaluate(`(() => {
      const standIn = document.querySelector('#main [data-commits-arriving]');
      return !!standIn && standIn.getAttribute('aria-busy') === 'true' && !!standIn.querySelector('.skeleton[aria-hidden="true"]') && /loading the commit/i.test(standIn.textContent);
    })()`);
  }
  await sleep(CODE_ARRIVES_LATE_MS);
  const leftInCommits = hasCommits ? await cdp.evaluate(`document.querySelectorAll('#main [data-commits-arriving], #main .skeleton, #main [aria-busy="true"]').length`) : 0;
  await cdp.evaluate(`location.hash = 'tour-${chapter}'`); await sleep(500);
  const left = await cdp.evaluate(`document.querySelectorAll('#main [data-code-arriving], #main .skeleton, #main [aria-busy="true"]').length`);
  await cdp.send('Page.disable');
  return {
    chapter, waiting, commitWaiting, left, leftInCommits,
    codeStoodIn: waiting.standIns > 0 && waiting.said === waiting.standIns && commitWaiting !== false,
    standInsGoWithTheCode: left === 0 && leftInCommits === 0,
  };
}

const SKELETON_MOTION = `(() => {
  const shape = document.querySelector('#main .skeleton');
  if (!shape) return null;
  const style = getComputedStyle(shape);
  return { name: style.animationName, seconds: parseFloat(style.animationDuration), iterations: style.animationIterationCount };
})()`;

async function skeletonMotion(cdp) {
  const pending = await cdp.evaluate('window.DeckRelease.pendingChapters(window.ExplorePR.api.content).length');
  if (!pending) return { skipped: 'nothing pending' };
  await cdp.evaluate("location.hash = 'tour'"); await sleep(500);
  const moving = await cdp.evaluate(SKELETON_MOTION);
  await cdp.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const reduced = await cdp.evaluate(SKELETON_MOTION);
  await cdp.send('Emulation.setEmulatedMedia', { features: [] });
  return {
    moving, reduced,
    pulsesSlowly: !!moving && moving.name !== 'none' && moving.seconds >= 1.5 && moving.seconds <= 2 && moving.iterations === 'infinite',
    stillWhenMotionReduced: !!reduced && reduced.name === 'none',
  };
}

async function arrivalsAcrossReloads(cdp) {
  const seeded = await cdp.evaluate(`(() => {
    const store = window.ExplorePR.api.store, key = store.key + ':seen';
    const seen = JSON.parse(localStorage.getItem(key) || 'null');
    const chapter = (window.ExplorePR.api.content.chapters || [])[0];
    if (!chapter) return { skipped: 'no chapter' };
    if (!seen) return { seenKept: false };
    localStorage.setItem(key, JSON.stringify({ ...seen, chapters: seen.chapters.filter(id => id !== chapter.id) }));
    store.put('chapter:' + chapter.id, 'chapter', { status: 'understood' }, {});
    location.hash = 'overview';
    return { chapter: chapter.id, title: chapter.title };
  })()`);
  if (seeded.skipped || seeded.seenKept === false) return seeded;
  await reloaded(cdp);
  const named = `!!document.querySelector('#store-banner [data-arrived] a[href="#tour-${seeded.chapter}"]')`;
  const announced = await cdp.evaluate(named);
  const announcement = await cdp.evaluate(bannerSays);
  const counted = await cdp.evaluate(signedOffCount);
  await reloaded(cdp);
  const announcedAgain = await cdp.evaluate(named);
  await cdp.evaluate(`window.ExplorePR.api.store.put('chapter:${seeded.chapter}', 'chapter', { status: '' }, {})`);
  return {
    chapter: seeded.chapter, announcement, counted,
    announcedOnce: announced && !announcedAgain,
    overviewCountsBeforeReload: !!counted && /^[1-9]/.test(counted),
  };
}

async function revisionSaid(cdp) {
  return cdp.evaluate(`(async () => {
    const settle = (ms = 500) => new Promise(r => setTimeout(r, ms));
    const content = window.ExplorePR.api.content, store = window.ExplorePR.api.store;
    const decision = [content.design || {}, ...(content.chapters || [])].flatMap(holder => holder.decisions || []).find(d => d.id && d.digest);
    if (!decision) return { skipped: 'no decision with a digest' };
    const target = 'design:' + decision.id, kept = store.docs.get(target);
    store.put(target, 'design', { status: 'agree', seen: 'an earlier digest' }, {});
    location.hash = 'decisions/dec-' + encodeURIComponent(decision.id); await settle(900);
    const control = () => document.querySelector('.ctl[data-ctl="' + CSS.escape(target) + '"]');
    const said = () => { const note = control() && control().querySelector('[data-since-note]'); return note && !note.hidden ? note.textContent : ''; };
    const revisedSaid = /Revised since your verdict/.test(said());
    control().querySelector('button[data-v="agree"]').click(); await settle();
    const regiven = store.get(target).status === 'agree' && store.get(target).seen === decision.digest && !/Revised/.test(said());
    if (kept) store.put(target, kept.kind, { status: kept.status || '', note: kept.note || '', seen: kept.seen }, {}); else { store.docs.delete(target); store.put(target, 'design', { status: '' }, {}); }
    return { decision: decision.id, revisedSaid, regiven };
  })()`);
}

async function unsentAcrossReloads(cdp) {
  const target = 'notes:smoke-unsent';
  await cdp.evaluate(`(() => {
    sessionStorage.removeItem(window.ExplorePR.api.store.key + ':unsent');
    sessionStorage.setItem('${SMOKE_STORE}', 'stall');
  })()`);
  await cdp.send('Page.enable');
  const { identifier } = await cdp.send('Page.addScriptToEvaluateOnNewDocument', { source: SCRIPTED_STORE }).then(reply => reply.result);
  try {
    await reloaded(cdp, 600);
    const stalled = await cdp.evaluate(`(async () => {
      const store = window.ExplorePR.api.store;
      store.put('${target}', 'notes', { note: 'Smoke: sent after a reload' }, {});
      await new Promise(r => setTimeout(r, 300));
      const journal = JSON.parse(sessionStorage.getItem(store.key + ':unsent') || '{}');
      sessionStorage.setItem('${SMOKE_STORE}', 'accept');
      return { mode: store.mode, journalled: '${target}' in journal };
    })()`);
    await reloaded(cdp, 800);
    const sent = await cdp.evaluate(`(() => ({
      writes: (window.__smokeWrites || []).filter(written => written === '${target}').length,
      journalEmptied: !('${target}' in JSON.parse(sessionStorage.getItem(window.ExplorePR.api.store.key + ':unsent') || '{}')),
    }))()`);
    return { ...stalled, ...sent, sentOnce: stalled.mode === 'db' && stalled.journalled && sent.writes === 1 && sent.journalEmptied };
  } finally {
    await cdp.send('Page.removeScriptToEvaluateOnNewDocument', { identifier });
    await cdp.send('Page.disable');
    await cdp.evaluate(`sessionStorage.removeItem('${SMOKE_STORE}')`);
    await reloaded(cdp, 600);
  }
}

async function reloadProbe(cdp, page) {
  return {
    place: await placeAcrossReloads(cdp),
    hostReopen: await tourPlaceAcrossHostReopens(cdp),
    keptPlace: await keptPlaceAcrossVersionSwap(cdp),
    arrivals: await arrivalsAcrossReloads(cdp),
    revision: await revisionSaid(cdp),
    unsent: await unsentAcrossReloads(cdp),
    versionSwap: await versionSwapInHost(cdp, page),
  };
}

const HOSTED_FILES = {
  'index.html': 'text/html',
  'content.json': 'application/json',
  'diff.json': 'application/json',
  'symbols.json': 'application/json',
  'commits.json': 'application/json',
};
const HOSTED_WIDTHS = [1280, 390];

async function serveHosted(folder) {
  const server = http.createServer((request, response) => {
    const name = new URL(request.url, 'http://127.0.0.1').pathname.slice(1) || 'index.html';
    const file = Object.hasOwn(HOSTED_FILES, name) && path.join(folder, name);
    if (!file || !fs.existsSync(file)) { response.writeHead(404).end(); return; }
    response.writeHead(200, { 'content-type': HOSTED_FILES[name] }).end(fs.readFileSync(file));
  });
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  return {
    url: `http://127.0.0.1:${server.address().port}/`,
    close: () => { server.close(); server.closeAllConnections(); },
  };
}

const SHOWN_THOUGH_HIDDEN = `[...document.querySelectorAll('[hidden]')].filter(element => element.getClientRects().length)
  .map(element => element.localName + (element.id ? '#' + element.id : '') + [...element.classList].map(name => '.' + name).join(''))`;

const framingFaults = width => `(() => {
  const { left, right } = document.body.getBoundingClientRect();
  const laidOut = document.documentElement.clientWidth;
  return [
    (left !== 0 || right !== laidOut) && 'a gap round the page',
    document.compatMode !== 'CSS1Compat' && 'quirks mode',
    document.characterSet !== 'UTF-8' && 'not read as UTF-8',
    laidOut > ${width} && 'laid out ' + laidOut + 'px wide',
  ].filter(Boolean);
})()`;

async function hostedLayout(cdp, folder) {
  const server = await serveHosted(folder);
  const layout = { routes: 0, shownThoughHidden: [], misframed: [] };
  try {
    for (const width of HOSTED_WIDTHS) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width, height: 850, deviceScaleFactor: 1, mobile: width < 500 });
      await cdp.send('Page.navigate', { url: `${server.url}?width=${width}#overview` });
      for (let i = 0; i < 50 && !(await cdp.evaluate(`location.search === '?width=${width}' && !!(window.ExplorePR && window.ExplorePR.routes().length)`)); i++) await sleep(100);
      const routes = await cdp.evaluate('window.ExplorePR ? window.ExplorePR.routes() : []');
      layout.routes = routes.length;
      if (!routes.length) break;
      for (const route of routes) {
        await cdp.evaluate(`location.hash = ${JSON.stringify(route)}`);
        await sleep(300);
        for (const element of await cdp.evaluate(SHOWN_THOUGH_HIDDEN)) layout.shownThoughHidden.push({ width, route, element });
      }
      const faults = await cdp.evaluate(framingFaults(width));
      if (faults.length) layout.misframed.push({ width, faults });
    }
  } finally {
    server.close();
  }
  return layout;
}

const hostedLayoutHolds = layout => !!layout.skipped || (layout.routes > 0 && !layout.shownThoughHidden.length && !layout.misframed.length);

async function captureWholePage(cdp, directory, name) {
  const file = shotPath(directory, name);
  if (!file) return false;
  const { result: { cssContentSize: size } } = await cdp.send('Page.getLayoutMetrics');
  for (const tile of tilesOf(size)) {
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: tile.clip });
    fs.writeFileSync(`${file}${tile.name}.png`, Buffer.from(shot.result.data, 'base64'));
  }
  return true;
}

async function captureViewport(cdp, directory, name) {
  const file = shotPath(directory, name);
  if (!file) return false;
  const shot = await cdp.send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(`${file}.png`, Buffer.from(shot.result.data, 'base64'));
  return true;
}

async function main() {
  const options = args(process.argv.slice(2));
  const chrome = findChrome(process.env.CHROME);
  if (!chrome) { console.log(JSON.stringify({ skipped: 'no Chrome or Chromium found; set CHROME' })); return; }
  const page = path.resolve(options.page);
  const cdp = await devtools(chrome);
  const report = { page, routes: {}, overflow: [], refusedShots: [], errors: cdp.errors };
  try {
    await cdp.send('Runtime.enable');
    const viewport = width => cdp.send('Emulation.setDeviceMetricsOverride', { width, height: 1000, deviceScaleFactor: 1, mobile: width < 500 });
    await viewport(1440);
    await cdp.send('Page.navigate', { url: pathToFileURL(page).href + '#overview' });
    for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
    const routes = await cdp.evaluate('window.ExplorePR ? window.ExplorePR.routes() : []');
    if (options.shots) fs.mkdirSync(options.shots, { recursive: true });
    const figureViews = await cdp.evaluate('window.ExplorePR.figureViews()');
    const chapterViews = await cdp.evaluate(`window.ExplorePR.api.content.chapters.map(chapter => 'tour-' + chapter.id)`);
    const chapters = [...new Set([...figureViews, ...chapterViews])].filter(view => !routes.includes(view));
    for (const route of [...routes, ...chapters]) {
      await cdp.evaluate(`location.hash = ${JSON.stringify(route)}`);
      await sleep(700);
      report.routes[route] = await cdp.evaluate(`({ heading: (document.querySelector('main h1') || {}).textContent || null, unresolvedSlices: document.querySelectorAll('[data-pending-slice]').length, standIns: document.querySelectorAll('.skeleton, [aria-busy="true"]').length, highlighted: document.querySelectorAll('[class^="hljs-"]').length, ${HEADINGS_OVER_NOTHING} })`);
      if (options.shots) {
        const capture = figureViews.includes(route) ? captureWholePage : captureViewport;
        if (!(await capture(cdp, options.shots, route))) report.refusedShots.push(route);
      }
    }
    report.pending = await cdp.evaluate(PENDING_PROBE);
    report.skeletonMotion = await skeletonMotion(cdp);
    report.coverage = await cdp.evaluate(COVERAGE_PROBE);
    report.placement = await cdp.evaluate(PLACEMENT_PROBE);
    report.frames = await cdp.evaluate(FRAMES_PROBE);
    report.filesPlan = await cdp.evaluate(FILES_PLAN_PROBE);
    report.regions = await cdp.evaluate(REGIONS_PROBE);
    report.commits = await cdp.evaluate(COMMITS_PROBE);
    report.unfold = await cdp.evaluate(UNFOLD_PROBE);
    report.moves = await cdp.evaluate(MOVES_PROBE);
    report.navigator = await cdp.evaluate(NAVIGATOR_PROBE);
    report.bulk = await cdp.evaluate(BULK_PROBE);
    report.keys = await cdp.evaluate(KEYS_PROBE);
    report.markKey = await cdp.evaluate(MARK_KEY_PROBE);
    report.commitProgress = await cdp.evaluate(COMMIT_PROGRESS_PROBE);
    report.map = await cdp.evaluate(MAP_PROBE);
    report.pace = await cdp.evaluate(PACE_PROBE);
    report.pathTimes = await cdp.evaluate(PATH_TIMES_PROBE);
    report.overview = await cdp.evaluate(OVERVIEW_PROBE);
    report.saving = await cdp.evaluate(SAVING_PROBE);
    report.activity = await cdp.evaluate(ACTIVITY_PROBE);
    report.ask = await cdp.evaluate(ASK_PROBE);
    report.regiven = await cdp.evaluate(REGIVEN_PROBE);
    report.vanishedCommit = await cdp.evaluate(VANISHED_COMMIT_PROBE);
    report.rechecks = await cdp.evaluate(RECHECKS_PROBE);
    report.commitNavigator = await cdp.evaluate(COMMIT_NAVIGATOR_PROBE);
    report.references = await cdp.evaluate(REFERENCES_PROBE);
    report.evidence = await cdp.evaluate(EVIDENCE_PROBE);
    report.catalogue = await cdp.evaluate(CATALOGUE_PROBE);
    report.notes = await cdp.evaluate(NOTES_PROBE);
    report.design = await cdp.evaluate(DESIGN_PROBE);
    report.findings = await cdp.evaluate(FINDINGS_PROBE);
    report.readiness = await cdp.evaluate(READINESS_PROBE);
    report.heads = await cdp.evaluate(HEADS_PROBE);
    report.diagrams = await cdp.evaluate(DIAGRAMS_PROBE);
    report.peek = await cdp.evaluate(PEEK_PROBE);
    report.restore = await cdp.evaluate(RESTORE_PROBE);
    report.marks = await cdp.evaluate(MARKS_PROBE);
    report.layout = await cdp.evaluate(LAYOUT_PROBE);
    report.symbols = await cdp.evaluate(SYMBOLS_PROBE);
    report.context = await cdp.evaluate(CONTEXT_PROBE);
    report.pins = await cdp.evaluate(PINS_PROBE);
    report.firstUses = await cdp.evaluate(FIRST_USES_PROBE);
    report.families = await cdp.evaluate(FAMILIES_PROBE);
    report.returnMark = await cdp.evaluate(RETURN_MARK_PROBE);
    report.handDrawnFigure = await cdp.evaluate(HAND_DRAWN_FIGURE_PROBE);
    const seed = await cdp.evaluate(STOP_RECORD_SEED);
    if (seed.skipped) report.passages = seed;
    else {
      await cdp.send('Page.reload');
      await sleep(300);
      for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
      report.passages = await cdp.evaluate(passagesProbe(seed));
    }
    const mergedSeed = await cdp.evaluate(MERGED_FINDINGS_SEED);
    if (mergedSeed.skipped) report.mergedFindings = mergedSeed;
    else {
      await cdp.send('Page.reload');
      await sleep(300);
      for (let i = 0; i < 50 && !(await cdp.evaluate('!!(window.ExplorePR && window.ExplorePR.routes().length)')); i++) await sleep(100);
      report.mergedFindings = await cdp.evaluate(mergedFindingsProbe(mergedSeed));
    }
    report.reload = await reloadProbe(cdp, page);
    report.codeStandIns = await codeStandIns(cdp);
    await viewport(400);
    for (const route of routes) {
      await cdp.evaluate(`location.hash = ${JSON.stringify(route)}`);
      await sleep(400);
      const width = await cdp.evaluate('document.documentElement.scrollWidth');
      if (width > 400) report.overflow.push({ route, scrollWidth: width });
    }
    report.phone = await cdp.evaluate(PHONE_PROBE);
    report.phoneFrames = await cdp.evaluate(PHONE_FRAMES_PROBE);
    if (report.symbols && report.symbols.chapter) report.symbols.phone = await cdp.evaluate(symbolsPhoneProbe(report.symbols.chapter));
    await cdp.send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    report.touch = await cdp.evaluate(TOUCH_PROBE);
    await cdp.send('Emulation.setTouchEmulationEnabled', { enabled: false });
    if (options.shots) {
      await cdp.evaluate("location.hash = 'overview'");
      await sleep(500);
      await captureViewport(cdp, options.shots, 'overview-phone');
    }
    report.hosted = options.hosted ? await hostedLayout(cdp, path.resolve(options.hosted)) : { skipped: 'no --hosted folder given' };
  } finally {
    await cdp.close();
  }
  const missing = Object.entries(report.routes).filter(([, r]) => !r.heading || r.unresolvedSlices || r.headingsOverNothing.length).map(([route]) => route);
  const coverage = report.coverage || {};
  const coverageHolds = !!coverage.skipped || (coverage.passageReachesFiles && coverage.linesMarked && coverage.fileReachesPassages);
  const placement = report.placement || {};
  const removalPassageHolds = !placement.passage || !!(placement.verdictGiven && placement.claimsWhatItOwns && placement.removedRowsRead);
  const placementHolds = removalPassageHolds && (placement.ownedRowsUnshown || ['not checked']).length === 0;
  const frames = report.frames || {};
  const framesHold = ['unplaced', 'drawnTwice', 'elsewhereWrong', 'noteless', 'frameless'].every(list => (frames[list] || ['not checked']).length === 0)
    && ['jMoves', 'kReturns', 'rReads', 'readInFiles', 'runIsOneBlock', 'runReadInOneGesture', 'unfoldsOpening'].every(check => frames[check] !== false);
  const filesPlan = report.filesPlan || {};
  const filesPlanHolds = !!filesPlan.skipped || (['misdrawn', 'misnumbered', 'mislinked', 'drawnTwice'].every(list => (filesPlan[list] || ['not checked']).length === 0)
    && ['readShowsInTour', 'readingOrderFirst', 'weightNarrows'].every(check => filesPlan[check] === true));
  const regions = report.regions || {};
  const regionsHold = regions.skipped === 'no bulk passage' || (['cardless', 'evidenceless'].every(list => (regions[list] || ['not checked']).length === 0)
    && (!!regions.skipped || ['recordedAsBulk', 'claimsWhatItCovers', 'coveredFolded', 'coveredRead', 'toReadUnread', 'markReads'].every(check => regions[check] === true)));
  const phoneFrames = report.phoneFrames || {};
  const phoneFramesHold = ['notesBelowCode', 'sideways'].every(list => (phoneFrames[list] || ['not checked']).length === 0);
  const commits = report.commits || {};
  const commitsHold = !!commits.skipped || !!(commits.commitReachesFiles && commits.filesReachCommits && commits.linesMarkOneByOne && commits.linkAboveEachUnreadRun !== false && commits.nextUnreadKey);
  const unfold = report.unfold || {};
  const unfoldHolds = !!unfold.skipped || (unfold.afterOpening !== false && unfold.afterPicking !== false && (unfold.afterOpening || unfold.afterPicking) !== null);
  const moves = report.moves || {};
  const movesHold = !!moves.skipped || ['everyUnchangedLineMoved', 'linksToSource', 'opensSource', 'sourceMovedAway'].every(check => moves[check] === true);
  const references = report.references || {};
  const referencesHold = !!references.skipped || !!(references.named && references.opensChapter && references.reachesPassage);
  const evidence = report.evidence || {};
  const evidenceHolds = !!evidence.skipped || !!(evidence.named && evidence.focusMarked && evidence.reachesWhatItCarries && ['notesUnpanelled', 'termsFullWidth', 'passagesHoldCards', 'badgesWrong', 'termsMissing', 'sectionsNotListed', 'glossaryKept', 'termsNotInStrip', 'twinTerms', 'stripMissing', 'gridKept'].every(list => (evidence[list] || ['not checked']).length === 0));
  const heads = report.heads || {};
  const headsHold = !!heads.skipped || !!(heads.stamped && heads.rewrittenUnread && heads.marked && heads.announced && heads.untouchedCarried && heads.noteKeepsHead && heads.verdictRestamps);
  const catalogue = report.catalogue || {};
  const catalogueHolds = Object.values(catalogue.counted || {}).every(held => held === true) && (!!catalogue.skipped || !!catalogue.verdictTravels);
  const notes = report.notes || {};
  const notesHold = !!(notes.generalSaved && notes.generalExported && notes.generalKeepsFocus && notes.cardSaved !== false && notes.cardKeepsFocus !== false);
  const design = report.design || {};
  const designHolds = !!design.skipped || !!(design.sections && design.excerptsResolved && design.signOff && design.noCatalogue);
  const navigator = report.navigator || {};
  const navigatorHolds = !!navigator.skipped || !!(navigator.treeDrawn && navigator.collapseHides && navigator.openingReveals && navigator.roleNarrows && navigator.controlsStay && navigator.excludes && navigator.totalsInPlace && navigator.pillsStay && navigator.flattened && navigator.filtersPinned !== false && navigator.navigatorStays && navigator.paneBelowTopBar && navigator.widens && navigator.resets && navigator.riskEdges && navigator.picksAligned);
  const bulk = report.bulk || {};
  const bulkHolds = !!bulk.skipped || !!(bulk.barShown && bulk.issueKept && bulk.othersReviewed && bulk.folderRead && bulk.toastSays && bulk.selectionCleared && bulk.undone);
  const keys = report.keys || {};
  const keysHold = !!keys.skipped || !!(keys.jMoves && keys.kReturns && keys.chunkCursor && keys.chunkMarked && keys.markUndone && keys.issueNoted && keys.fieldLeft && keys.issueUndone && keys.helpOpens && keys.helpCloses && keys.advances && keys.xSelects && keys.escapeDeselects && keys.uNarrows && keys.gCycles && keys.arrowMoves && keys.arrowCollapses && keys.fFocusesList && keys.cFocusesCode && keys.commitKeys !== false && keys.commitFileKeys !== false);
  const markKey = report.markKey || {};
  const markKeyHolds = !!markKey.skipped || !!(markKey.firstStaysMarked && markKey.marksFirstUnreadChunk && markKey.marksInCurrentCommitFile !== false);
  const commitProgress = report.commitProgress || {};
  const commitProgressHolds = !!commitProgress.skipped || !!(commitProgress.readThroughFilesLooksDone !== false && (commitProgress.nothingCountedLooksUndone || ['not checked']).length === 0);
  const rechecks = report.rechecks || {};
  const rechecksHold = !!rechecks.skipped || ['announced', 'shownWithTheItem', 'summarised', 'exported'].every(check => rechecks[check] === true);
  const vanishedCommit = report.vanishedCommit || {};
  const vanishedCommitHolds = !!vanishedCommit.skipped || !!(vanishedCommit.stamped && vanishedCommit.vanishedCommitStillReads);
  const regiven = report.regiven || {};
  const regivenHolds = !!regiven.skipped || ['keyGivesAgain', 'buttonGivesAgain', 'buttonStillTakesBack', 'bulkGivesAgain'].every(check => regiven[check] === true);
  const saving = report.saving || {};
  const savingHolds = ['stillWritable', 'refusalAnnounced', 'laterWritesSaved', 'waitingAnnounced', 'retriedUntilSaved', 'waitingCleared', 'longIdFits'].every(check => saving[check] === true);
  const activity = report.activity || {};
  const activityHolds = ['standalone', 'keptLocally', 'ownerWritten', 'onlyActivity', 'fileNoted', 'viewerWritesNothing', 'refusalStops', 'bannerUnchanged', 'reviewsStillSave'].every(check => activity[check] === true) && activity.peekNoted !== false && activity.passageNoted !== false && activity.askNoted !== false;
  const map = report.map || {};
  const mapHolds = !!map.skipped || !!(map.readTileShown && map.readRowShown && map.hoursFall !== false && map.partTileShown);
  const pace = report.pace || {};
  const paceHolds = !!pace.skipped || !!(pace.paceShown && pace.bulkNamed && pace.timeLeftIsANumber && pace.mapAgrees !== false && pace.meterNamesTimeLeft && pace.recordsCopied);
  const pathTimes = report.pathTimes || {};
  const pathTimesHold = pathTimes.everyPathTimed !== false && (!!pathTimes.skipped || !!pathTimes.shortened);
  const pendingShown = report.pending || {};
  const ask = report.ask || {};
  const askHolds = !!ask.skipped || (['asked', 'dbWritten', 'neverReviews', 'shownAtOnce', 'answerStoodIn', 'storedLocally', 'shownAsText', 'inNotes', 'inRecords'].every(check => ask[check] === true)
    && ask.keepSet !== false && ask.decisionOffersAsk !== false && ask.findingOffersAsk !== false);
  const skeletonMotionShown = report.skeletonMotion || {};
  const skeletonMotionHolds = !!skeletonMotionShown.skipped || (skeletonMotionShown.pulsesSlowly === true && skeletonMotionShown.stillWhenMotionReduced === true);
  const codeStandInsShown = report.codeStandIns || {};
  const codeStandInsHold = !!codeStandInsShown.skipped || (codeStandInsShown.codeStoodIn === true && codeStandInsShown.standInsGoWithTheCode === true);
  const landedWithoutStandIns = !pendingShown.skipped || Object.values(report.routes).every(route => route.standIns === 0);
  const pendingHolds = !!pendingShown.skipped || ['unrailed', 'untoured', 'placeholderless', 'unnamedInOverview', 'progressUnmarked', 'unclaimedFiles', 'uncheckedUnsaid', 'unsaid', 'unskeletoned', 'unlabelled', 'unhidden', 'strayed'].every(list => (pendingShown[list] || ['not checked']).length === 0);
  const reload = report.reload || {};
  const placeHolds = !!(reload.place || {}).skipped || !!(reload.place && reload.place.returnsToPlace && reload.place.lostAddressRestored && reload.place.landsOnItem !== false);
  const arrivalsHold = !!(reload.arrivals || {}).skipped || !!(reload.arrivals && reload.arrivals.announcedOnce && reload.arrivals.overviewCountsBeforeReload);
  const revisionHolds = !!(reload.revision || {}).skipped || !!(reload.revision && reload.revision.revisedSaid && reload.revision.regiven);
  const hostReopen = reload.hostReopen || {};
  const hostReopenHolds = !!hostReopen.skipped || ['hostReopenReturns', 'lateCodeReturns', 'refusedStorageOpensAddress'].every(check => hostReopen[check] === true) && hostReopen.itemAddressedAsItUnloads !== false;
  const keptPlace = reload.keptPlace || {};
  const keptPlaceHolds = !!keptPlace.skipped || ['keptInStore', 'resumedFromStore', 'foundRecorded'].every(check => keptPlace[check] === true);
  const versionSwap = reload.versionSwap || {};
  const versionSwapHolds = !!versionSwap.skipped || (!!versionSwap.failing && versionSwap.failing.length === 0);
  const reloadHolds = placeHolds && hostReopenHolds && keptPlaceHolds && versionSwapHolds && arrivalsHold && revisionHolds && !!(reload.unsent || {}).sentOnce;
  const overview = report.overview || {};
  const overviewHolds = !!overview.skipped || ['chaptersRecounted', 'findingsRecounted', 'signOffShown', 'takenBackRecounted'].every(check => overview[check] === true);
  const commitNavigator = report.commitNavigator || {};
  const commitNavigatorHolds = !!commitNavigator.skipped || !!(commitNavigator.onlySelectedOpen && commitNavigator.crossesCommits && commitNavigator.verdictScoped !== false && commitNavigator.chevronOpensWithoutSelecting && commitNavigator.wholeShowsAll && commitNavigator.oneShowsOne && commitNavigator.longLinesCut !== false);
  const touch = report.touch || {};
  const touchHolds = !!touch.picksShown;
  const findings = report.findings || {};
  const findingsHold = !!findings.skipped || !!(findings.listed && findings.narrowed && findings.peeksAtItsFinding && findings.opensItsFinding);
  const readiness = report.readiness || {};
  const readinessHolds = !!(readiness.gatesMatch && readiness.designTurns !== false && readiness.chipFollows && readiness.highRiskOpens !== false);
  const diagrams = report.diagrams || {};
  const tracesHold = !diagrams.tracing || !!diagrams.tracing.skipped || !!(diagrams.tracing.traces && diagrams.tracing.clears);
  const diagramsHold = !!diagrams.skipped || (Object.values(diagrams.problems || { none: ['not checked'] }).every(found => !found.length) && tracesHold && diagrams.linkOpens !== false);
  const peek = report.peek || {};
  const peekHolds = !!peek.skipped || !!(peek.opensInPlace && peek.popoverInView && peek.markFollows && peek.escapeCloses && peek.outsideCloses);
  const restore = report.restore || {};
  const restoreHolds = !!restore.skipped || !!(restore.left && restore.landsWhereItLeads && restore.restores && restore.newViewAtTop);
  const marks = report.marks || {};
  const marksHold = !!(marks.unfilled && !marks.unfilled.length && !marks.unmarked.length && !marks.offTheLine.length && marks.outstandingLinked && marks.railMarked);
  const passages = report.passages || {};
  const passagesHold = !!passages.skipped || !!(passages.verdictCarried && passages.landsOnPassage && passages.bannerCountsOnce !== false);
  const mergedFindings = report.mergedFindings || {};
  const mergedFindingsHold = !!mergedFindings.skipped || ['namesEachMember', 'noCardForAMember', 'showsDisagreement', 'listedInNotes'].every(check => mergedFindings[check] === true);
  const layout = report.layout || {};
  const layoutHolds = !!layout.pageScrollbarShown && ['crampedCode', 'overgrownCode', 'needlessScrolls'].every(list => (layout[list] || ['not checked']).length === 0);
  const phone = report.phone || {};
  const phoneHolds = !!phone.topBarOneLine && ['filtersFolded', 'filtersUnfold', 'filtersBelowTopBar', 'itemBelowBars', 'peeksInline', 'peekCloses', 'peekedCardsUnedged', 'peekTextFullWidth', 'invariantTextFullWidth', 'commasStayWithTheirItem'].every(check => phone[check] !== false);
  const symbols = report.symbols || {};
  const symbolsPhone = symbols.phone || {};
  const symbolsHold = !!symbols.skipped || (['linked', 'looksLikeCode', 'holdsDefinition', 'pageStill', 'usesListed', 'escapeRefocuses', 'useOpens', 'definitionLands', 'landingStaysLit', 'landingClearsOnInput'].every(check => symbols[check] === true)
    && ['lineNumberMarks', 'selectingOpensNothing', 'outsideLinksItsLine', 'foldedDefinitionLands'].every(check => symbols[check] !== false)
    && ['inlineInRow', 'codeKeepsItsLook', 'noSidewaysScroll', 'closesWithItsRow'].every(check => symbolsPhone[check] === true));
  const context = report.context || {};
  const contextInFiles = context.files || {};
  const contextHoldsInFiles = !context.files || ((!contextInFiles.offered || ['blockShown', 'nothingElseUnfolds', 'outlined'].every(check => contextInFiles[check] === true))
    && (!contextInFiles.wholeFileOffered || ['wholeFileUnfolds', 'foldsBack'].every(check => contextInFiles[check] === true))
    && ['namesListed', 'namePeeks', 'identifierPeeks'].every(check => contextInFiles[check] === true)
    && ['keepsMarkRuns', 'absentWhenShown'].every(check => contextInFiles[check] !== false));
  const contextHolds = !!context.skipped || (contextHoldsInFiles && context.absentWhenShown !== false && ['offered', 'blockShown', 'nothingElseUnfolds', 'outlined', 'scrolledBelowBar', 'wholeFileUnfolds', 'foldsBack', 'namesListed', 'tabReachesNames', 'namePeeks'].every(check => context[check] === true) && ['claimsOnlyItsLines', 'tourDrawsNoMarkRun', 'wholeFileDrawsNoMarkRun'].every(check => context[check] !== false));
  const pins = report.pins || {};
  const pinsHold = !!pins.skipped || (['opensTestsPart', 'listed', 'marked', 'unpinnedFlagged', 'headed'].every(check => pins[check] === true)
    && ['verdictTravels', 'testsViewListsUnpinned'].every(check => pins[check] !== false));
  const firstUses = report.firstUses || {};
  const firstUsesHold = !!firstUses.skipped || (['listed', 'onlyAtFirstUse'].every(check => firstUses[check] === true) && firstUses.strips > 0
    && ['explained', 'linksItsOwner', 'helperPeeks', 'routineShowsDeclaration', 'fixtureLinksItsPassage'].every(check => firstUses[check] !== false));
  const families = report.families || {};
  const handDrawnFigure = report.handDrawnFigure || {};
  const handDrawnFigureHolds = !!handDrawnFigure.skipped || handDrawnFigure.strokesKeepTheirWidth === true;
  const returnMark = report.returnMark || {};
  const returnMarkHolds = !!returnMark.skipped || ['leftForFile', 'markedOnReturn', 'noteDrawsNoEdge', 'markClears'].every(check => returnMark[check] === true);
  const familiesHold = !!families.skipped || ['fullWidth', 'summarised', 'everyCase', 'firstInFull', 'laterHeaded', 'differingShown', 'firstBeside', 'differencesMarked', 'valuesChecked', 'valueLights', 'valueDims', 'valueToggles', 'toggleOutlastsHover', 'toggleClears', 'goesToCase', 'foldExpands', 'wholeTest', 'foldedReadWithFirst', 'oneReadClaimsEveryCase', 'notedInFiles', 'markedInFiles'].every(check => families[check] === true) && families.oneValueAtATime !== false;
  report.ok = hostedLayoutHolds(report.hosted) && skeletonMotionHolds && codeStandInsHold && landedWithoutStandIns && familiesHold && returnMarkHolds && handDrawnFigureHolds && firstUsesHold && pinsHold && contextHolds && symbolsHold && askHolds && pendingHolds && reloadHolds && framesHold && filesPlanHolds && regionsHold && phoneFramesHold && placementHolds && passagesHold && mergedFindingsHold && rechecksHold && vanishedCommitHolds && regivenHolds && savingHolds && activityHolds && mapHolds && paceHolds && pathTimesHold && overviewHolds && commitProgressHolds && markKeyHolds && layoutHolds && peekHolds && restoreHolds && marksHold && phoneHolds && touchHolds && navigatorHolds && bulkHolds && keysHold && commitNavigatorHolds && diagramsHold && catalogueHolds && notesHold && designHolds && findingsHold && readinessHolds && headsHold && evidenceHolds && referencesHold && commitsHold && unfoldHolds && movesHold && !report.errors.length && !report.refusedShots.length && !report.overflow.length && !missing.length && Object.keys(report.routes).length > 0 && coverageHolds;
  if (missing.length) report.incomplete = missing;
  console.log(JSON.stringify(report, null, 1));
  process.exitCode = report.ok ? 0 : 1;
}

if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 2; });

module.exports = { captureViewport, captureWholePage, hostedLayout, hostedLayoutHolds, serveHosted, swapHost };
