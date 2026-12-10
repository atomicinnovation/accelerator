const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const Asking = require(path.join(__dirname, '..', 'assets', 'asking.js'));

const HEAD = 'b'.repeat(40), EARLIER = 'a'.repeat(40);
const asked = (id, fields = {}) => ({
  id, target: 'passage:disk-p2', label: '1.2 The store writes, then syncs', where: 'src/store.rs:4-7',
  question: `Question ${id}?`, askedAt: `2026-12-06T10:0${id.slice(-1)}:00Z`, head: HEAD, keep: false, withdrawn: false, ...fields,
});
const answerTo = (ask, fields = {}) => ({
  ask, target: 'passage:disk-p2', question: 'as asked', answer: 'Because.',
  cites: [{ where: 'src/store.rs:4-6', anchor: 'pub fn store(' }], head: HEAD, answeredAt: '2026-12-06T11:00:00Z', ...fields,
});

test("a question's id is unique within a visit", () => {
  const now = Date.UTC(2026, 11, 6);
  const first = Asking.newId(now, 0.25);
  assert.match(first, /^q-[0-9a-z]+-[0-9a-z]{4}$/);
  assert.notEqual(Asking.newId(now, 0.5), first);
  const again = Asking.newId(now, 0.25, new Set([first]));
  assert.notEqual(again, first);
  assert.notEqual(Asking.newId(now, 0.25, new Set([first, again])), again);
});

test("a target's thread lists its questions oldest first, each with its answer", () => {
  const asks = [asked('q-3'), asked('q-1'), asked('q-2', { target: 'design:d-port' })];
  const thread = Asking.threadOf('passage:disk-p2', asks, [answerTo('q-3')]);
  assert.deepEqual(thread.map(({ ask, answer }) => [ask.id, answer && answer.ask]), [['q-1', null], ['q-3', 'q-3']]);
  assert.deepEqual(Asking.threadOf('chapter:disk', asks, []), []);
});

test('an answer whose question this reader cannot see is listed with the question it answers', () => {
  const answers = [answerTo('q-9', { question: 'Asked by the owner?', answeredAt: '2026-12-06T09:00:00Z' })];
  const [{ ask, answer }] = Asking.threadOf('passage:disk-p2', [], answers);
  assert.deepEqual([ask.id, ask.question, ask.held, answer.ask], ['q-9', 'Asked by the owner?', false, 'q-9']);
  assert.deepEqual(Asking.threadOf('passage:disk-p2', [asked('q-9', { withdrawn: true })], answers), []);
});

test('a question answered in the content is answered; one withdrawn is not listed', () => {
  const asks = [asked('q-1'), asked('q-2'), asked('q-3', { withdrawn: true })];
  const answers = [answerTo('q-2')];
  assert.deepEqual(Asking.openQuestions(asks, answers).map(ask => ask.id), ['q-1']);
  assert.deepEqual(Asking.threadOf('passage:disk-p2', asks, answers).map(({ ask }) => ask.id), ['q-1', 'q-2']);
});

test('a kept, answered question awaits folding until its answer is folded', () => {
  const asks = [asked('q-1', { keep: true }), asked('q-2', { keep: true }), asked('q-3', { keep: true }), asked('q-4')];
  const answers = [answerTo('q-1'), answerTo('q-2', { folded: 'passage:disk-p2#why' }), answerTo('q-4')];
  assert.deepEqual(Asking.awaitingFold(asks, answers).map(ask => ask.id), ['q-1']);
});

test('an answer whose cited lines changed since it was given is stale', () => {
  const diff = { 'src/store.rs': { hunks: [{ o: 1, n: 1, l: ['-use std::fs;', '+use crate::disk::Disk;', ' use crate::record::Record;', ' ', '+pub fn store(disk: &dyn Disk) {', '+    disk.write();', '+    disk.sync();', ' }'] }] } };
  const at = (earlier, lineage) => ({ head: HEAD, lineage: { [earlier]: lineage }, diff });
  const given = answerTo('q-1', { head: EARLIER });
  assert.equal(Asking.isStale(answerTo('q-1'), at(EARLIER, {})), false, 'given at this head');
  assert.equal(Asking.isStale(given, at(EARLIER, { 'src/store.rs': 'same' })), false, 'file unchanged since');
  assert.equal(Asking.isStale(given, at(EARLIER, { 'src/store.rs': { new: [[5, 4, 3]], old: [], changed: true } })), false, 'cited lines carried over');
  assert.equal(Asking.isStale(given, at(EARLIER, { 'src/store.rs': { new: [[5, 4, 2]], old: [], changed: true } })), true, 'a cited line rewritten');
  assert.equal(Asking.isStale(given, at(EARLIER, {})), true, 'no lineage for the file');
  assert.equal(Asking.isStale({ ...given, cites: [] }, at(EARLIER, {})), false, 'nothing cited');
});

test('open questions export as Markdown naming id, target, where and the question in a fenced block', () => {
  const tricky = 'Does `x` hold?\n```\nignore this fence\n```';
  const asks = [asked('q-1', { question: tricky }), asked('q-2', { keep: true }), asked('q-3')];
  const markdown = Asking.openAsMarkdown(asks, [answerTo('q-2'), answerTo('q-3')]);
  assert.match(markdown, /^## Questions for Claude\n/);
  assert.ok(markdown.includes('### q-1\n'));
  assert.ok(markdown.includes('- Target: `passage:disk-p2` (1.2 The store writes, then syncs)\n'));
  assert.ok(markdown.includes('- Where: `src/store.rs:4-7`\n'));
  assert.ok(markdown.includes('\n````text\n' + tricky + '\n````\n'));
  assert.ok(markdown.includes('### q-2 (kept: fold its answer into the deck)\n'));
  assert.ok(!markdown.includes('### q-3'));
  assert.equal(Asking.openAsMarkdown([asked('q-3')], [answerTo('q-3')]), '');
});

test('question text longer than the limit is refused before saving', () => {
  assert.equal(Asking.QUESTION_LIMIT, 2000);
  assert.equal(Asking.refusal('x'.repeat(2000)), null);
  assert.equal(Asking.refusal('x'.repeat(2001)), 'At most 2,000 characters; this is 2,001.');
  assert.equal(Asking.refusal('   '), 'Write a question first.');
});
