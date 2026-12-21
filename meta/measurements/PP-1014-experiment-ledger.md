# PP-1014 experiment ledger

Every iteration of every PP-1014 improvement loop is recorded here: its
hypothesis, predicted saving and falsifier, the experiment's run IDs per
arm, the decision with its measured saving and, for a merged change, the
post-merge comparison. The ledger also records each gate change, each stage
or loop closed below target and each child abandoned by the user's
decision. The comparisons and measured savings come from PP-1020's CI
timing tool; this ledger only records them.

Append entries to the section for their kind, copying the kind's template
below and filling in every field. In a Gate change entry, replace each
list field's placeholder with nothing and its example with your items, one
sub-bullet each on a single line however long, every test as its reference
text and every check as its key text from `PP-1014-baseline-inventory.json`;
or replace both with `none` after the colon.

## Templates

### Iteration

```markdown
#### <experiment slug>: <one-line summary>

- **Loop or stage**: <the improvement loop or pipeline stage>
- **Hypothesis**: <what the change does and why it should save time>
- **Predicted saving**: <the saving expected, per job and stratum>
- **Falsifier**: <the measurement that would show the hypothesis wrong>
- **Experiment slug**: <slug of the ci-experiment/<slug>/<arm>/<attempt>
  branches>
- **Base commit**: <the main commit both arms were pushed from>
- **Run IDs per arm**:
  - baseline: <run IDs>
  - candidate: <run IDs>
- **Decision**: <accepted, rejected or pending, from the CI timing tool's
  comparison>
- **Measured saving**: <the saving the CI timing tool measured>
- **Pull request**: <the pull request that merged the change, or none>
- **Post-merge comparison**: <the CI timing tool's comparison after merge,
  or not merged>
- **Status**: <open, or complete once the decision and, if the change
  merged, the post-merge comparison are recorded>
```

### Gate change

```markdown
#### <gate>: <one-line summary>

- **Gate**: <the gate changed or removed>
- **Replaced by**: <what replaces it>
- **Baseline references removed**: <one item a line, `<reference>
  everywhere` or `<reference> in <pipelines>`, or none>
  - test:unit:tasks|macos|tests/unit/tasks/test_example.py::test_one in pull request
- **Baseline references replaced**: <one item a line per replacement,
  `<reference> by <replacement reference> everywhere` or `... in
  <pipelines>`, or none>
  - test:integration:example|ubuntu|example%20one by test:unit:tasks|ubuntu|tests/unit/tasks/test_example.py::test_two everywhere
- **Lanes removed from a pipeline**: <one item a line, `<leaf>|<os> on
  <every run|some runs> everywhere` or `... in <pipelines>`, or none>
  - test:unit:tasks|macos on some runs in pull request
- **Baseline checks removed**: <one item a line, `<check key>
  everywhere` or `<check key> in <pipelines or scheduled workflow
  files>`, or none>
  - ubuntu|task|lint:example in pull request
- **Baseline checks moved**: <one item a line per destination, `<check
  key> to <pipeline or scheduled workflow file> on <os>`, or none>
  - ubuntu|task|lint:example to runtime-pin-guard.yml on ubuntu
```

### Closure below target

```markdown
#### <stage or loop>: closed below target

- **Stage or loop**: <the stage or loop the user closed>
- **Target**: <its target>
- **Achieved**: <what was achieved>
- **Shortfall**: <the difference between the target and what was achieved>
```

### Abandoned child

```markdown
#### <work item>: abandoned

- **Work item**: <the child work item>
- **Reason**: <why it was abandoned>
- **User decision**: <the user's decision, and when it was made>
```

## Iterations

## Gate changes

## Closures below target

## Abandoned children
