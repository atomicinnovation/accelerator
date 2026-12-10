# Custom views

Pictures carry this page. The figure kinds in `reference/content-model.md`
(dependency graph, sequence diagram, tree, matrix, timeline,
comparison) draw most of what a PR
needs, and every chapter opens with them. A custom view is the next step up:
a picture the reviewer can operate. What makes a page worth opening is usually
a view only this PR could have: a simulator of its decision procedure, a
stepper through its protocol, a state machine, a before/after explorer for its
data format. Build one or two per PR when the change has a mechanism a
reviewer must otherwise model in their head. Do not build one for a change
that is mostly wiring; static figures serve it better.

## Choosing one

| The PR changes… | A view that helps |
|---|---|
| A decision procedure (what to keep, retry, allow, route) | A simulator: inputs on one side, every item's fate and the rule that decided it on the other |
| A protocol or lifecycle across processes | A sequence stepper: a `sequence-diagram` redrawn with one more message per step, with the lock or state held at each |
| A state machine | An interactive `state-machine`: press an event, see the state it leads to marked, with the guard and the code |
| A data format, schema or migration | A before/after explorer: a sample record, transformed step by step |
| Configuration, flags or a permission matrix | A matrix: every combination, the resulting behaviour, the code that decides it |
| Performance-sensitive paths | A chart of the measurements the PR records, with the budget marked |

Agree the choice with the user before building, as part of agreeing the
page's shape.

## The extension API

A view is a script in `<workspace>/views/`. The build inlines it after the
page's own script. It registers itself:

```js
(() => {
  const ExplorePR = window.ExplorePR;
  if (!ExplorePR) return;
  ExplorePR.registerView({
    id: 'retry-sim',                // the hash route: letters, digits, hyphens
    title: 'Retry simulator',       // rail label
    group: 'Interact',              // Start | Read | Interact | Decide | Reference
    render(api) { return `<div class="view-head">…</div>…`; },  // HTML string
    mount(root, api) { /* bind events after the HTML is in the page */ },
  });
})();
```

A view without a `group`, or with one the rail does not have, sits in
Interact.

`api` (also `ExplorePR.api`) exposes the page's own building blocks, so a
view looks and behaves like the rest of the page:

| Member | Use |
|---|---|
| `content`, `diff` | The assembled content model and the diff (`diff` may be null while it loads) |
| `figure(spec)` | A `matrix`, `tree` or `timeline`, written as its notation's reference says, rendered as HTML at once, so a view can draw one from the state it computes |
| `diagram(spec)`, `drawInto(element, spec)` | Any diagram the kit draws, laid out in the page from a spec the view computes (see "Drawing a diagram from state") |
| `md(text, inline)`, `esc(text)` | Markdown and HTML escaping. A passage, chapter, decision, invariant or abstraction named in the text becomes a link; each but an abstraction carries a mark showing the reviewer's verdict on it, and a decision, invariant or abstraction opens in place |
| `refreshMarks(element)` | Paints the verdict marks in HTML the view put in the page after `mount`; until then they stay hidden |
| `codeSlice(path, start, end, side)` | A highlighted diff slice with links to the file view |
| `locBtn(path, line)`, `whereBtn('path:line')`, `testRef('path::name')` | Links that open the file view at a line |
| `sevChip(level)`, `fmt(n)`, `plural(n, word)` | Chips and numbers in the page's style |
| `ctl(target, kind, meta)` | A review control whose verdict and note are saved and appear in Your notes |
| `store` | The review store (`store.get(target)`) |
| `rerender()`, `openFile(path, line)` | Navigation |
| `passages()` | Every passage, in reading order |
| `passageAt(path, side, line)` | The passage that owns a changed line (`side` is `new` or `old`), or `null` |
| `frameOf(id)` | The tour's frame holding a passage: `{ file, part, passages, first, last }`, with `passages` its ids and `first`/`last` their positions in the chapter |

`ExplorePR.registerKind(name, { label, opts: [[value, label, tone]] })` adds a
review-control vocabulary (tones: `ok`, `warn`, `bad`, `info`, `none`).

`ExplorePR.registerPassageExtra({ id, render(passage, api, view), mount?(element, passage, api) })` draws below the control in every passage's margin note, and `ExplorePR.registerFrameExtra({ id, render(frame, api, view) })` in the head of every frame, in the tour and in All files alike; `view` is `tour` or `files`, since the two draw a file's folds differently. A frame of All files is the whole file: its `passages` are every passage of the file in file order, its `part` is `null`, and its `data-view` is `files`. `render` returns HTML, or nothing to draw nothing; `mount` binds events once the note is in the page. In the tour a frame is `<section class="frame" data-frame-file>`, a passage's segment `<div class="segment" data-passage>` holding `.margin-note` and `.code`, a fold `tr.gap button[data-unfold]`, and lines read in another frame `tr.gap[data-elsewhere]`.

Use the page's CSS classes: `view-head`, `eyebrow`, `lede`, `panel`,
`section`, `stack`, `row`, `grid-2`, `chip c-ok|c-warn|c-bad|c-info`, `btn`,
`btn primary`, `field`, `table-wrap` with `table.data`, `listing`, `report`,
`ruler`. Colours come from the page's tokens (`var(--ok)`, `var(--bad)`,
`var(--accent)`, `var(--ink-3)`), so a view works in light and dark themes.
The shell is a starting point, not a cage. When a view needs more, copy
`assets/page.html` to `<workspace>/page.html` and change it; the build uses the
workspace copy.

## Drawing a diagram from state

A view can draw any kit diagram from a spec it builds as the reviewer
steps or changes inputs: the current state of a state machine marked
`new`, the path a simulated request took toned `ok`, a sequence that
grows by one message per step. Write the spec as that kind's notation
reference says.

```js
mount(root, api) {
  const show = () => api.drawInto(root.querySelector('#machine'), specFor(state));
  root.querySelector('#next').addEventListener('click', () => { state = next(state); show(); });
  show();
}
```

- `api.drawInto(element, spec)` lays the diagram out and puts the finished
  figure in the element. Layout takes a moment, so it returns a promise;
  `render` gives the element its place and `mount` fills it.
- `api.diagram(spec)` returns a promise of the figure's HTML, for a view
  that places it itself.
- A spec with a problem is not drawn: its place says what is wrong, in the
  words the build would use.
- Keep the same `id` from one drawing to the next, and mark what changed
  with `status` and `tone` so the reviewer's eye is led to it.
- A page whose views call either one carries the layout engine, which adds
  about 1.9 MB. The build includes it only then. A view that needs only a
  `matrix`, `tree` or `timeline` should use `figure(spec)` and stay small.
- The smoke check waits for every such diagram and puts it through the
  kit's checks, as it does the page's own.

## Making a model trustworthy

A simulator that disagrees with the code is worse than none. The PR 170 one
earned its place this way:

1. **Specify before building.** A reading pass writes `content/specs/<name>.md`
   from the code: every constant with its value and source line, the input
   space, the decision rules as tables, the order of effects, the report, and
   named scenarios with expected outcomes (`examples/prune-simulator-spec.md`).
2. **Keep the engine pure.** Separate `run(state) → decisions` from the DOM and
   export it (`window.__simEngine` in `examples/prune-simulator.js`), so node
   can test it without a browser.
3. **Test it against the scenarios.** Every scenario's expected outcome is an
   assertion. When one fails, read the code before changing either side. In
   PR 170 the engine was right and the spec had missed that removing the last
   tree also orphans its lock (`tree/prune.rs:540`, `:569`); the scenario was
   corrected, not the engine.
4. **Show the reasoning.** Every decision carries the rule that made it, a
   source line that opens the file view, and a trace of the checks. Each
   scenario states what the code should do and whether the model agrees.
5. **Say what it is.** The view's lede says it is a model, and that the code
   wins where they differ.

`examples/prune-simulator.js` is the complete PR 170 simulator: a pure engine,
13 scenarios, editable inputs, a claim-age ruler on a log scale, per-entry
traces, and "keep the result" to step time forward. Read it as a pattern, not
a template; another PR's view will look different.
