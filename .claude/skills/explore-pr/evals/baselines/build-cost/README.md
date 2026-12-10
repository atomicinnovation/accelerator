# Build cost baseline

What four past builds of a deck cost, per pass, as `scripts/build_cost.py`
reports them. Later changes to how decks are built are judged against these
figures.

| Build | PR | Kind | Session | Total | Reading passes | Reading turns per pass | Reading $ per 1,000 lines |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 258-1 | 258 | first build | `afe7c9ce` | $151.73 | 3 | 59.3 | $5.58 |
| 250-1 | 250 | first build | `95bbc373` | $162.65 | 2 | 89.5 | $20.72 |
| 250-2 | 250 | rebuild | `d2abc610` | $153.98 | 3 | 56.7 | $13.82 (A and B only) |
| 264-2 | 264 | rebuild | `0fcd6e34` | $187.49 | 5 | 55.0 | unknown |

## How the figures were made

Each build is `build_cost.py <session> --json`, run on the local Claude Code
transcript of the session that built it, with the window the explore-pr
cost report used: from the `/explore-pr` invocation to the user's next
request. `baseline.json` keeps each build's window, the workspace copy given
as `--workspace`, and the script's output: figures and the passes' own
short descriptions, never prompts or file contents.

- Dollars are list prices, with `claude-fable-5-2` priced as Opus. They
  are estimates, not billed amounts.
- 250-1 ran in a session that had done other work first, so its main
  session re-reads that earlier context, and costs more than a build alone
  would.
- The totals round to the cost report's: $151.7, $162.7, $154.0 and
  $187.5.

## Changed lines are approximate

A pass's changed lines are the lines `data/diff.json` changes in the paths
its `content/files-<pass>.json` lists. The workspaces that survive were
rebuilt after these builds:

- `explore-pr-258` is at head `ff818d3e`, later than 258-1's.
- `explore-pr-250` is at head `9716de6`, from a later build whose passes
  were split differently. It has no `files-c.json`, so 250-2's pass C has
  no lines and its reading figure covers passes A and B alone.
- #264 has no surviving workspace, so its changed lines are unknown.

The total's changed lines are the whole pull request's at the workspace's
head. Treat every cost per 1,000 lines here as approximate. Builds that
write `briefs/bundle-<pass>.json` record their passes' changed lines
exactly.

## Targets

A change to how passes are briefed is judged against 258-1:

- reading passes, production and tests together, cost at least 50% less per
  1,000 changed lines: at most $2.79, against $5.58;
- passes average 25 turns or fewer, against 59.3.

## The measured rebuild of #258

`pr-258-rebuild.json` measures one rebuild of #258 with per-pass bundles,
the compact contract and a tests-and-records pass after each reading pass,
in the same three chapter groups as 258-1. Its passes ran as headless
sessions, gathered as one session's subagents and costed with
`build_cost.py`. It holds both cost reports (Sonnet tests passes, and the
Opus control on groups a and b), the goals against 258-1, and
`compare_passes.py`'s measures and verdict.
