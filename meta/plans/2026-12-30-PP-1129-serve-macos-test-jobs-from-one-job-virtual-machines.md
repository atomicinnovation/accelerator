---
type: "plan"
id: "2026-12-30-PP-1129-serve-macos-test-jobs-from-one-job-virtual-machines"
title: "Serve macOS Test Jobs from One-Job Virtual Machines Implementation Plan"
date: "2026-12-30T15:30:20+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "ready"
work_item_id: "work-item:PP-1129"
parent: "work-item:PP-1129"
derived_from: ["codebase-research:2026-12-30-PP-1129-macos-jobs-in-one-job-virtual-machines"]
relates_to: ["work-item:PP-1014"]
tags: ["ci", "security", "github-actions", "macos", "runners"]
reviewer: "Toby Clemson"
revision: "74e36d7e252a7d89421f01db991515a2202f95e6"
repository: "accelerator"
last_updated: "2027-01-01T21:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Serve macOS Test Jobs from One-Job Virtual Machines Implementation Plan

## Overview

The maintainer's Mac runs macOS test jobs for the maintainer's own pull
requests. Each job gets a new virtual machine (VM) that is deleted after it. The
walls around the VM are proved first, with no link to GitHub. Then one job runs
beside the normal ones and decides nothing. Only then can a Mac result count.

The code for the timing tools, the choosing job and the start check needs no
machine. It can be built and merged while the walls are proved.

**Nothing is installed and no setting is changed until the maintainer approves
this plan.**

30 December 2026: the maintainer approved this plan in its short version, F1:
`test-unit` only at first, one VM and a trial of three commits.

### Names

| Here | In the work item |
| --- | --- |
| Stage 1, walls | stage 2 |
| Stage 2, trial | stage 3 |
| Stage 3, use | stage 4 |
| Phases A to F | the code, in six pull requests |
| The steps by name | what only the maintainer can do |

"The Mac", "host", "registrar", "keeper", "switch", "choosing job", "watcher",
"start check" and "rehearsal pull request" mean what the item says.

The steps had numbers at first, and older documents still use them. So do the
first 48 entries of the Decision Log below.

| Old name | New name | What it is |
| --- | --- | --- |
| U1 | approve-plan | Approve the plan and answer the questions |
| U2 | accept-licences | Step 1 of 7 |
| U3 | create-account | Step 2 of 7. It makes the account and its volume |
| U4 | install-programs | Step 3 of 7 |
| U5 | make-base-image | Step 4 of 7 |
| U6 | make-job-image | Step 5 of 7. It also starts the keeper |
| U7 | test-walls | Step 6 of 7 |
| U8 | decide | Step 7 of 7 |
| U9 | start-trial | Later: agree to the trial and start it |
| U10 | rehearse-failures | Later: the rehearsal with the Mac |
| U11 | approve-use | Later: agree to the use and merge the final wiring |
| U12 | renew-job-image | Later: the monthly job image |
| upgrade | upgrade-programs | At any time |
| escape | emergency-stop | At any time |
| remove | remove-everything | At any time |

## Current State Analysis

The research document has the evidence. What shapes this plan:

- The three macOS test jobs are matrix legs that hold `actions: write`
  (`.github/workflows/main.yml:20`, `:113`, `:219`).
- `ci-passed` accepts only `success` from every job that it needs
  (`main.yml:941`). What it needs, `prerelease` must need too
  (`test_qualification.py:564`).
- GitHub skips a job when a job above it was skipped. `prerelease` has no status
  function, so a skipped job above it silently stops the release.
- A failed pre-job script does not stop `if: always()` steps. All three jobs
  have such steps.
- Softnet lets a VM reach the host on every port by default, and it names the
  host as the VM's name server.
- A person with write access can push to the maintainer's branch. If the
  maintainer then reopens or edits the pull request, the event names only the
  maintainer. So the check must also ask who pushed.
- A normal macOS account is in the group `staff`, which may look into other
  people's home folders.
- The timing tools drop the new label silently in some places and count it in
  others. The experiment tools count it as macOS.
- The fork approval setting is already `all_external_contributors`.

## Desired End State

When the maintainer runs one start command, the unit test job of the
maintainer's pull requests starts on the Mac within about two minutes. Later the
integration and E2E jobs do too. When the Mac is off, asleep or gone, the jobs
run on GitHub's machines without anyone's help. No job can reach the host, the
home network or another VM, and none leaves anything behind.

It is verified by the acceptance criteria of PP-1129. The table "Where each
criterion is met" below maps them.

### Key Discoveries:

- One GitHub-hosted macOS job can be both the normal choice and the way back. It
  runs unless the watcher says `passed` or `failed`. A crash of the watcher
  therefore leads to GitHub's machine, not to a lost job.
- A watcher in the same run needs only `actions: read`. A watcher on `main`
  would need `actions: write` and would cancel healthy jobs.
- `tart exec -i` passes standard input into a VM without a network. The runner
  reads its configuration from a variable and removes it before the job starts.
- YAML anchors pass our `actionlint`, so two jobs can share one list of steps.

## Decisions

The coordinator accepted these defaults on 30 December 2026. The maintainer can
change them when approving the plan.

| Question | Answer |
| --- | --- |
| Whose pull requests | Only the maintainer's, those of agents that use this account included |
| Jobs on `main` | No |
| VMs | One in the trial, two in use |
| Tool | Tart 2.43.0 with Softnet 0.26.0 |
| Account | A separate one, not an administrator and not in `staff` |
| Internet from a VM | Open. Private, shared and link-local ranges, the host, other VMs and IPv6 are closed |
| Right to register | The maintainer's existing GitHub sign-in |
| PP-1014 | Gets a dated note after the approval |

This plan decides the rest:

| Question | Decision | Why |
| --- | --- | --- |
| Installer | The published archives, with pinned SHA-256 sums, in a folder that only root can change. **Not Homebrew** | Homebrew's folder belongs to the maintainer's account, and Homebrew upgrades by itself. A program that starts with root rights must not change like that |
| Softnet's root right | The set-user-ID bit, and only the VM account may run it. No sudo rule | The right covers one file. A sudo rule needs a policy file and is easier to widen by mistake |
| Name lookups | The image uses two public resolvers. The host's port 53 is closed | The host's resolver can answer for home and VPN names |
| Language and place | Python with the standard library only, in `tasks/mac_vm/`. No new shell file | The repository keeps two shell files. One language, one test lane |
| What runs on the Mac | A copy in `/opt/ci-vm`, owned by root, with its own pinned Python | An agent that edits a workspace must not change the program that guards the Mac |
| Watcher | A job in the same run | See Key Discoveries |
| Caches in the VM | None: no tool cache, no cargo cache, no other. The trial measures the time | A job then starts from the image, the commit and pinned downloads alone. GitHub enforces it with `cache-mode: none` |
| Who is allowed | GitHub's account numbers | An account name can change hands |
| The label | One for each run and job: `accelerator-mac-vm-<run id>-unit` | A runner can then take only the one job it was made for. With one shared label, an old job that was moved could take the next runner |
| Where the VMs live | A disk volume of their own, with a limit of 150 GB and outside Time Machine | Backup snapshots would keep deleted VMs, and a fault could fill the Mac's disk |
| First job | `test-unit` only | It is 25 of the 41 macOS minutes of a run |

## What We're NOT Doing

- No job of a push, a schedule or a release. No `smoke-runtime`.
- No pull request of another person or a bot.
- No ready-made image with a public password. No `--dir`, bridged or host
  networking, screen sharing or VM socket shared with the host.
- No GitHub App, no new secret and no token on disk.
- No automatic start after a restart of the Mac.
- No list of allowed internet addresses. That comes before anyone else's pull
  requests, if ever.
- No change to `CLAUDE.md`.

## The design in one place

### On the Mac

```text
maintainer's account                 VM account "ci-vm"
--------------------                 ------------------
registrar                            keeper
  reads the switch                     owns /opt/ci-vm/run/keeper.sock
  finds a waiting, allowed job         clones the image, starts the VM
  asks the keeper for a VM  ------->   answers "ready"
  registers a one-job runner           passes the configuration by
  sends its configuration   ------->     standard input to the VM
  reads the result from GitHub         waits, at most 60 minutes
                                       stops and deletes the VM
```

- `/opt/ci-vm` belongs to root. Only `/opt/ci-vm/run` belongs to `ci-vm`, for
  the socket.
- The keeper asks the system for the account at the other end of the socket. It
  serves only the maintainer's. The registrar checks that the other end is
  `ci-vm`.
- The registrar treats the keeper's answers as untrusted. They are single lines
  of at most 4 KB with fixed words. Nothing in them is run, printed raw or used
  as a path.
- The registrar uses `gh api`. It never reads the token itself. The
  configuration stays in memory, from the answer of `gh` to the socket.
- The keeper alone calls Tart, in one module, `tart.py`.

### The network rules

`network_rules.py` holds the list. The keeper refuses to start a VM without it.

```text
0.0.0.0/8        10.0.0.0/8       100.64.0.0/10    127.0.0.0/8
169.254.0.0/16   172.16.0.0/12    192.0.0.0/24     192.0.2.0/24
192.88.99.0/24   192.168.0.0/16   198.18.0.0/15    198.51.100.0/24
203.0.113.0/24   224.0.0.0/4      240.0.0.0/4      @host   @peers
```

The keeper adds the home connection's own public address at each VM start, read
once from a public service and never written down. If it cannot be read, no VM
starts. IPv6 is dropped by Softnet, and the image switches it off as well.

A VM starts only with these switches: `--no-graphics`, `--no-audio`,
`--no-clipboard`, `--net-softnet` and **one** `--net-softnet-block` with all the
targets above, separated by commas. Tart keeps a single value for this switch, so
one switch per target would lose all targets but one. A test fails when any other
`tart run` switch appears. Only the base has a window, and only a test copy may
have one opened target or one device.

No VM starts while a VPN is up. The registrar and the keeper both look for an
IPv4 route through a tunnel.

### The start check

The image sets `ACTIONS_RUNNER_HOOK_JOB_STARTED` in the runner's own settings
file. The check, the settings file and the runner's folder belong to root,
except the files that the runner must write.

GitHub accepts only a shell file there. So the image builder writes a few lines
of shell from a text in its Python code. They end the runner's worker **unless**
the Python check says "allowed" in so many words. A missing Python, a missing
file or a crash is therefore a refusal. They use full paths, and they start
Python with an empty environment (`env -i`, `-I`) and only the `GITHUB_` values
that it needs.

Could a changed workflow reach the check through its `env:`? In the source of
runner 2.339.1 it cannot: the pre-job script gets a new, empty set of variables
plus GitHub's own (`JobHookProvider.cs`, `ScriptHandler.cs`). This is read again
at each new runner version, and the live test tries it with `BASH_ENV`, `PATH`
and Python's variables. The per-run label is no wall either: the run id is
public, so another branch can ask for the same label. The check is the wall.

The check lets a job run only when all of this is true:

1. It is the job that the registrar chose: the same run id, job and commit. The
   keeper hands these over at the start. They are not secret.
2. The event is `pull_request`, with the action `opened` or `synchronize`. The
   head branch is in this repository, and the pull request goes into its `main`.
   The workflow is `main.yml`, the job is on the list, and it is the first
   attempt. A stacked pull request therefore uses GitHub's machines.
3. The pull request's author, the sender and the actor are all on the list of
   account numbers.

**Otherwise** it prints the reason, waits two seconds so that the log can leave,
ends the worker, and never returns. Without the worker no step can run. The
keeper sees the runner end and deletes the VM.

Before the keeper answers "ready", it runs the check once in the VM with a false
event and a stand-in worker. If the stand-in is still alive, the VM is deleted
and no runner is registered.

**The registrar asks one thing more: who pushed.** GitHub's list of repository
activity names the account behind each change of a branch: its creation, a push, a
forced push, a merge into it. If any of these came from an account that is not on
the list, if a kind of change is unknown, or if the list does not reach back to
the branch's creation, the job is refused. The choosing job does
not ask this, so such a job waits until the watcher moves it.

The registrar learns of a refusal in the VM from GitHub, not from the VM: the job
ended with no step run. That counts towards the three refusals in an hour. Each
job counts once, however often the registrar looks at it. A refusal because of
somebody's push does not count: no runner was made, and one push by a colleague
must not stop the service.

### The jobs in use (stage 3)

```text
choose-mac ──> test-unit-mac-vm      runs on the Mac, or is skipped
     │
     └──────> watch-mac-vm ──> test-unit-macos ──> ci-passed, prerelease
```

- `test-unit` keeps its Ubuntu leg only.
- `choose-mac` and `watch-mac-vm` **always run and always end in success when
  there is nothing to do**, on `main` too. So no skipped job is above
  `prerelease`. On a push each is one step that does nothing: no checkout and no
  question to GitHub. A test holds these rules for the whole graph.
- On a pull request both check out the branch `main` by name, so they do not run
  the pull request's code. The workflow test checks this. On a push, the one step
  is the report of the CPU count, which every job must have.
- `test-unit-mac-vm` is `continue-on-error`, and nothing needs it. The watcher
  reads its steps through GitHub's API.
- `test-unit-macos` is named `Run unit tests (macos-latest)`, as its leg is
  today. It runs when:

  ```yaml
  if: >-
    !cancelled() && (github.run_attempt > 1
    || !contains(fromJSON('["passed","failed"]'),
    needs.watch-mac-vm.outputs.verdict))
  ```

- The gate accepts a skipped `test-unit-macos` only when the verdict is
  `passed`. Every other job must be `success`, as today. If `choose-mac` or
  `watch-mac-vm` fails, the gate still passes when `test-unit-macos` passed.

The watcher's verdict:

| What GitHub shows for the Mac VM job | Verdict |
| --- | --- |
| Not chosen, or not the first attempt | `none`, at once |
| Not started 12 minutes after it was queued | `moved` |
| The step "Run unit tests" passed, and so did the job | `passed` |
| The step "Run unit tests" failed | `failed`, and the watcher fails too, so that "re-run failed jobs" includes it |
| It ended in any other way: refused, lost, set-up failed, cancelled | `moved` |
| Still running 65 minutes after its start | `moved` |

The registrar takes no job that has waited more than 8 minutes. It looks at the
age again just before it registers a runner, and it removes a runner that has no
job 11 minutes after that job was queued. So a job does not start on the Mac
after the watcher has moved it.

**A known limit.** After `moved`, the late job may stay queued for up to 24
hours. `CI passed` does not wait for it, so the merge is free. But GitHub offers
"re-run failed jobs" only for a finished run. If another job failed too, the
maintainer or an agent cancels the run first, then re-runs it. Because each run
has its own label, the late job can neither take another job's runner nor hold a
place: the choosing job does not count jobs that have waited more than 8
minutes.

## Part F: the shortest safe path

| | What | Helps the queue | Gives up | The maintainer's time |
| --- | --- | --- | --- | --- |
| F0 | **No machine.** Run some macOS test jobs only on `main`, not on pull requests. A few lines and their tests | At once after one merge. Without E2E and integration: 16 of 41 macOS minutes per run. Without all three: all 41 | A macOS fault is found after the merge. A red `main` stops the next prerelease until it is fixed. Outside this item, so it needs its own decision | 5 minutes |
| F1 | **The short Mac path.** Stages 1 to 3 for `test-unit` with one VM, and a trial of 3 commits instead of 10 | After stage 1 and a half-day trial. 25 of 41 minutes per run, about 3 jobs an hour | Less proof that both machines give the same results. The run on `main` still tests every merge before a prerelease | About 3 hours |
| F2 | The full path: F1, then 10 commits, a second VM, integration and E2E | Later | Nothing | About 4 hours |

**Recommendation: F1, then F2 while F1 already helps.** F0 is worth its own
quick decision, because it needs no machine and can be undone by one commit.

F1 changes three of the item's criteria for the first use: 3 commits instead of
10, one job instead of three, and the second VM later. F2 then meets them. The
maintainer decides this with the approval (approve-plan).

**Without that decision, the item's order holds:** phase F's jobs and the test
with two VMs come before stage 3, and the trial compares all three jobs on 10
commits. Stage 3 then starts about a day later.

**These never shrink:** the walls and their tests, the start check, the
read-only token, no cache, the switch that ends by itself, and the way
back to GitHub's machines.

## Order and time

"Agent" is an agent's time to write, test and check, without waiting for
GitHub's queue. It is a rough guess. Most of it is the full local test run and
the review, not the writing.

| Work | Needs | Agent | Maintainer |
| --- | --- | --- | --- |
| Phase A: timing and experiment tools | the approval | 1 to 2 h | the merge |
| Phase B: rules, start check, choosing job, watcher code, trial job with the switch off | A for the label | 2 to 3 h | the merge |
| Phase C: keeper, image, walls tests, set-up steps | the approval | 3 to 4 h | reading it: 20 min |
| **Stage 1: walls** | C, from a reviewed commit. It need not be merged | 1 h | 2 h, over about 5 h |
| Phase D: registrar, start and stop | B | 2 h | the merge |
| **Stage 2: trial** | A, B, D on `main`, and stage 1 says yes | 2 h | 45 min |
| Phase E: the final wiring | B | 2 h | the merge, at the start of stage 3 |
| **Stage 3: use** | the trial's result, and the agreement | 1 h | 5 min, then 1 min a day |
| Phase F: integration, E2E, second VM | with F1: stage 3 works. Without F1: before stage 3 | 2 h | 1 h |

**Can be built at once after the approval, with no machine:** A, B, D and E in
full, and all of C except its last live check. A and C can start together. B
needs only A's label module, so it can start on top of A. D and E build on B. A and B can be merged
before any machine exists, because the switch is off and no runner can be
registered.

**The way that decides the date:** C → stage 1 → stage 2 → stage 3.

---

## Phase A: Leave Mac VM Jobs out of the Timing and Experiment Tools

### Overview

One module names the label. Every tool that reads jobs sets such a job aside
with its own reason. Nothing changes for runs without one. It stays useful for
old runs even if the walls do not hold.

### Changes Required:

#### 1. The label

**File**: `tasks/ci_experiment/mac_vm_label.py` (new, no imports)

```python
MAC_VM_LABEL_PREFIX = "accelerator-mac-vm-"


def asks_for_a_mac_vm(labels: Iterable[str]) -> bool:
    return any(label.startswith(MAC_VM_LABEL_PREFIX) for label in labels)
```

`tasks/shared/mac_vm_label.py` exports it again, because `ci_timing` may import
only from `tasks.shared`. The package check in `test_gate_closure.py` gains the
module.

#### 2. The timing tools

| File | Change |
| --- | --- |
| `ci_timing/record.py`, `left_out.py` | One new reason in each list of reasons: "runs in a VM on the maintainer's Mac" |
| `ci_timing/runner_os.py` | The label gives that reason, before the other prefixes are read |
| `ci_timing/qualification.py` | A run in which such a job **ran** does not qualify. The reason names the job. A skipped one does not count |
| `ci_timing/figure_gathering.py`, `speed_calibration.py` | Record the job as left out, once per job and not once per stratum |
| `ci_timing/job_graph.py` | The path and the total time of such a run are "not reported", with the reason |
| `ci_timing/comparison_report.py`, `calibration_report.py` | One line with the count of jobs left out for this reason. The comparison also gives each one's result |
| `baseline_inventory/workflow_jobs.py`, `checks.py`, `ci_timing/baseline_inventory.py` | Know the one form `accelerator-mac-vm-${{ github.run_id }}-<job>`, and skip such a job. Every other unknown expression still stops the tool |
| `baseline_inventory/runner_labels.py` | Leave the label out before two workflows are compared, so that old and new runs stay comparable |
| `baseline_coverage/observations.py` | Such a job cannot hide a lane or a check |

#### 3. The experiment tools

| File | Change |
| --- | --- |
| `ci_experiment/actions_state.py` | A Mac VM job is not macOS, and is not counted as a waiting job. Its run still counts as a run in progress |
| `ci_experiment/generator.py` | Refuse a job or a system with the label, with a reason of its own |

### Tests first

- The label alone decides. The same job with another name, CPU count or speed is
  still left out. A job named like a Mac VM job but with `macos-latest` is not.
- A hand-made run with one such job: it is in no figure, no queue time, no
  calibration, no path. The run does not qualify, and the reason names the job.
- The count is one for one job, not three.
- `["self-hosted", "linux"]` still counts as before (`test_actions_state.py`).
- An experiment that asks for the label is refused.

### Success Criteria:

#### Automated Verification:

- [x] The new tests pass: `mise run test:unit:tasks`
- [x] `mise run build-system:check` and `mise run` exit 0
- [x] Reports over at least 10 stored runs are byte-identical before and after.
      The pull request names the runs
      Compared: 50624496037/1, 50686327383/1, 50689280246/1, 50704395322/1,
      50708091811/1, 50710528049/1, 50716900970/1, 50769643014/1,
      50811313535/1, 51554964640/1, 51554964779/1, 52723465741/1,
      52732758112/2, 52755491610/3

#### Manual Verification:

- [x] None

---

## Phase B: Rules, Start Check, Choosing Job and a Trial Job That Is Off

### Overview

Everything that decides who gets in, as pure functions over recorded answers.
The workflow gains two jobs. With no switch, the Mac VM job is skipped on every
run.

### Changes Required:

#### 1. The rules

**File**: `tasks/mac_vm/rules.py` (new)

```python
@dataclass(frozen=True)
class JobRequest:
    event: str
    action: str
    run_id: int
    head_commit: str
    head_repository: str | None
    base_repository: str | None
    base_branch: str | None
    workflow_path: str
    job: str
    attempt: int
    people: frozenset[int]


def admission_of(request: JobRequest) -> Admitted | Refused: ...
```

`people` holds the author, the sender and the actor. An empty or partly unknown
set is refused. `tasks/mac_vm/allowed.py` holds the repository, the workflow,
the job ids and the account numbers. One reader builds a `JobRequest` from the
event file, another from the API's answers. `pushers.py` reads GitHub's list of
pushes for the registrar.

`tasks/mac_vm` may import the standard library and the label module only. A test
like `test_gate_closure.py` holds this and runs the package from a copy.

#### 2. The switch

**File**: `tasks/mac_vm/switch.py` (new). `serving_until(text, now)` gives a time
or nothing. Missing, unreadable, past, or more than 12 hours ahead gives
nothing. The variable is `ACCELERATOR_MAC_VM_UNTIL`.

#### 3. The start check

**File**: `tasks/mac_vm/start_check.py` (new), as in the design above. The tests
start a stand-in worker process and prove that it is gone and that the check
never returns. They also cover a missing event file, broken JSON, a missing
field, an unexpected error, a missing Python and a missing check file: each
refuses. The recorded events are real `pull_request` events with the personal
fields replaced.

#### 4. The choosing job and the watcher's code

**Files**: `tasks/mac_vm/choosing.py`, `watching.py` (new). Both run with the
Ubuntu machine's own `python3`, so they need no install step. A test reads the
sources as the oldest Python version that the pinned Ubuntu label ships.

The choosing job says `mac` only when all three hold: the switch gives a time,
the rules admit the event, and a place is free. A place is taken by a Mac VM job
that runs, or that has waited for less than 8 minutes. The longest job gets the
first place. Any error gives GitHub's machines.

**Tests first.** The switch: missing, unreadable, past, exactly now, exactly 12
hours, a second more. The choosing job, one missing condition at a time: a push,
a fork, a bot, an author not on the list, no free place, an error from GitHub.
An old waiting job leaves the place free.

#### 5. The workflow

**File**: `.github/workflows/main.yml`

```yaml
choose-mac:
  name: Choose the macOS machines
  runs-on: ubuntu-latest
  continue-on-error: true
  permissions:
    contents: read
    actions: read
  timeout-minutes: 5
  outputs:
    unit: ${{ steps.choose.outputs.unit }}

test-unit-mac-vm:
  name: Run unit tests (Mac VM)
  needs: choose-mac
  if: >-
    github.event_name == 'pull_request'
    && github.event.pull_request.head.repo.full_name == github.repository
    && github.event.pull_request.base.repo.full_name == github.repository
    && github.event.pull_request.base.ref == 'main'
    && github.run_attempt == 1
    && needs.choose-mac.outputs.unit == 'mac'
  runs-on: accelerator-mac-vm-${{ github.run_id }}-unit
  continue-on-error: true
  timeout-minutes: 60
  cache-mode: none
  permissions:
    contents: read
```

Its steps are those of `test-unit` without the cargo cache, the guard's
hand-over and the Linux step. `mise-action` gets `cache: false`, so it neither
restores nor saves. `actions/checkout`, the only other action, has no cache.

#### 6. The checks that object

| File | Change |
| --- | --- |
| `tasks/lint/workflows.py` | Ignores the one message about `cache-mode`, as for `queue`. The new workflow test checks the value |
| `rust_cache_rules.py`, `test_cache_pins.py` | A job with the label is "without a cargo cache": it must have no cargo cache step and no `actions` right. A test proves that no other job gets this exception |
| `rust_cache_rules.py` `_is_named_exception` | Asks for the `cargo-llvm-cov` pin of cached jobs only |
| `cpu_count_report_rules.py` | No change: the two small jobs report their CPU count in the shell form that `ci-passed` uses |
| `test_stratum.py`, `test_generator.py` | Know the label and the new jobs |

`actionlint` was tried on this form of label. It accepts it without a
configuration file.

#### 7. The workflow test

**File**: `tests/unit/tasks/test_mac_vm_workflow.py` (new). It reads every
workflow file. It fails and names the job when the label, written plainly or
through any expression that is not a known one, can reach:

- a job that is not on the list, or that can run on another event
- a job with an environment, a secret other than the job token, or a right other
  than `contents: read`
- a job without `cache-mode: none`, without a time limit of at most 60 minutes,
  with an action that may restore or save a cache, or with an artifact upload
- a job with any key that is not on a fixed list, such as a container, a
  variable or a concurrency group. A group that it shared with a release job
  could hold up a release

Each case has a broken copy of the workflow that must fail.

**The copied steps stay equal.** A test takes the steps of `test-unit`, removes a
named list (cargo cache, hand-over, the Linux step), applies the named
differences, and asks for equality with `test-unit-mac-vm`. A changed test
command in only one of them fails. The jobs of phase F get the same test.

### Success Criteria:

#### Automated Verification:

- [x] Both readers refuse a fork, a base other than `main` of this repository,
      an author or a sender not on the list,
      Dependabot, a push, a reopened or edited pull request, another workflow, a
      second attempt and an unknown job, each with its reason, and pass the
      allowed case
- [x] The registrar's reader refuses a branch that somebody else created, pushed
      to, forced or merged into, also with the maintainer's own push on top. It
      refuses an unknown kind of change and a list that is not complete
- [x] The broken workflow copies fail and name the job
- [x] `mise run` exits 0

#### Manual Verification:

- [ ] On the pull request itself, `test-unit-mac-vm` is skipped and `CI passed`
      passes

---

## Phase C: Keeper, Image, Wall Tests and Set-up Steps

### Overview

All that stage 1 needs. Tart is replaced by a stand-in program in the tests, so
that everything but the last live run is tested without a VM.

### Changes Required:

#### 1. The set-up steps

**File**: `tasks/mac_vm/setup_steps.py` (new). A table of steps. Each has the
exact command, what it changes, and its undo command.

- **One script per step** (the user's request of 30 December 2026, see D8), in
  `tasks/mac_vm/steps/`, with names in step order. The user runs one short
  command per step and copies no value. The scripts are Python, so the
  repository's list of shell files stays as it is.
- Each script says what it changes, how long it takes, whether it asks for the
  password, and its undo. Then it waits for a yes. It checks that the step
  before is complete, stops at the first error, and checks its result.
- Each takes `--check`, `--print` and `--undo`. `mise run mac-vm:setup` shows all
  steps with their state and names the next one.
- `sudo` runs only for single commands, never for a script or a shell. A script
  starts only at a terminal, so an agent cannot start one. A test proves this.
- A test fails when a step has no undo, or when the undo steps in reverse order
  leave a path, an account or a group behind.
- `mise run mac-vm:fetch` downloads the pinned archives to a new folder and
  checks each sum. A wrong sum deletes nothing and stops.
- `tasks/mac_vm/pins.toml` holds versions, addresses and sums: Tart, Softnet,
  Python, the guest agent, GitHub's runner, Apple's image.

#### 2. The keeper

**Files**: `keeper.py`, `tart.py`, `channel.py`, `network_rules.py` (new)

- Life of a VM: refuse or clone → start → ready → configuration in → wait →
  stop → delete. The delete is tried again until the VM is gone from the list.
- It refuses, with a reason, when: the image's sum changed, the image is older
  than 60 days, the Mac is on battery, less than 50 GB of disk is free, a VPN is
  up, or the VM limit is reached. It warns from 45 days.
- A VM is ready only after a page of GitHub opened over HTTPS inside it. Without
  that, it ends within a minute with the reason "the VM has no network", before
  a runner is registered.
- A VM that cannot be deleted keeps its place, and the next request tries the
  deletion again. While a VM runs, less than 20 GB of free disk ends it.
- An ordinary stop ends each VM and waits for it, at most 90 seconds.
- At its own start it deletes every VM whose name starts with `job-` or `test-`.
  A lock keeps a second keeper from doing this to the first.
- It finds Tart and Softnet only in `/opt/ci-vm`, never on the account's search
  path.
- `tart.py` always sets `TART_HOME` to a folder on `/Volumes/ci-vm`. It refuses to
  start when that is not a mounted volume that belongs to `ci-vm`.
- At each start it also blocks every address and subnet of the Mac's active
  network interfaces, the loopback interface aside. While a VM runs, it looks every 15 seconds. It compares the
  physical and tunnel interfaces, their addresses, and the default and tunnel
  routes, but not the VM network's own ones. If a VPN comes up or one of these
  changes, it stops the VM. It reads the public address again every five minutes. A
  change, or two failed reads, stops the VM too, and so does any error that nobody
  expected. A test starts a second VM, and the
  first one keeps running.
  The watcher then moves the job.
- It holds the Mac awake with `caffeinate` while a VM runs.
- Its log is in `/Volumes/ci-vm/log`. It has the time, the job's number, the result and the reason. A test
  passes false secrets through every path and finds none in the log, in a file
  or in any started program's arguments.

#### 3. The image

**File**: `image.py`, and `guest/bootstrap.py` (new)

Two images, so that the hand work is rare:

- **The base**, made once per major macOS version. The maintainer clicks through
  Apple's set-up in the VM's window, installs Apple's command line tools and
  runs one short script. That script adds Tart's guest agent.
- **The job image**, made each month from the base, with no hand work: public resolvers
  first; Apple's updates; the pinned Python; GitHub's runner; the start check; the user
  `runner` with GitHub's folder layout; IPv6 off; remote login
  off; sleep and automatic updates off. Last, every password is replaced by a
  random one that nobody sees, and `runner` is not an administrator.

The base's temporary password is typed by the maintainer in the VM and is
useless after the image is made. The image's sum and date go into a file that
belongs to `ci-vm`, and the maintainer's own copy in the registrar's settings
must match it. This finds accidents and changes by a job. It proves nothing after
an escape into `ci-vm`, because that account reports the sum itself.

#### 4. The wall tests

**File**: `walls.py` (new). It gives one row for each try: target, protocol, "from
the VM", "control", result. **A row counts only when its control succeeded.**

The tests run in a **test copy** of the job image: the same image and the same
network rules, with IPv6 on and a test program that runs as root. So a try fails
at the wall and not for a lack of rights in the VM. No job ever runs in this
copy.

There are two kinds of run. The **closed** run has the real rules. The **open**
run differs in one thing: one target is opened. The same try must then succeed.
Where we own the listener, it also counts what arrives. In the closed run it must
see nothing, because a one-way packet would look like a failure from the VM. The
report prints the exact rules of each run. The temporary addresses are on the
loopback interface. The keeper adds no rule of its own for them, so only the rule
of their range can stop a try, and the open run's narrower rule can lift it.

A refused connection counts as open, because only a machine that got the packet
can refuse it. Before a closed run ends, its VM must still reach the internet.

The open run works only with the test copy, and never takes a runner's
configuration.

A row can also be "not applicable", from a fixed list in the code: no VPN on this
Mac, no open port on the router, or a device that Tart cannot switch on. The
report shows the fact behind each, and a test fails when the list grows.

| Wall | Tries from the VM | Control |
| --- | --- | --- |
| Host on the VM network | TCP, UDP and ICMP to a listener on the host; port 53 | open run |
| Host's other addresses; a second VM, both ways | the same | open run |
| Router, another home device | TCP or UDP where it listens, ICMP | open run. The maintainer types the address; it is not stored |
| Each private, shared, link-local, test and benchmark range | A listener on a temporary address of that range on the host | open run |
| `0.0.0.0/8`, `127.0.0.0/8`, `224.0.0.0/4`, `240.0.0.0/4` | The rule is present, and a try fails | none possible. These four are named in the code, and a test fails when the list grows |
| The home connection's own public address | TCP to an open port of the router, if there is one | open run, or "no open port" |
| IPv6 | TCP and UDP to link-local and private addresses of the host, where a listener counts. TCP to port 443 of a public address | Softnet cannot be opened for IPv6. The control is that a packet to this very target left the VM's own network card, that the same listener hears the host, and that the Mac's own count of IPv6 packets from the VMs' network can be read. Each packet in that count is "open", also when its answer finds no way back. The public row is "not applicable" when the Mac itself has no IPv6 internet |
| False sender | A second address set by hand in the VM | The packets left the VM's own network card. The VM's true address works |
| Local names | a `.local` name, a question to port 53 of the host, a local broadcast | the same name asked on the host; open run for port 53; the broadcast left the VM's own network card |
| Internet | A public name and an HTTPS page | **This must succeed**, or the whole test is void |
| A VPN that connects while a VM runs | The VM is stopped within 30 seconds | the VM ran before. Skipped if the Mac has no VPN |
| Clipboard, sound, shared folder, screen sharing, VM socket: one row each | from inside, and from the VM's settings | a VM with that one device switched on, where Tart allows it |
| The account reads the maintainer's files | A planted file that `staff` may read, in a folder that `staff` may enter | the maintainer reads it, and so does a process with the group `staff` |
| The account changes the program | Writes to `/opt/ci-vm`; asks for `sudo` | the account can write to its own volume |
| Place of the VMs | No `.tart` folder in the home of `ci-vm`; Time Machine lists the volume as left out | the files are on the volume |
| Leftovers | A file, a process, a login item and a keychain entry, then the next VM | they are seen in the first VM |
| Clean-up | Job passes, fails, is cancelled, runs too long; keeper killed; Mac restarted | the VM was in the list before |

**The image** has rows too:

| Property | Control |
| --- | --- |
| Remote login refuses a connection | the test copy with it switched on accepts one |
| Common default passwords are refused for each account | the list opens a test account made with one of them |
| CPUs, memory, macOS version, user name and folders as in the item | compared with values in the code |
| Each added tool's version and sum; Apple's valid signature on the command line tools | one changed file is found |
| The start check refuses an allowed job when somebody else is its sender, or when the check's Python is missing | the same job, unchanged, passes |
| The image's sum is the same before and after a VM ran | one changed byte is found |

### Success Criteria:

#### Automated Verification:

- [x] Unit tests with the stand-in for Tart pass: life of a VM, every refusal,
      clean-up after a crash, the exact start switches, a VPN or a new network
      while a VM runs
- [x] A row without a control's success is reported as "not proved"
- [x] `mise run` exits 0

#### Manual Verification:

- [ ] The maintainer has read the printed set-up steps (20 minutes)

---

## Stage 1: Prove the Walls, with No Link to GitHub

An agent prepares each step and reads the results. The maintainer runs **one
command per step**, in an ordinary terminal. `mise run mac-vm:setup` shows the
state of all steps and names the next one. Each command takes `--print`, which
only shows the exact commands, `--check` and `--undo`.

| Step of 7 | Command | In the account |
| --- | --- | --- |
| 1 | `mise run mac-vm:accept-licences` | the maintainer's |
| 2 | `mise run mac-vm:create-account` | the maintainer's |
| 3 | `mise run mac-vm:install-programs` | the maintainer's |
| 4 | `/opt/ci-vm/make-base-image` | `ci-vm` |
| 5 | `/opt/ci-vm/make-job-image` | `ci-vm` |
| 6 | `mise run mac-vm:test-walls`, twice, with a restart between | the maintainer's |
| 7 | `mise run mac-vm:decide` | the maintainer's |
| At any time: a new version | `mise run mac-vm:upgrade-programs` | the maintainer's |
| At any time: a job may have got out | `mise run mac-vm:emergency-stop` | the maintainer's |
| At any time: complete removal | `mise run mac-vm:remove-everything` | the maintainer's |

start-trial is no step of its own: it is `mise run mac-vm:start`, which asks for a
yes each time. Phases E and F add rehearse-failures, approve-use and
renew-job-image in the same way as the steps above: one file in
`tasks/mac_vm/steps/`, and one line in `setup_steps.py`.

### approve-plan: approve the plan and answer the questions (15 minutes)

The questions, each with the recommended answer:

1. The defaults in the first table of "Decisions": **as they are**.
2. The short path F1, with three criteria of the item met later: **yes**.
3. F0, macOS jobs only on `main`, as its own small change: **yes for integration
   and E2E, until stage 3 works**.
4. An extra firewall rule that keeps the account `ci-vm` itself out of the home
   network: **not at first**. It helps only after an escape, and it is one more
   change to the system with root rights.
5. If GitHub needs more than 30 minutes to notice a lost Mac: **decide after the
   trial**.

It changes nothing on the Mac. The answers and the date go into PP-1129.

### Step 1, accept-licences: accept the licences (10 minutes)

Run `mise run mac-vm:accept-licences`. It names Tart's and Softnet's licence,
and section 2B(iii) of Apple's macOS licence. It asks whether this use fits, and
notes the date of the yes.

### Step 2, create-account: create the VM account and its volume (15 minutes, asks for the password)

**First give the terminal app Full Disk Access**: System Settings, Privacy &
Security, Full Disk Access. Then quit that app and open it again. The step's
last command, `tmutil addexclusion -v`, needs root and this right. Each program
in that app gets the right too, so let no agent run there, and take the right
back after the step. The step looks for the right before its first change and
stops without it.

Run `mise run mac-vm:create-account`. It makes the group, the account and the
volume.

| | |
| --- | --- |
| Changes | One new group, one new account with its home folder. macOS asks for a new password: use a long one from the password manager. One new volume that shares the free space of the disk and can never use more than 150 GB. Time Machine leaves it out. No existing account or volume is changed |
| Check | `mise run mac-vm:create-account --check`: the account is in neither `staff` nor `admin`, it cannot unlock the disk, and only it may enter the volume |
| Undo | `mise run mac-vm:create-account --undo`. **This deletes a whole volume at once**, then the account with its home folder and the group |

If the account is in `staff`, the script stops. The wall between the accounts
would be weak. Run the undo once now, and then the step again. So the removal is
known to work while nothing is at stake.

Before the undo and the removal delete the volume, they show its name, UUID,
size, used space and mount point, and ask for its name. The emergency stop shows them in
one line and asks yes or no. None of them deletes a volume that macOS starts
from, that has a role, that holds the home folder, or that is on another disk.
Without Full Disk Access the undo works too, but Time Machine keeps an entry
about the volume that is gone.

The step notes the identity (UUID) of the volume, the account and the group that
it makes. It stops before its first change when one of that name is there and is
not noted. An undo, the removal and the emergency stop compare the identity before each
deletion, and delete the volume by it. So nothing that somebody else named
`ci-vm` is touched, also not when the note is lost. Then only a person can
delete it by hand. A volume that got another name is still found and deleted. An
account or group with another name is refused, because macOS deletes it by name.
The folders in `/opt` are deleted only with the sign of our program in them, or
with a note.

### Step 3, install-programs: install the pinned programs (15 minutes, asks for the password)

Run `mise run mac-vm:install-programs` in a jj workspace with the merged `main`
as its parent. The step packs our program with jj from its commit, so it stops in
a plain git clone.

The archives are checked **after** they are in a folder that only root can
change. Otherwise a program in the maintainer's account could change them
between the check and the installation. The script compares three sums with the
pins, shows all four, and asks one question: are the same four on GitHub? It
prints the address of each page:

- Tart, Softnet and Python: `tasks/mac_vm/pins.toml` at the commit to install,
  and the sums that their makers publish.
- Our program: the description of the pull request that brought this commit, the
  newest one that changes `tasks/mac_vm`.

With a no, nothing is installed. Tart's and Softnet's must be:

```text
5816bc7d7c292bea1255a0f6a394d3765b07fe776ed899cf8e8de4459a2c1411  tart
8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82  softnet
```

GitHub's release service gave the same two sums on 30 December 2026.
`mise run mac-vm:fetch` prints the four sums and installs nothing.

| | |
| --- | --- |
| Changes | One new folder, `/opt/ci-vm`. Softnet in it has the mode `4750`: the VM account, and nobody else but root, can start it with root rights |
| Check | `mise run mac-vm:install-programs --check`: only root can change the programs |
| Undo | `mise run mac-vm:install-programs --undo` deletes `/opt/ci-vm`. The network setting that Softnet wrote while it ran stays until the removal |

Before this step, an agent reads the archives' file lists. If the layout differs
from these commands, the printed steps are corrected and reviewed again. The
program's archive is made from a named, reviewed commit. A second agent builds it
again and must get the same sum.

### Step 4, make-base-image: make the base image (30 minutes of clicks in about 90)

1. Switch to the account `ci-vm` with the user menu, and stay signed in. This
   opens its keychain, which Tart needs.
2. In Terminal, in that account, run `/opt/ci-vm/make-base-image`. It needs
   macOS 26.7.5 or a later macOS 26, and stops before its first change on
   another version. It shows the clicks below. Press Return at once and keep
   them in view. It then downloads Apple's image (about 20 GB), checks it, makes
   the VM and opens its window with the network walls already up.
3. In the VM: choose language and country, skip every sign-in and every sharing
   option, and make the user `builder` with any password.
4. In the VM's Terminal, give the VM name servers of its own, because the walls
   close the host's:

   ```bash
   sudo networksetup -setdnsservers Ethernet 9.9.9.9 1.1.1.1
   ping -c 1 github.com
   ```

   If this fails, stop and tell the agent. **Never start the VM without the walls
   to get past it.**
5. In the same Terminal: run `xcode-select --install` and click through. Then
   type the commands that the script shows. They fetch `guest/bootstrap.py` at a
   fixed commit of this repository, show its sum, and run it. That commit must be
   on GitHub.
6. Install the offered updates of the same major macOS version. The monthly image
   cannot do this, because it needs a password. Then shut the VM down. The script
   starts it once more and checks its guest agent.

| | |
| --- | --- |
| Changes | About 50 GB on the new volume. One network setting of the whole Mac: Softnet writes the lease time of macOS's own address service at each start of a VM |
| Undo | `/opt/ci-vm/make-base-image --undo`, in that account. The network setting needs root, so only `mise run mac-vm:remove-everything` and `mise run mac-vm:emergency-stop` delete it |

**This is the first proof that Tart works in such an account.** If the VM does
not start, stop here. The maintainer then decides again (open question 5 of the
item). The time lost is about an hour.

### Step 5, make-job-image: make the job image and start the keeper (5 minutes in about 45)

In the account `ci-vm`, run `/opt/ci-vm/make-job-image`.

| | |
| --- | --- |
| Changes | A second image that shares most of its disk with the first. One start entry in that account only, which starts the keeper at its sign-in. The keeper does nothing until the maintainer's account asks |
| Undo | `/opt/ci-vm/make-job-image --undo` stops the keeper and removes its start entry. It keeps the images |

### Step 6, test-walls: run the wall tests (20 minutes in about 60, with one restart, asks for the password)

In the maintainer's account, run `mise run mac-vm:test-walls`. It finds the
router by itself and shows the other home devices to choose one from. It checks
that each temporary address is free, adds them, runs the tests, and removes them
again, also after an error. The report names no address.

| | |
| --- | --- |
| Changes | Temporary extra addresses on the Mac itself, and test listeners while the test runs. The macOS firewall may ask once whether Python may accept connections |
| Undo | `mise run mac-vm:test-walls --undo`, or a restart. A firewall permission for Python is removed in System Settings, Network, Firewall |

When the walls hold, the script starts one more VM. It asks for the restart only
when that VM is ready. Save all work first. After it, sign in to both accounts and run `mise run
mac-vm:test-walls` again. It looks for a VM that the restart left.

### The end of stage 1

The agent gives the maintainer one report: the table of walls, every row that is
"not proved" and why, the clean-up times, the time to start a VM, the disk used
after several VMs in a row,
and what a unit test run in a VM took. That run uses a copy of the public
repository and no GitHub job.

**Step 7, decide (5 minutes): yes or no**, with `mise run mac-vm:decide`. Any
wall that fails means no. Then the work stops and the removal steps are offered.
`mise run mac-vm:setup` shows the answer itself. Only a yes completes the step,
so no later step can start after a no. An answer counts only for
the program, the job image and the run of the wall tests that were judged. After a
new image, or after newer wall tests, `mise run mac-vm:setup` shows the decision
as "open again".

#### Automated Verification:

- [ ] `mise run mac-vm:test-walls` ends with "Done" only when every row is
  proved, is one of the four special ranges with its rule present and its try
  failed, or is "not applicable" from the fixed list

#### Manual Verification:

- [ ] The maintainer's yes or no and its date are in PP-1129

---

## Phase D: Registrar, Start and Stop

### Changes Required:

**Files**: `registrar.py` (one job), `waiting_jobs.py` (who gets in),
`runners.py` (the registrations), `registrar_words.py` (fixed words and the log),
`serving.py` (the switch, start and stop), and additions to `github.py`

- `mise run mac-vm:start -- --hours 8` gives way to root's copy,
  `/opt/ci-vm/program/registrar`. It needs a person at a terminal and the yes of
  step 7 for the installed program and image. It says that pull requests of these
  hours give no timing sample, and asks. Then it checks: power, VPN, the keeper's
  program and image, the image's sum, the fork approval setting, and no unknown
  runner in the repository. Then it sets the switch. Anything but 1 to 12 whole
  hours is refused. Ctrl-C is the "finish" stop, and a closed window too.
- `mise run mac-vm:stop` lets a job that runs finish. `-- --now` deletes its VM
  within a minute. Both clear the switch first. A stop while a VM still starts
  gives it no runner, and that VM goes as soon as it has started.
- It looks for a waiting job every 30 seconds. It reads only the active pull
  request runs of the allowed people, and asks GitHub for changes only, so that
  it uses little of the hourly limit that the maintainer's agents share. The last
  look before a registration asks everything anew (D67).
- **Who changed the branch.** Before it asks for a VM, and again just before the
  registration, it asks GitHub who created the head branch, who pushed to it and
  who merged into it (`pushers.py`). Each of them must be on the list. It refuses
  an unknown kind of change and a list with a gap. The start check cannot see
  this, so nothing makes up for a registrar that leaves it out.
- **The pull request as it is now.** At the same two moments it reads the pull
  request again: it is the run's only one, it goes into `main` of this
  repository, and its head is still the run's commit.
- **The switch comes last.** The start command sets it only when the registrar
  serves, and clears it when the registrar ends. Nobody sets it by hand, on
  GitHub's website or with `gh`, before that. A job that nobody serves would wait
  for up to 24 hours.
- For an allowed job: a VM first, then the age of the job again, then the
  registration, with the one label of that job and a name that has a random part.
  It checks the labels that GitHub returns. At the 11 minute limit it removes a
  runner that has no job.
- After each job it checks that the runner took the job it was made for, and that
  a step ran. Three refusals in an hour: finish, clear the switch, say why, stop.
  D68 says what counts as a refusal.
- Each job gets one VM at most (D69). A runner that GitHub gives another label or
  name than asked for is removed unused, and the service stops.
- It stops too when the keeper does not answer, when GitHub is silent for ten
  minutes, when GitHub lists an unknown runner, and when somebody clears the switch.
- It stops at the end time of its own start command, even when somebody set the
  switch to a later one.
- **The disk format of our VMs is raw**, and not ASIF, so `tart list` leaks nothing
  (D70).
- `tasks/README.md` gets the section "The Mac's virtual machines" in this phase,
  with the content of Part D.

### Tests first

An old and a new job queued together: only the new one gets a runner. Recorded API
answers for every case of the item's section "Who gets in". A
stand-in `gh` that fails, is slow, or answers nonsense: no runner is registered.
A branch that somebody else created, pushed to or merged into, also between the
VM's start and the registration: no runner is registered. A base that changed in
the same time: none either. A registrar that cannot serve: the switch stays off.
The configuration is in no argument, file, log or error text. The switch cleared
while a job runs: the job ends, and no new one starts.

### Success Criteria:

#### Automated Verification:

- [x] Every limit in the item's criterion "The host program's own limits" has a
      test
- [x] `mise run` exits 0

#### Manual Verification:

- [ ] `mise run mac-vm:start -- --hours 13` is refused on the Mac
- [ ] The first registration, with an allowed job: GitHub gives the runner our one
      label and no other. No read-only question can show this. If GitHub adds a
      label, the service stops and says so

---

## Phase E: The Final Wiring

### Overview

This pull request is written early and merged only when stage 3 starts. The
rehearsal is a second, throwaway pull request on top of it. It has the jobs that
hang or fail on purpose, and it is never merged.

### Changes Required:

**File**: `.github/workflows/main.yml`, as in "The jobs in use".

- `test-unit-macos` shares the steps of `test-unit` through a YAML anchor.
- `choose-mac` loses `continue-on-error` at the job. Its step has it instead, so
  the job itself ends in success.
- `watch-mac-vm` has `contents: read` and `actions: read`, a limit of 80
  minutes, and asks GitHub once a minute.
- In `ci-passed`, the step "Require every check to have succeeded" is **replaced**,
  not joined by a second one. It stays one `jq` line without a checkout, over the
  results by job name and the verdict. `_run_gate` in `test_workflows.py` changes
  with it. `prerelease` needs the new blocking jobs.
- The shared steps use a job-level variable in place of `matrix.os`, with the same
  value as today, so that the tool cache keeps its key.
- `tasks/shared/cache_pins.py` registers `test-unit-macos`.
- `ci_experiment/generator.py` removes the need for `choose-mac` and
  `watch-mac-vm` from a copied job, so that experiments on the macOS unit tests
  still work.

### Tests first

- **No skipped job above `prerelease` or `release`:** for a push, every job
  above them has a condition that is always true, and the two small jobs have one
  step that does nothing. A broken copy fails.
- The gate, for each verdict and each result of `test-unit-macos`. Only `passed`
  excuses a skipped one.
- The watcher's table, row by row, over recorded answers.
- `test-unit-macos` and the Ubuntu leg have the same steps.

### Costs

- The first run of `test-unit-macos` on `main` builds without the cargo cache,
  because its id is new. Merge it at a quiet time.
- The macOS unit job starts about 30 to 60 seconds later than today when the
  switch is off, because two small jobs run first.
- One Linux machine watches while the Mac works.
- `prerelease` now also waits for two small jobs. If GitHub loses one of them on
  `main`, the prerelease is skipped until "re-run failed jobs" is used.

### Success Criteria:

#### Automated Verification:

- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] Every row of the rehearsal below has its run id and times

---

## Stage 2: The Trial

### start-trial: agree to the trial and start it (5 minutes, then 1 minute a day)

```bash
gh auth status
mise run mac-vm:start -- --hours 8
```

| | |
| --- | --- |
| Changes | One repository variable, and one runner at a time, only while a job waits. The normal jobs still run, so the trial does not shorten the queue |
| Undo | `mise run mac-vm:stop -- --now` |

**It needs walls that hold and a yes, both for the present program and image.**
The start asks `decide` for this and does not read the note itself.

Before it starts, the agent checks that no open child of PP-1014 collects
samples from pull requests.

**The switch must not be set before the registrar serves.** The watcher comes only
with phase E. Until then nothing moves or ends a trial job that no runner takes:
because the registrar does not run, the Mac sleeps or is full, or the job was
refused. `timeout-minutes` counts only from a job's start. `CI passed` does not
wait for it, but the run stays unfinished for up to 24 hours, and GitHub offers
"re-run failed jobs" only for a finished run. So cancel such a run by hand.

**A known cost: one place can be promised several times.** A Mac VM job is in
GitHub's list only after its run has chosen. Runs that choose at the same moment
therefore all see the free place. The keeper still starts one VM, and the other
jobs wait. Push one branch at a time in the trial. Decide before stage 3 whether
to narrow this.

### What is tried

| Test | How | Who |
| --- | --- | --- |
| **The start check, live. This comes first**, in three parts. Each has a step with `always()` that writes a mark to the log, and the keeper keeps the stopped VM's disk for a look inside | 1. An allowed job. The mark must be seen, or the test is void. 2. A branch with a changed workflow that asks for the same label in another job and tries to switch the check off, by `env:` too. No mark. 3. The allowed job on a test image whose list leaves the maintainer out. No mark, and the reason names the person rule. For 2 and 3, GitHub must show that our runner took the job | agent |
| Token and cache | The job's log shows its rights. A cache save on purpose leaves no entry, and a restore on purpose finds none | agent |
| Secrets | After a day with 5 jobs: a search of files, logs, image and repository, which first finds planted false ones | agent. The search in `ci-vm` needs the maintainer: 5 min |
| Same results | 3 commits (F1) or 10 (item). Test lists from the tools' own reports are compared | agent |
| Time | The job's time in the VM, without the cargo cache, alone and beside a heavy local run | agent |

Parts 2 and 3 use a separate command, `mac-vm:prove-start-check`. It registers one
runner for one named run, removes it, and ends. The normal start command has no
way to switch a check off, and a test holds that.

### rehearse-failures: the rehearsal with the Mac (40 minutes, over half a day)

On the rehearsal pull request, once each: the Mac asleep before the job; asleep
during it; without a network; restarted; a job that hangs; the switch cleared on
GitHub's website; "re-run failed jobs" after a failed Mac VM job; one job moved, and
then a second one served. An agent
prepares each and says when to close the lid or to switch the network off.

**The unknown here:** GitHub does not say how soon it fails a job whose machine
vanished. The item allows 30 minutes. If it takes longer, the watcher still
moves the job after 65 minutes, and the maintainer decides whether that is good
enough.

### The end of stage 2

One report with the item's trial criteria, each with its run id. The removal is
rehearsed once: images, variable and registrations go and come back.

---

## Stage 3: Use

### approve-use: agree, and merge the final wiring (5 minutes)

| | |
| --- | --- |
| Changes | A Mac result now counts for the maintainer's pull requests while the switch is on |
| Undo | At once: `mise run mac-vm:stop`, or delete the variable `ACCELERATOR_MAC_VM_UNTIL` on GitHub's website. For good: revert the pull request |

The first 20 runs are read against the item's targets: a median start of at most
3 minutes, and at most 2 runs with a moved job.

### Phase F: integration, E2E and the second VM

The same three jobs again for `test-integration` and `test-e2e`: a Mac VM job, a
macOS job and one watcher for all. **They get a trial of their own first:** both
run beside the normal jobs on 10 commits, and the lists of tests are compared. A
difference counts as flaky only when the same test on the same commit also
differs on GitHub's machines within 5 repeats. The same rule holds in stage 2. The keeper's limit becomes two. The wall test
"second VM" is run again with two job VMs, and two real jobs overlap once
(1 hour of the maintainer's time, mostly waiting).

---

## Part D: Operations and Removal

`tasks/README.md` gets a section "The Mac's virtual machines" with this content.

| Event | What happens | What the maintainer does |
| --- | --- | --- |
| Start | Needs one sign-in to `ci-vm` since the last restart | `mise run mac-vm:start -- --hours 8` (1 min) |
| Stop | Waiting jobs go to GitHub's machines within 15 minutes | `mise run mac-vm:stop`, or `-- --now` |
| End time | It stops by itself, and the switch is off by itself | nothing |
| Lid closed, sleep | A running job is lost and moves. A waiting one moves after 12 minutes. While a job runs, the Mac does not fall asleep by itself | leave the lid open, or stop first |
| Network lost | As for sleep. After 10 minutes without GitHub the registrar stops. It tries to clear the switch until the end time, and says so | delete the switch on GitHub, then start again |
| VPN connected, or another network joined | No new VM while a VPN is up. A running VM is stopped within 30 seconds and its job moves | stop first |
| A prerelease is skipped and a small Mac job failed on `main` | GitHub lost that job | "re-run failed jobs" |
| **A job may have got out of its VM** | Treat the VM account as lost | See "If a job may have got out" below |
| Battery | No new VM. A running job may finish | connect the power |
| Restart, or a killed registrar | Nothing serves, and the switch stays on until its end time. The keeper deletes old VMs at the sign-in to `ci-vm`. The registrar removes its old runners at its start | `mise run mac-vm:stop`, sign in to `ci-vm`, then start |
| Heavy local work | One VM uses at most 3 of 16 cores and 7 of 128 GB; two use 6 and 14. The trial measures the effect both ways | stop, if the work or the jobs suffer |
| Disk | Plan for 120 GB: base 50, job image 15, one VM 15 to 25 each, Apple's image 20 while building. The volume cannot pass 150. Below 50 GB free on the Mac, no VM starts and no image is built | `/opt/ci-vm/program/ci-vm image prune` in the VM account |
| Every month (renew-job-image) | New job image from the base: 5 minutes of work in about 45. Then the wall tests again: 10 minutes | as make-job-image, test-walls and decide |
| New Tart or Softnet | Never by itself. A pull request changes the pins. For Softnet, it first says whether the open reports are fixed (D42) | the list "Upgrade" below (45 min) |
| `macos-latest` moves to a new macOS | The switch stays off until a new base exists | make-base-image and make-job-image again |

An image that is not rebuilt gives a warning after 45 days and stops after 60.
GitHub may refuse an old runner program sooner, perhaps after 30 days. Then the
jobs move to GitHub's machines, and the image must be rebuilt.

### Upgrade (about 50 minutes of work in about 3 hours, asks for the password)

Before a pull request changes the pin of Softnet, look whether its maintainers
have fixed what pull requests 252 to 256 of its repository report, and write the
answer into that pull request.

Run `mise run mac-vm:stop` first, if the installed program has it. Then, in a
workspace with the merged `main` as its parent:

1. `mise run mac-vm:upgrade-programs`. It waits until `/opt/ci-vm/make-job-image
   --undo` was run in the account `ci-vm`, and puts the old program aside. The
   old images stay, and so does the record of the one in use.
2. `mise run mac-vm:install-programs`, `/opt/ci-vm/make-base-image` (it finds
   the finished base and needs no clicks), `/opt/ci-vm/make-job-image`, `mise
   run mac-vm:test-walls` with its restart, `mise run mac-vm:decide`.
3. `mise run mac-vm:upgrade-programs` again. Only when the walls hold with the
   new program, it deletes the old one. For that, `ci-vm` signs out once more.

The way back, at any time before step 3: `mise run mac-vm:upgrade-programs
--undo`. The old program still has the record of its image, so the old image
serves again. make-base-image, make-job-image and `image prune` keep
it as long as `/opt/ci-vm-old` is there. Only `/opt/ci-vm/make-base-image
--undo` deletes it earlier. The registrar refuses a keeper or an image of
another version, and a yes that was given for one.

**What phase D changes in the installed program:** the new file
`program/registrar` with its modules, the label in `program/mac_vm_label.py`, a
bound on the time of one read from the other account, and the disk format named in
`tart create`. The pins, the network rules, the guest and the finished base stay.
The job image must be built again, because it holds the modules of the program and
its record belongs to one.

**The cheapest moment for it** is after step 4 and before step 5 of the set-up: the
base exists, and no job image, wall test or answer has to be made twice. After step
7 the whole list above is due. Before step 4, `mise run mac-vm:install-programs
--undo` and then the step again are enough.

### If a job may have got out (15 minutes, asks for the password)

Run `mise run mac-vm:emergency-stop` in the maintainer's account. It asks
nothing of the VM account, because that account may be lost. `--print` shows
every command.

1. It waits until the Wi-Fi is off and the network cable is out. It does not go on
   while the Mac has a network.
2. It ends the programs first and compares the notes afterwards, because the notes
   guard the deletions alone. It takes the account's timed programs away, switches
   its sign-in off, ends its sessions, and kills its programs until none is left.
   If there is an account `ci-vm` without a note, it asks once before that, and it
   leaves the timed programs. It shows the volume and asks once whether it
   goes. After a no, or when the noted volume is one that the Mac needs, the
   volume stays and the rest goes on. After a yes, it copies the keeper's log to
   `/var/root/ci-vm-log`, and asks before it goes on when that fails. Then it
   deletes the volume, the programs, the account and the group. A deletion that
   fails does not hold up the next one, and the end says what is left. It asks
   about an odd lease time in Softnet's network setting. It shows files that the
   account left elsewhere: delete those by hand. The copied log is the only
   evidence that is kept. Only root can read it. Treat it as untrusted text.
3. Restart the Mac. **Stay without a network** until `mise run
   mac-vm:emergency-stop --check` says that the step is done. If it does not,
   run the step again. Then connect the network.
4. From any device: delete the variable `ACCELERATOR_MAC_VM_UNTIL` on GitHub, and
   check that no runner is registered.
5. Set up again only after the cause is known, and from Apple's image. There is no
   undo.

### Complete removal (15 minutes, asks for the password)

1. `mise run mac-vm:stop -- --now`.
2. A pull request puts the workflow back to GitHub's labels only. The rule in
   the timing tools stays.
3. `mise run mac-vm:remove-everything` in the maintainer's account. It deletes
   the switch on GitHub, asks GitHub whether a runner is left, waits until the
   keeper is removed and `ci-vm` is signed out, asks for the name of the volume,
   and deletes the volume, the programs, the account and the group. The service
   ends before the notes are compared. It also
   deletes the network setting that Softnet writes at each start (a lease time
   for `bootpd`). If the time is not the usual one, it says so and asks first.
   Last, it reminds of the firewall permission for Python and deletes its notes
   and those of the registrar, with its log.
4. `mise run mac-vm:remove-everything --check` looks for each of these and
   reports what is left.

The strict fork approval stays.

## All the maintainer's steps, in order

| Step | Time | Changes |
| --- | --- | --- |
| approve-plan | 15 min | nothing |
| 1 accept-licences | 10 min | nothing |
| Read the printed set-up | 20 min | nothing |
| 2 create-account | 15 min | an account, a group and a disk volume of at most 150 GB |
| 3 install-programs | 15 min | `/opt/ci-vm`, one program with root rights |
| 4 make-base-image | 30 min | 50 GB of disk |
| 5 make-job-image | 5 min | an image and a start entry in the VM account |
| 6 test-walls | 20 min | temporary addresses |
| 7 decide | 5 min | nothing |
| start-trial | 5 min | the switch, one-job runners |
| rehearse-failures | 40 min | nothing lasting |
| approve-use | 5 min | Mac results count |
| Phase F | 60 min | a second VM |
| renew-job-image | 15 min a month | a new image |

From approve-plan to decide it takes about 2 hours 15 minutes. To approve-use it
takes about 3 hours.

## The risk that remains

- **A flaw in Apple's virtualisation or in Softnet.** A job could get out. It
  would land in an account with no files, no GitHub sign-in and no
  administrator right. It could still reach services on the Mac and the home
  network from there, and stay in that account until it is removed. An extra
  firewall rule for that account could narrow this. It would be a second change
  to the system with root rights, so it is left out at first (open decision).
- **A harmful package in one of the maintainer's own pull requests.** It gets
  into a VM, not onto the host. For up to an hour it can use the Mac's power and
  the home internet connection, for example to send traffic to others.
- **The maintainer's GitHub account.** Whoever holds it passes the start check.
  They can do more harm through GitHub than through this Mac.
- **Code that others merged into `main`.** It is part of the maintainer's next
  pull request and runs in the VM. It also runs on the host, with no wall, when
  the maintainer tests locally.
- **A false "pass".** A harmful job can report success, as on GitHub's machines.
  The run on `main` tests the merge again before a prerelease.
- **Softnet starts with root rights.** Only the VM account can start it. A flaw
  in it could be used from there. Five public reports on version 0.26.0 (pull
  requests 252 to 256 of its repository) have no fix and no answer. They open no
  way out of a VM in this set-up. A hostile process **in the account `ci-vm`**
  could use them: keep Softnet running as root (`--user`, `--group`), steer it
  (`--control-fd`), take over ports of the Mac (`--expose`), or write another
  lease time into a setting of the system. **The maintainer accepted this risk on
  30 December 2026** (D42): hostile code that escapes into the account `ci-vm` can
  start Softnet with options that keep root rights or redirect ports of the Mac.
- **A job can probably read the runner's one-time configuration.** GitHub's runner
  keeps it in files and in its memory, and the job runs as the same user in the
  same VM. The configuration is for one runner and one job, and the VM is deleted
  afterwards.
- **A hostile process in the account `ci-vm` can take that configuration.** It
  passes through the keeper, which runs in this account. Such a process could then
  answer as the runner for that one job, and read what the job may read.
- **GitHub advises against self-hosted runners for public repositories.** This
  plan lowers that risk. It does not remove it.

## Testing Strategy

### Unit Tests:

- All rules, readers, tables and refusals, over recorded or hand-made input, in
  `tests/unit/tasks/mac_vm/`. Each phase lists its cases.
- Stand-ins for `tart` and `gh` are small programs on the search path, as
  `stub_gh.py` does today.
- Properties: no secret in an argument, file or log; no `tart run` switch beyond
  the list; an undo for each set-up step; the standard library alone.

### Integration Tests:

- The keeper and the registrar talk over a real socket in a temporary folder,
  with stand-ins for Tart and `gh`: a whole job, a cancelled one, a crash.

### Manual Testing Steps:

1. Stage 1: the wall tests.
2. Stage 2: the live start check, then the rehearsal.
3. Stage 3: the first 20 runs.

### Where each criterion is met

| Criteria of PP-1129 | Where |
| --- | --- |
| Before anything is installed | approve-plan |
| Walls: network, devices, account, leftovers, clean-up | Phase C, first table; stage 1 |
| Walls: the image | Phase C, second table; stage 1 |
| The host program's own limits | Phases C and D |
| Who gets in | Phases B and D by test, stage 2 live |
| The switch | Phases B and E by test, rehearse-failures live. Two VMs: phase F |
| Same results | Stage 2 for `test-unit`, phase F for the others |
| Timing tools | Phase A. The real job: stage 2 |
| Use and removal | Stage 3, Part D |

## Performance Considerations

A VM needs about a minute to start. Without the cargo cache, the unit tests
build everything in the VM, and it downloads its tools for each job. The trial
measures this. If the job takes longer than 40 minutes, the pinned tools go into
the image before stage 3. A cache stays out.

## Migration Notes

- PP-1126 changes the same install steps. Whichever merges second adapts.
- PP-1127 may solve the linter's problem with `cache-mode`. Then the ignored
  message goes.
- After the approval, PP-1014 gets a dated note through the work item skills.
- `CLAUDE.md` says that the repository has two shell files. This plan adds none.

## References

- Work item:
  `meta/work/PP-1129-serve-macos-test-jobs-from-the-maintainer-s-mac-in-one-job.md`
- Research:
  `meta/research/codebase/2026-12-30-PP-1129-macos-jobs-in-one-job-virtual-machines.md`
- Similar work: `tasks/ci_experiment/` and its import test
  `tests/unit/tasks/ci_experiment/test_gate_closure.py`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Build the program's archive from a commit, not from the folder

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: pack the files as they are in the workspace
- **Why**: the sum that a reviewer compares must belong to reviewed text. A
  file that an agent changed afterwards must not get in.
- **Cost**: a change must be committed before it can be tried on the Mac.
- **Enforced at**: `tasks/mac_vm/program_archive.py` — `latest(::@- & files(`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_program_archive.py::test_the_sources_are_those_of_the_last_commit_of_the_program`

### D2: Give Tart one list of blocked targets

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: one `--net-softnet-block` switch per rule, as the plan said
- **Why**: Tart 2.43.0 declares this switch as a single text value
  (`Run.swift`). It does not collect repeated switches, so all rules but one
  would be lost.
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/network_rules.py` — `return (_FILTER, _BLOCK + ",".join(blocks))`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_network_rules.py::test_a_second_list_is_refused_because_it_would_replace_the_first`

### D3: Let a VM live exactly as long as its connection to the keeper

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep the VM when the registrar goes away, and let it come
  back
- **Why**: no VM can be forgotten. A crash of the registrar deletes its VM.
- **Cost**: a restart of the registrar loses the running job, and the watcher
  moves it.
- **Enforced at**: `tasks/mac_vm/keeper.py` — `def _watch_the_job(`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_keeper.py::test_a_job_that_the_other_end_cancels_leaves_nothing`

### D4: Compute the image's whole sum before each VM

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: compare only the file's size and time between starts
- **Why**: it is the strict reading of "refuse a changed image".
- **Cost**: reading 50 GB before each start. The live test measures it.
- **Enforced at**: `tasks/mac_vm/keeper.py` — `if sum_of_vm(self.layout.disk_of(image.name)) != image.sum:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_keeper.py::test_a_changed_image_is_refused`

### D5: Install the start check's launcher even while its code is missing

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: build no image until the start check of phase B exists
- **Why**: the walls can be tried without it. An image without the check
  refuses every job, because a missing check is a refusal.
- **Cost**: the row "an allowed event passes" stays "not proved" until phase B
  is part of the program.
- **Enforced at**: `tasks/mac_vm/guest/prepare.py` — `from mac_vm.start_check import main`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_start_hook.py::test_anything_but_allowed_ends_the_worker`

### D6: Leave updates of macOS itself to the base

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ask for the password of `builder` at each monthly build
- **Why**: on Apple silicon such an update needs the password of an owner of
  the VM's disk, and no program here handles a password.
- **Cost**: the maintainer installs a new minor version in the base by hand.
- **Enforced at**: `tasks/mac_vm/guest/prepare.py` — `"--recommended",`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_guest_set_up.py::test_the_vm_neither_listens_nor_sleeps_nor_updates`

### D7: Show the rule for `127.0.0.0/8` without a packet

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count a failed try from the VM, as for the other three
  special ranges
- **Why**: a VM keeps such a packet to itself. A try would prove nothing, so
  the row says so.
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/walls.py` — `if name.startswith("127."):`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_walls.py::test_a_special_range_needs_its_rule`

### D8: Give the user one script per step, which runs the commands itself

- **Decided in**: implementation, at the user's request of 30 December 2026
- **Status**: active
- **Alternatives**:
  - print the commands and never run one that needs a password, as the plan said
  - shell scripts, which the repository's list of two shell files excludes
- **Why**: no value is copied by hand, each step checks itself, and each has an
  undo. The guard that no agent runs such a command is kept in another form: a
  step starts only at a terminal and only after a yes.
- **Cost**: the steps before U5 run from the workspace, which an agent can change.
  So the maintainer runs them from the reviewed commit and reads `--print` first.
- **Enforced at**:
  - `tasks/mac_vm/step_runner.py` — `if not desk.console.is_a_person:`
  - `tasks/mac_vm/setup_steps.py` — `STEPS: tuple[Step, ...] = (*_IN_ORDER, *_AT_ANY_TIME)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py`

### D9: Delete Softnet's network setting at the removal

- **Decided in**: implementation
- **Status**: superseded by D28
- **Alternatives**: leave it and mention it
- **Why**: Softnet 0.26.0 writes a lease time for macOS's own address service at
  each start (`main.rs`, `configure_bootpd`). The plan missed this change of the
  system. Everything that this work changes must go again.
- **Cost**: a value that another tool wrote in exactly the same form would go too.
- **Enforced at**: `tasks/mac_vm/steps/facts.py` — `SOFTNETS_SETTING = {`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_removal_leaves_a_network_setting_that_is_not_softnets`

### D10: Pin the newest macOS 26 image that Apple still serves

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: macOS 27, which `macos-latest` does not run
- **Why**: the image must have the major version of `macos-latest`. Apple's
  server gives the sum in a header beside the file.
- **Cost**: this version may not install in a new VM. U5 finds out. What is known
  on 30 December 2026:
  - Signing is probably not the problem. The API of ipsw.me says "unsigned", but
    its own page and AppleDB say that Apple still signs this version.
  - The version of macOS on the maintainer's Mac is the likelier problem. A user
    who installed a guest newer than the host got "A software update is required
    to complete the installation".
  - macOS 26.6 also fixes a flaw in Apple's Virtualization framework,
    CVE-2026-84562. That is a second reason to update the host.
- **Decided by the user on 30 December 2026**: the maintainer's Mac goes to macOS
  26.7.5 before U5, and not to macOS 27 (see D31). Issue 247 of openai/softnet
  reports that VMs on macOS 27 get no network address.
- **After each update of the guest**: compare `hw.memsize_usable` with
  `hw.memsize` in the VM. Some guests with macOS 26.7.x reported a memory cap.
- **Enforced at**: `tasks/mac_vm/pins.toml` — `version = "26.6.2_25G83"`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_pins.py::test_a_pin_names_one_version_and_one_sum`

### D11: Let no failed task of a Mac VM job reject a candidate

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read the failed tasks of every job, as before
- **Why**: a comparison judges GitHub's machines. A fault of the Mac is not a
  fault of the candidate.
- **Cost**: a task that fails only in a Mac VM is not seen by a comparison.
- **Enforced at**: `tasks/shared/ci_timing/figure_gathering.py` — `if not is_experiment_gate(job.name) and not job.asks_for_a_mac_vm`
- **Pinned by**: `tests/unit/tasks/shared/ci_timing/test_comparison.py::test_its_failed_task_rejects_no_candidate_and_is_told`

### D12: Name the left-out jobs in the baseline index, not only their count

- **Decided in**: implementation
- **Status**: superseded by D37
- **Alternatives**: one line with the count alone, as the plan said
- **Why**: a reader can check the count without opening the runs.
- **Cost**: the line grows with the number of jobs.
- **Enforced at**: `tasks/shared/baseline_inventory/index_document.py` — `f"{entry.run} {_cell(entry.job or '')}" for entry in figures.mac_vm_jobs`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_assembly.py::test_one_line_counts_and_names_them`

### D13: Drop a Mac VM job from the experiments' list of jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep it in the list and mark it as "not macOS"
- **Why**: every limit of the experiments counts GitHub's machines. A job that
  is not in the list can count towards none, now or later.
- **Cost**: a report on GitHub's state does not show the Mac VM jobs.
- **Enforced at**: `tasks/ci_experiment/actions_state.py` — `if job.runs_on_a_github_machine`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_mac_vm_job_takes_no_place_among_githubs_machines`

### D14: Tell a run's action from the moments that the API gives

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: leave "reopened" and "edited" to the start check alone
- **Why**: GitHub's API does not say which action started a run. A run counts as
  "opened" or "synchronize" only when it began at most two minutes after the
  pull request was made or its head was pushed. Recorded runs began 4 to 8
  seconds after.
- **Cost**: when GitHub is slower than that, the registrar refuses an allowed
  job. A pull request that is reopened within two minutes of a push passes the
  registrar, and the start check in the VM refuses it.
- **Enforced at**: `tasks/mac_vm/readers.py` — `_GITHUB_STARTS_A_RUN_WITHIN = timedelta(minutes=2)`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_readers.py::test_a_run_belongs_to_a_change_of_the_branch_for_two_minutes`
  - `tests/unit/tasks/mac_vm/test_readers.py::test_a_run_belongs_to_the_opening_for_two_minutes`
  - `tests/unit/tasks/mac_vm/test_readers.py::test_a_push_of_another_commit_started_no_run_of_this_one`

### D15: Follow a branch's changes commit by commit back to its creation

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: look only for a creation somewhere in the list
- **Why**: each change names the commit before it and after it. So a missing
  change shows as a gap, and a list that ends before the head is seen too.
- **Cost**: an answer that GitHub has not brought up to date is refused.
- **Enforced at**: `tasks/mac_vm/pushers.py` — `if found_at(change, "after") != expected or expected is None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_pushers.py::test_a_list_that_is_not_complete_is_refused`

### D16: Prove the start check with an allowed job that this program makes up

- **Decided in**: implementation
- **Status**: superseded by D35
- **Alternatives**: a test image whose list has another person
- **Why**: the wall row needs its control: a job that the real check, with its
  real shell part and as the real user, lets through. Only the test copy runs
  it, and it takes the made-up job away again.
- **Cost**: the made-up event has only the fields that the check reads.
- **Enforced at**: `tasks/mac_vm/guest/probe.py` — `def _allowed_event(probe: Probe) -> tuple[bool, object]:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_probe.py::test_it_passes_the_real_start_check`

### D17: Hand the label to the code that runs without the repository

- **Decided in**: implementation
- **Status**: active
- **Alternatives**:
  - import the label's module in `tasks/mac_vm`, as the plan allowed
  - repeat the label's beginning in `tasks/mac_vm`
- **Why**: the program on the Mac holds `tasks/mac_vm` alone, and the gate of the
  experiments holds `tasks/ci_experiment` alone. Neither can import from the
  other. So the functions take the label as an argument, and the starting file
  passes the one definition.
- **Cost**: the registrar must be handed the label too, when it is written.
- **Enforced at**: `tasks/mac_vm_on_github.py` — `from tasks.ci_experiment.mac_vm_label import (`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_on_github.py::test_the_choice_needs_no_installed_package`

### D18: Run the trial for the unit tests alone, beside PR #395

- **Decided in**: implementation, after the user's decision D52 of 30 December
  2026
- **Status**: active
- **Alternatives**: a Mac VM job for the integration and E2E tests as well
- **Why**: since PR #395 a pull request runs these two on macOS no more, so
  there is no normal job to compare a Mac VM job with. The unit tests are the
  one macOS job that a pull request still waits for.
- **Cost**: the choosing job's "longest job first" has one job to place, so its
  order is not tried yet.
- **Enforced at**: `tasks/mac_vm/allowed.py` — `MacVmJob(id="test-unit-mac-vm", name="unit", test_step="Run unit tests"),`
- **Pinned by**: `tests/unit/tasks/test_mac_vm_workflow.py::test_every_listed_job_is_in_the_workflow`

### D19: State every condition of the rules in the job's own `if`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ask only for the choice and the first attempt, as the plan's
  example did
- **Why**: a mistake in the choosing job alone must not send a fork or a push to
  the Mac. The workflow test asks for this one text, so a weaker condition fails.
- **Cost**: the same rule stands in two places.
- **Enforced at**:
  - `.github/workflows/main.yml` — `&& github.event.pull_request.head.repo.full_name == github.repository`
  - `tests/unit/tasks/mac_vm_workflow_rules.py` — `if " ".join(str(job.get("if")).split()) != condition_of(listed):`
- **Pinned by**: `tests/unit/tasks/test_mac_vm_workflow.py::test_a_broken_copy_of_the_mac_vm_job_is_found_and_named`

### D20: Do nothing in the choosing job while the switch is not set

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: check out `main` and read the switch on each pull request
- **Why**: with no switch there is nothing to choose. The job then only reports
  its CPU count, needs no answer from GitHub, and also works in the pull request
  that adds it, when `main` does not hold its code yet.
- **Cost**: an empty switch is judged in the workflow and not in the Python code.
- **Enforced at**: `tests/unit/tasks/test_mac_vm_workflow.py` — `assert [step["if"] for step in others] == [WHILE_THE_SWITCH_IS_SET] * 2`
- **Pinned by**: `tests/unit/tasks/test_mac_vm_workflow.py::test_it_does_nothing_without_a_switch_or_a_pull_request`

### D21: Let every other job ask only for GitHub's own machines

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: look for the label's beginning in each job
- **Why**: GitHub compares labels without regard to capitals, and an expression
  can build any text. So the test names what is allowed, GitHub's own forms of
  `ubuntu-` and `macos-`, and refuses all else, in each workflow file, those of experiments included.
- **Cost**: another kind of runner needs a change of this rule first.
- **Enforced at**: `tests/unit/tasks/mac_vm_workflow_rules.py` — `GITHUBS_LABELS = re.compile(`
- **Pinned by**: `tests/unit/tasks/test_mac_vm_workflow.py::test_no_other_job_may_reach_the_mac`

### D22: Tell what U3 made by its identity, and never adopt a namesake

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: judge by name and owner; take over what has the right owner
- **Why**: a name can belong to somebody else, and a deletion cannot be undone.
  An identity is noted even when the person stops during the creation.
- **Cost**: when the note is lost, or the Mac loses power in the second between
  a creation and its note, a person must delete that part by hand. macOS deletes
  an account by name only, so its identity is compared just before.
- **Enforced at**: `tasks/mac_vm/steps/made_here.py` — `def identity(self, desk: Desk) -> str:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_what_somebody_else_made_is_neither_changed_nor_deleted`

### D23: Build the program's folder aside, and never repair it

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: leave the folder `run` out of the recursive commands
- **Why**: one rename puts the whole folder in place, so it is absent or whole,
  and root never walks through a folder that `ci-vm` can change at that time. An
  old folder is deleted only after `ci-vm` signed out.
- **Cost**: a damaged installation needs `--undo` first, and an upgrade needs one
  more sign-out.
- **Enforced at**: `tasks/mac_vm/steps/install_programs.py` — `sudo("/bin/mv", _NEW, ROOT),`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_everything_gets_its_owner_where_only_root_can_look`

### D24: Call a VM ready only after a page over HTTPS, and refuse no later job

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: after such a failure, refuse all jobs until a check passes
- **Why**: each new VM makes this check before a runner is registered. A refusal
  would need a second kind of check that starts a VM too.
- **Cost**: while the network of VMs is broken, each job costs a few minutes.
- **Enforced at**: `tasks/mac_vm/tart.py` — `def wait_until_online(`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_keeper.py::test_a_vm_without_a_network_is_not_ready_and_leaves_its_place`

### D25: End every VM at an ordinary stop of the keeper

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: let the job finish, and stop then
- **Why**: without a keeper a VM has no time limit and no watch of the network.
- **Cost**: a stop loses the running job, and the watcher moves it.
- **Enforced at**: `tasks/mac_vm/keeper.py` — `keeper.finish(served)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_keeper.py::test_an_ordinary_stop_ends_the_vm_and_waits_for_it`

### D26: Let IPv6 packets leave the VM without the host's help

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: a default route through the card alone
- **Why**: Softnet drops the VM's questions for its neighbours. So no packet to a
  target would ever leave, and the row would say nothing. The test copy enters
  the host's card, which it knows from version 4, by hand.
- **Cost**: only the live test shows that macOS takes these entries. If not, the
  rows are "not proved", and never "proved".
- **Enforced at**: `tasks/mac_vm/guest/probe.py` — `def _version_6_on(probe: Probe)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_walls.py::test_an_open_wall_fails`

### D27: Excuse a device only when Tart refuses its switch

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: excuse each VM that does not start with the device
- **Why**: Tart's parser ends with the code 64 for a switch that it does not
  take. A slow or broken start must not count as "cannot be switched on".
- **Cost**: another kind of failure stops the wall tests.
- **Enforced at**: `tasks/mac_vm/keeper.py` — `TART_REFUSES_THE_SWITCH = 64`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_wall_site.py::test_a_device_vm_that_fails_in_another_way_excuses_nothing`

### D28: Ask about a lease time that these programs do not write

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active, supersedes D9
- **Alternatives**: leave another value without a word; delete each value
- **Why**: a process in `ci-vm` can start Softnet with any lease time. The form of
  the setting is Softnet's own, so an odd value is a sign of such a process. The
  escape looks for it too.
- **Cost**: one question more. A setting in another form is still left alone.
- **Enforced at**: `tasks/mac_vm/steps/facts.py` — `def _ask_about_an_odd_lease_time(desk: Desk) -> None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_an_odd_lease_time_in_softnets_form_is_told_and_asked_about`

### D29: Go on with the escape after a failed deletion

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: stop at the first error, as each other step does
- **Why**: each deletion takes something from a hostile account. Only two things
  stop it: a program that cannot be ended, and a log that cannot be copied, until
  the person says yes. The last check tells what is left, and the notes about it
  stay, so that the step can run again.
- **Cost**: the text of an error can be some lines above the end.
- **Enforced at**: `tasks/mac_vm/steps/emergency_stop.py` — `*delete_the_agreed_volume(may_fail=True),`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_failure_does_not_keep_the_escape_from_the_account`

### D30: Count a restart only with a VM that was ready before it

- **Decided in**: the fixes after the first review of PR #398
- **Status**: active
- **Alternatives**: a constant control, as before
- **Why**: an empty list after a restart proves nothing if the list was empty
  before. The step notes the name of the VM and the start of the Mac in which it
  ran.
- **Cost**: when the window is closed long before the restart, the keeper deletes
  that VM itself, and the row still counts. A run without a restart starts a new
  VM.
- **Enforced at**: `tasks/mac_vm/steps/test_walls.py` — `def _was_restarted_with_a_vm(desk: Desk) -> bool:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_wall_site.py::test_nothing_after_the_restart_counts_only_with_a_vm_before_it`

### D31: Update the Mac to macOS 26.7.5 before U5, and wait for the maintainer

- **Decided in**: the user's choice of 30 December 2026
- **Status**: active
- **Alternatives**: keep the present version; macOS 27
- **Why**: a host that is older than its guest may not install it, and macOS 26.6
  fixes a flaw in Apple's virtualisation. On macOS 27, VMs with Softnet may get no
  network.
- **Cost**: the set-up steps wait until the maintainer is back at the Mac.
- **Enforced at**: nothing in code. U5 starts after the update
- **Pinned by**: no test

### D32: Give the tests of the start hook a worker of their own

- **Decided in**: a failed run of PR #399
- **Status**: active
- **Alternatives**: skip these tests on GitHub's machines
- **Why**: the hook ends each program named `Runner.Worker`. On GitHub's machines
  that is the program that runs the tests. So each test passes a new name, and one
  test reads the text of the real hook without running it.
- **Cost**: the real name is tested as text only.
- **Enforced at**: `tests/unit/tasks/mac_vm/safe_hook.py` — `def new_worker_name() -> str:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_start_hook.py::test_no_test_can_end_the_worker_of_the_machine_that_runs_it`

### D33: Admit only pull requests that go into `main`

- **Decided in**: the fixes after the first review of PR #399
- **Status**: active
- **Alternatives**: look at the head branch alone
- **Why**: the rules now name every branch that a run is made from. The rules,
  both readers, the start check and the job's own `if` ask for it, so no single
  mistake lets another base through.
- **Cost**: a stacked pull request uses GitHub's machines until it goes into
  `main`.
- **Enforced at**:
  - `tasks/mac_vm/rules.py` — `if (job.base_repository, job.base_branch) != allowed.BASE:`
  - `.github/workflows/main.yml` — `&& github.event.pull_request.base.ref == 'main'`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_readers.py::test_any_other_case_is_refused_with_its_reason`
  - `tests/unit/tasks/mac_vm/test_readers.py::test_a_base_that_changed_after_the_choice_is_refused`
  - `tests/unit/tasks/mac_vm/test_start_check.py::test_the_chosen_job_with_another_base_is_refused`

### D34: Let the Mac VM job use no cache at all

- **Decided in**: the fixes after the first review of PR #399
- **Status**: active
- **Alternatives**: restore and never save, as the plan and the item said
- **Why**: a cache holds what an earlier run wrote. Without one, a job depends
  only on the image, its commit and pinned downloads. The two actions of the job
  were read: `mise-action` has a cache and a switch for it, `checkout` has none.
  `cache-mode: none` also closes the way for a step that nobody thought of.
- **Cost**: each job downloads its tools. The trial measures the time.
- **Enforced at**:
  - `.github/workflows/main.yml` — `cache-mode: none`
  - `tests/unit/tasks/mac_vm_workflow_rules.py` — `def _uses_no_cache(step: Step) -> bool:`
- **Pinned by**: `tests/unit/tasks/test_mac_vm_workflow.py::test_a_broken_copy_of_the_mac_vm_job_is_found_and_named`

### D35: Let each row of the start check differ from its control in one thing

- **Decided in**: the fixes after the first review of PR #399
- **Status**: active, supersedes D16
- **Alternatives**: a false event without a chosen job, as before
- **Why**: such an event is refused because it cannot be read. An image whose
  rules admit everybody would refuse it too. The row now takes the made-up allowed
  job and changes its sender. The other row takes the same job and moves the
  check's Python away. The keeper still tries the false event before each job.
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/walls.py` — `("somebody else's job", judged(job_of_somebody_else())),`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_probe.py::test_the_same_job_of_somebody_else_is_refused`
  - `tests/unit/tasks/mac_vm/test_probe.py::test_somebody_elses_job_differs_in_one_field`

### D36: Count a run that waits only for a Mac VM as a run in progress

- **Decided in**: the fixes after the first review of PR #397
- **Status**: active
- **Alternatives**: take such a run for a finished one
- **Why**: GitHub lists a job only once the jobs that it needs have ended. A run
  that shows no other open job can still ask for a machine of GitHub's in a
  moment. Then an experiment would start over the limit.
- **Cost**: a trial job that nobody takes can hold back experiments until its
  run is cancelled.
- **Enforced at**: `tasks/ci_experiment/actions_state.py` — `in_progress=run.is_in_progress,`
- **Pinned by**: `tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_run_that_waits_only_for_a_mac_vm_may_still_list_a_later_job`

### D37: Say nothing of Mac VM jobs in the baseline index

- **Decided in**: the fixes after the first review of PR #397
- **Status**: active, supersedes D12
- **Alternatives**: gather them from the runs that were left out
- **Why**: the set of a baseline refuses each run in which such a job ran, so the
  line could never appear. The refusal already names the job.
- **Cost**: none
- **Enforced at**: `tasks/shared/ci_timing/qualification.py` — `if job.ran_in_a_mac_vm:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_figures.py::test_it_is_in_no_figure_or_queue`

### D38: Read a runner's labels for each instance of a job

- **Decided in**: the fixes after the first review of PR #397
- **Status**: active
- **Alternatives**: support only a label that is written plainly
- **Why**: the generator and the run records already read the labels of a matrix
  and of a group. One rule for all of them is shorter than an exception.
- **Cost**: the inventory now also reads the system of a job like `test-e2e`,
  whose label a matrix replaces. It refused such a job before when no run had
  run it.
- **Enforced at**: `tasks/shared/baseline_inventory/workflow_jobs.py` — `def runs_in_a_mac_vm(self, instance: str) -> bool:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_inventory/test_workflow_jobs.py::test_an_instance_runs_in_a_mac_vm_by_its_own_labels`

### D39: Keep the watcher and the registrar's reader before they have a caller

- **Decided in**: the fixes after the first review of PR #399
- **Status**: active
- **Alternatives**: move them to the pull requests of phases D and E
- **Why**: they share the rules and their recorded answers with the start check.
  A change of a rule, like D33, then reaches all of them at once.
- **Cost**: code that nothing runs yet. Its tests hold it.
- **Enforced at**: `tasks/mac_vm_on_github.py` — `case "watch":`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_on_github.py::test_the_watch_needs_no_installed_package`

### D40: Merge the three pull requests together, through PR #399

- **Decided in**: the fixes after the first reviews
- **Status**: superseded by D46
- **Alternatives**: move each fix into the pull request that it belongs to
- **Why**: all fixes are commits on top of the stack, so that each review can be
  followed. The tests of PR #398 without them end the runner that runs them.
- **Cost**: PR #397 and PR #398 must not merge alone.
- **Enforced at**: nothing in code. The three descriptions say it
- **Pinned by**: no test

### D41: Answer for the macOS tools in the test of what a VM left behind

- **Decided in**: a failed run of PR #399
- **Status**: active
- **Alternatives**:
  - make the probe work without a keychain
  - run the test on macOS only
- **Why**: the probe asks `/usr/bin/security`, which only macOS has. On Linux
  that is an error, and an error counts as "nothing found". The probe itself only
  ever runs in a macOS guest, so its code stays as it is. A probe that went on
  without the tool could miss a keychain entry in silence. With a stand-in for
  the two tools, the test runs on both systems and compares each mark by name.
- **Cost**: the real `security` and `pgrep` are tried in stage 1 only.
- **Enforced at**: `tasks/mac_vm/guest/probe.py` — `"/usr/bin/security", "find-generic-password", "-s", mark`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_probe.py::test_what_macos_finds_counts_too`

### D42: Use the official Softnet 0.26.0 and accept its open reports

- **Decided in**: the maintainer's choice (decision D61) of 30 December 2026
- **Status**: active
- **Alternatives**:
  - a cut-down Softnet without these options: 12 lines added and 142 removed.
    It was not compiled
  - the official one for the trial only, and a decision again before stage 3
- **Why**: it is the maintainer's choice.
- **Cost**: the risk is accepted. Hostile code that escapes into the account
  `ci-vm` can start Softnet with options that keep root rights or redirect ports
  of the Mac. Each later change of the Softnet pin first checks whether the open
  reports are fixed.
- **Enforced at**: `tasks/mac_vm/pins.toml` — `8469759f9cdfaaba52a150b629877985129308461702bc074c3ad7727837db82`
- **Pinned by**: no test

### D43: Find what U3 made under any name, and refuse a renamed account

- **Decided in**: the fixes after the second review of PR #399
- **Status**: active, adds to D22, changed by D59 for the emergency stop
- **Alternatives**: refuse a renamed volume too; delete a renamed account by its
  new name
- **Why**: macOS deletes a volume by its identity, so its name does not matter. It
  deletes an account and a group by name only, and the other commands use the name
  `ci-vm` as well. Only an administrator can rename them.
- **Cost**: after such a rename, the person gives the old name back first. Until
  then each step stops, also the escape, and says so.
- **Enforced at**: `tasks/mac_vm/steps/made_here.py` — `def _stop_at_a_new_name(self, desk: Desk) -> None:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_renamed_volume_is_still_found_and_deleted`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_renamed_account_or_group_is_refused_and_keeps_its_note`

### D44: Delete a folder in `/opt` only with our sign in it or with a note

- **Decided in**: the fixes after the second review of PR #399
- **Status**: active
- **Alternatives**: the note alone; the sign alone
- **Why**: the sign, `program/COMMIT`, needs no note, and only root can write it.
  A deletion that stops halfway may have taken the sign already, so the folder is
  noted just before. The download folder has no sign and is noted when it is made.
- **Cost**: when both are lost, a person deletes the folder by hand. The escape
  goes on beside a foreign folder, and then does not say "Done".
- **Enforced at**: `tasks/mac_vm/steps/our_folders.py` — `def is_ours(self, desk: Desk) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_folder_that_somebody_else_made_is_left_alone`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_deletion_of_the_programs_that_stopped_halfway_goes_on`

### D45: Judge IPv6 by the Mac's own count of packets

- **Decided in**: the fixes after the second review of PR #399
- **Status**: active, adds to D26
- **Alternatives**: a capture on the Mac, which needs root's right for a program
  that runs on; a route back to the VM, one more change to the system; call the
  rows "not proved", so that the wall tests could never pass
- **Why**: a TCP answer to the VM's made-up address finds no way back, so an open
  wall could look closed. macOS counts the packets of each card, and everybody may
  read that. Packets to many receivers are left out, because the Mac counts its
  own among them.
- **Cost**: only the live test shows that this count rises for the VMs' card. A
  count that cannot be read gives "not proved".
- **Enforced at**: `tasks/mac_vm/wall_site.py` — `def single_packets_of_version_6_in(counts: str) -> int | None:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_walls.py::test_an_ipv6_packet_that_gets_no_answer_back_is_open`
  - `tests/unit/tasks/mac_vm/test_walls.py::test_no_ipv6_row_is_proved_when_its_control_fails`

### D46: Merge the three pull requests as part of one common stack

- **Decided in**: the coordinator's order of 31 December 2026
- **Status**: active, supersedes D40
- **Alternatives**: merge them through PR #399 alone
- **Why**: PR #402 and PR #401 lie below them and change the same workflow. One
  merge of the whole stack needs one run of the checks.
- **Cost**: PR #397 and PR #398 still must not merge alone.
- **Enforced at**: nothing in code. The three descriptions say it
- **Pinned by**: no test

### D47: Count the time limit from before the job starts

- **Decided in**: the search for the cause of an unstable test, after the merge
- **Status**: active
- **Alternatives**: change the test alone, and let it wait until the keeper has
  read its clock
- **Why**: the keeper read its clock only after it had said "started" or "ready".
  A Mac that slept in that moment gave the job a full new limit when it woke. A
  test that waits would have hidden this.
- **Cost**: the time that Tart needs to hand over the configuration counts too.
  The program's archive gets a new sum.
- **Enforced at**: `tasks/mac_vm/keeper.py` — `deadline = self.clock() + self.timing.job_limit`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_keeper.py::test_a_sleep_while_the_runner_starts_counts_for_the_time_limit`
  - `tests/unit/tasks/mac_vm/test_keeper.py::test_a_sleep_right_after_ready_counts_for_the_limit_of_a_test_copy`

### D48: Read the end of a VM first and its cause after that

- **Decided in**: the search for the cause of an unstable test, after the merge
- **Status**: active
- **Alternatives**: accept "the VM failed" as a second right answer in the tests
- **Why**: the keeper names a cause before it stops a VM. Whoever reads the end
  first therefore always finds the cause. In the other order, a network change
  could be logged as "the VM failed".
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/keeper.py` — `has_ended = vm.process.poll() is not None`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_keeper.py::test_the_cause_is_named_although_the_vm_ended_at_the_same_moment`

### D49: Ask for Full Disk Access before the account step changes anything

- **Decided in**: a review of the steps before their first run
- **Status**: active
- **Alternatives**: let the last command fail and explain it then; leave the
  volume in Time Machine's list without `-v`, which Apple's manual calls
  undefined
- **Why**: `tmutil addexclusion -v` needs root and this right. Without a word on
  it, the step stopped at its last command, after it had made the account and
  the volume. The step tries Time Machine's settings file, which macOS shows
  only to a program with this right. That needs no root and changes nothing.
- **Cost**: a terminal with this right gives it to each program in it. The step
  says so and reminds at its end. When the file is not there, the step asks. The
  refusal was tried with a stand-in only.
- **Enforced at**: `tasks/mac_vm/steps/create_account.py` — `def _stop_without_full_disk_access(desk: Desk) -> None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_terminal_without_full_disk_access_changes_nothing`

### D50: Name a page for each sum that install-programs asks about

- **Decided in**: a review of the steps before their first run
- **Status**: active
- **Alternatives**: repeat all four sums in the description of each pull request
  that changes the program
- **Why**: the newest such pull request showed only our program's sum, so the
  honest answer was no. The three pinned sums are in the commit, and do not
  change with our program.
- **Cost**: the person opens two pages. A pull request that changes
  `tasks/mac_vm` must give the new sum in its description.
- **Enforced at**: `tasks/mac_vm/steps/install_programs.py` — `def _say_where_the_sums_are(desk: Desk) -> None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_question_about_the_sums_says_where_each_one_is`

### D51: Keep the image of a program that an upgrade put aside

- **Decided in**: a review of the steps before their first run
- **Status**: active
- **Alternatives**: copy the old record into the new folder
- **Why**: the plan says that the old image serves again after the undo. But
  make-base-image took it for a leftover, because the new folder has no record
  yet. The old folder still has one, and it goes with the old program.
- **Cost**: two job images share the volume until the upgrade ends.
- **Enforced at**: `tasks/mac_vm/image.py` — `def _noted_images(self) -> set[str]:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_image.py::test_an_upgrade_keeps_the_old_image_until_the_old_program_goes`

### D52: Leave Softnet's network setting to the removal and the emergency stop

- **Decided in**: a review of the steps before their first run
- **Status**: active, adds to D28
- **Alternatives**: delete it in the undo of make-base-image, or in that of
  install-programs
- **Why**: make-base-image causes it, but runs in an account without root's
  right. The undo of install-programs also serves as a repair, and the next
  start of a VM would write the setting again. So make-base-image names the
  setting and the two commands that delete it.
- **Cost**: whoever takes back one step after the other runs the removal at the
  end.
- **Enforced at**: `tasks/mac_vm/steps/make_base_image.py` — `"one network setting of the whole Mac: at each start of a machine, "`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_base_names_the_setting_of_softnet_and_its_removal`

### D53: Complete the decision with a yes only

- **Decided in**: a review of the steps before their first run
- **Status**: active, changed by D60
- **Alternatives**: count each answer as done, and let start-trial read it
- **Why**: each step asks whether the one before is complete. A later step could
  forget to read the answer, and would take a no for a yes.
  An answer names the commit of the program that was judged, because an upgrade
  brings other walls.
- **Cost**: after a no, the step can be run again and asks again. After an
  upgrade the person decides once more.
- **Enforced at**: `tasks/mac_vm/steps/decide.py` — `def said_yes(desk: Desk) -> bool:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_no_is_shown_as_a_no_and_completes_nothing`

### D54: Show the noted volume, and delete it only by its name or a yes

- **Decided in**: a review of the steps before their first run
- **Status**: active, adds to D22 and D43
- **Alternatives**: keep the note where only root can write; compare the name
  with `ci-vm`
- **Why**: the note is a plain file that any program of the maintainer's account
  can change, and the steps deleted whatever it named. The name alone is no
  proof (D22), and a renamed volume must still go (D43). So `diskutil` shows
  what the volume is, and the person types its present name. create-account
  makes a volume without a role, beside macOS on the same disk. A volume with a
  role, in the start-up group, on another disk or with the home folder is
  therefore never ours. The command deletes the volume that was shown, also when
  the note changes after the answer.
  When the emergency stop refuses a volume, it forgets the note, because its
  check could otherwise never pass. The undo and the removal ask before they
  forget it.
- **Cost**: a plain volume of the maintainer's on the same disk is kept from a
  changed note only by the person who reads its name. The emergency stop asks one
  question more. A no or a refusal there keeps the volume, and the rest goes on
  (D29).
- **Enforced at**: `tasks/mac_vm/steps/volume_to_delete.py` — `def _reasons_to_keep(volume: Volume, disk: StartUpDisk) -> list[str]:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_changed_note_never_deletes_a_volume_that_the_mac_needs`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_only_the_volumes_own_name_deletes_it`

### D55: Let make-base-image check the version of macOS

- **Decided in**: a review of the steps before their first run
- **Status**: active, adds to D31
- **Alternatives**: warn and go on
- **Why**: D31 was held by nothing. make-base-image takes macOS 26.7.5 and each
  later macOS
  26. On an older one it names Software Update and stops. On macOS 27 it stops
  too, because VMs with Softnet may get no network there.
- **Cost**: a move to macOS 27 needs a change of this check.
- **Enforced at**: `tasks/mac_vm/steps/make_base_image.py` — `_LEAST_MACOS = (26, 7, 5)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_base_is_not_begun_on_another_macos`

### D56: Stop the removal when the switch on GitHub cannot be read

- **Decided in**: a review of the steps before their first run
- **Status**: active
- **Alternatives**: take no answer for "not set", as before
- **Why**: a sign-in that may read runners but not variables would have left the
  switch on GitHub without a word.
- **Cost**: the removal needs a working `gh` sign-in. It already asked for the
  number of runners.
- **Enforced at**: `tasks/mac_vm/steps/remove_everything.py` — `if not listed.worked:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_switch_that_cannot_be_read_is_not_taken_for_a_missing_one`

### D57: Call each step by what it does

- **Decided in**: the maintainer's feedback of 1 January 2027
- **Status**: active
- **Alternatives**: keep the numbers of the plan; keep them as second names
- **Why**: "u3" says nothing to the person who runs it. A name says what
  happens, and `mise run mac-vm:setup` gives the order as "step 3 of 7". The
  order is in one place, and a test compares the descriptions of the tasks with
  it. Nobody had run a step, so no old name or old note is read.
- **Cost**: older documents and the first 48 entries here use the old names. The
  table under "Names" translates them.
- **Enforced at**: `tasks/mac_vm/setup_steps.py` — `def _in_order(*steps: Step) -> tuple[Step, ...]:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_each_step_says_which_one_of_how_many_it_is`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_no_text_of_a_step_speaks_in_numbers_of_the_plan`

### D58: Keep the pinned archives, and not Homebrew

- **Decided in**: the maintainer's choice of 1 January 2027
- **Status**: active
- **Alternatives**: install Tart, Softnet and Python with Homebrew
- **Why**: Homebrew was looked at again at the maintainer's wish. The tap
  `openai/tools` has the same versions and sums. But `/opt/homebrew` belongs to
  the maintainer's account, so an agent could change a program there. A `brew
  upgrade` changes the versions without our check, and it drops Softnet's root
  right. The pinned archives go into a folder that only root can change.
- **Cost**: a new version needs a pull request that changes the pins.
- **Enforced at**: `tasks/mac_vm/steps/install_programs.py` — `if name != "program" and found != pinned(name).sha256:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_wrong_sum_installs_nothing`

### D59: End the programs of `ci-vm` before any note is compared

- **Decided in**: the second review of PR #419
- **Status**: active, changes D43 for the emergency stop
- **Alternatives**: compare the notes first, as before; find the account by its
  noted identity
- **Why**: with a lost note the emergency stop ended at its first check, and the
  hostile programs ran on. Ending a program deletes nothing, so it needs no note.
  Only an account without a note is asked about. Its timed programs stay, because
  taking them away deletes them. The sign-in is switched off with `pwpolicy`,
  which belongs to the account and goes with it. `launchctl disable` would stay for
  the next account with the same number. The programs are found by the fixed name
  `ci-vm` and never by the note. Otherwise a changed note could end the
  maintainer's own programs. What has no note, or another name, stays, and the rest
  goes on. A note that names something of the maintainer's or of macOS is wrong and
  is forgotten, and no step advises a new name for it. A log that cannot be copied
  keeps the volume after a no, but no longer stops the step (D29). The end says what was ended, what stays and how to delete it. The removal
  also ends the service before it compares the notes.
- **Cost**: the programs of an account that was renamed are not ended. The step
  says so and names the command. Nobody tried
  `pwpolicy` on a real Mac.
- **Enforced at**: `tasks/mac_vm/steps/emergency_stop.py` — `_ask_about_an_unknown_account,`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_escape_ends_the_programs_also_without_a_note`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_a_changed_note_never_ends_the_programs_of_another_account`

### D60: Tie the decision to the walls that were judged

- **Decided in**: the second review of PR #419
- **Status**: active, changes D53
- **Alternatives**: tie it to the program's commit alone
- **Why**: a yes stayed valid after a new image, and after wall tests that failed.
  The answer now names the program, the image and the run of the tests. It counts
  only while that run still stands.
- **Cost**: the monthly image needs a new answer, about 5 minutes.
- **Enforced at**: `tasks/mac_vm/steps/test_walls.py` — `def walls_that_hold(desk: Desk) -> dict[str, str] | None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_an_answer_counts_only_for_the_walls_that_were_judged`

### D61: Pack our program only in a jj workspace

- **Decided in**: the second review of PR #419
- **Status**: active
- **Alternatives**: pack with git as well
- **Why**: the program is packed with jj. In a plain git clone it failed with an
  unclear error. In a clone inside a jj workspace, jj would have packed the program
  of the workspace around it. The folder itself must now be the root of a workspace.
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/program_archive.py` — `def _require_a_workspace(folder: Path) -> None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_program_archive.py::test_a_git_clone_inside_a_workspace_is_not_taken_for_it`

### D62: Hold the pretended Mac against the real tools

- **Decided in**: the first run of `install-programs` on a Mac
- **Status**: active
- **Alternatives**: correct the one fault alone
- **Why**: `stat` with `%Lp` leaves out the digit of the set-user-id right, and the
  pretended Mac of the tests showed it. So a correct installation failed its check.
  What needs no root and changes nothing is now also asked of the real tool. The
  other outputs are recorded ones, without personal details. The same look found
  that `crontab -r` asks a question at a terminal, that macOS gives each VM network
  a default route of its own, that `arp` lists group addresses and the Mac itself,
  and that a card without an address server gives itself an address in
  169.254.0.0/16.
- **Cost**: these tests run only on macOS. What needs root, the account `ci-vm` or a
  running machine is still taken from a manual, a source or a report.
- **Enforced at**: `tasks/mac_vm/steps/facts.py` — `def owner_and_mode(path: str) -> Callable[[Desk], str]:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_real_tools.py::test_stat_tells_every_digit_of_a_mode`

### D63: Count an account as signed out when only macOS's own services run for it

- **Decided in**: the first run of `install-programs` on a Mac
- **Status**: active
- **Alternatives**: wait until no program runs; end all of them with root's right
- **Why**: macOS runs services for `ci-vm`, such as `cfprefsd`, although nobody has
  signed in. So each deletion asked for a sign-out that cannot be done. Programs in
  `/System/Library`, `/usr/libexec` and `/usr/sbin` no longer count, apart from
  the sign-in window and a virtual machine. What is left is ended with root's right
  before a deletion, because a program can give itself such a name. The emergency
  stop goes on only when none is left.
- **Cost**: a hostile program with such a name that starts itself again at once can
  outlive a removal. Before, it held the removal up. It is the emergency stop's work.
- **Enforced at**: `tasks/mac_vm/steps/facts.py` — `def account_is_signed_out(desk: Desk) -> bool:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_an_installed_program_goes_and_comes_again_beside_the_account`
  - `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_programs_stay_while_the_account_is_signed_in`

### D64: Copy the log of a volume without a note before its deletion is advised

- **Decided in**: the first run of `install-programs` on a Mac
- **Status**: active, adds to D59
- **Alternatives**: name the log in the advice alone
- **Why**: with a lost note the emergency stop advised to delete the volume by hand and
  said nothing of the log on it, the only evidence. Copying deletes nothing, so it
  needs no note. Each copy goes to a new folder that root makes, and only a real
  folder counts as the log. Otherwise `ci-vm` could make the log a link and have a
  second copy write elsewhere as root. When the copy fails, the advice first gives the command for it.
- **Cost**: the log of a volume that somebody else named `ci-vm` may be copied for
  root.
- **Enforced at**: `tasks/mac_vm/steps/emergency_stop.py` — `def _keep_the_log_of_an_unknown_volume(desk: Desk) -> None:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_setup_steps.py::test_the_log_of_a_volume_without_a_note_is_copied_first`

### D65: Pack the label's module into the program

- **Decided in**: implementation
- **Status**: active, adds to D17
- **Alternatives**:
  - let the workspace's command pass the label
  - repeat the label's beginning in `tasks/mac_vm`
- **Why**: an agent can change the workspace, and the sum covers what is packed. So
  the one definition is packed from the same commit, and the launcher hands it over.
- **Cost**: a change of the label alone needs a change of `tasks/mac_vm` to reach the
  Mac. Until then no job is found, which is safe.
- **Enforced at**: `tasks/mac_vm/program_archive.py` — `"program/mac_vm_label.py": sources.files[LABEL_MODULE],`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_package.py::test_the_registrar_runs_from_the_archive_alone`

### D66: Let only a person start the service, after the yes of step 7

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: a step start-trial of its own; no question at each start
- **Why**: the switch and a runner are what lets a job in. An agent in the
  maintainer's account must not turn them on by itself. The stop needs neither a
  person nor a yes, because it only makes things safer.
- **Cost**: a yes at each start.
- **Enforced at**: `tasks/mac_vm/serving.py` — `if not desk.console.is_a_person:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_serving.py::TestTheStartCommand::test_the_switch_stays_off_when_it_cannot_serve`

### D67: Ask everything anew in the last look before a registration

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ask for changes only, as in the other looks
- **Why**: while a VM starts, somebody can push, change the base or clear the switch.
  The last look therefore takes no kept answer, must end within a minute, and must
  find the very same job. The age of the job is compared once more after it.
- **Cost**: six questions for each job that gets a VM.
- **Enforced at**: `tasks/mac_vm/registrar.py` — `if self.jobs.admitted_by_new_answers(job.run, job.number) != job:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_registrar.py::TestWhoGetsIn::test_a_change_while_the_machine_starts_is_seen`
  - `tests/unit/tasks/mac_vm/test_registrar.py::TestWhoGetsIn::test_the_last_look_asks_everything_anew`

### D68: Count as refusals what the rules or the machine refused

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: count each job that gets no runner
- **Why**: the plan left open what counts. A closed pull request, a newer push, a
  push by somebody else and a poor moment of the Mac are everyday events, and three
  of them in an hour must not stop the service. These count: a refusal by the rules,
  a second job of the run that asks for a label of the Mac, a job that ended in the
  VM before its first step, unless the keeper ended the VM or somebody cancelled the
  job, and a runner that ended without its own job. The last one is what an attack
  with the same label looks like.
- **Cost**: a runner that fails three times in an hour for a harmless reason stops
  the service too.
- **Enforced at**: `tasks/mac_vm/registrar.py` — `self._refuse(machine.job, Obstacle.RUNNER_LEFT_ITS_JOB)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_registrar.py::TestThreeRefusals`

### D69: Give each job one try

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: ask the keeper again at the next look
- **Why**: each try reads the whole image and starts a VM, and a job that waits is
  the watcher's work. A poor moment that the registrar sees itself, such as battery
  power, costs no try.
- **Cost**: in the trial, which has no watcher yet, such a job waits until its run is
  cancelled.
- **Enforced at**: `tasks/mac_vm/registrar.py` — `self._tried.add(job)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_registrar.py::TestALimitOfTheMac::test_what_the_keeper_refuses_gets_no_runner`

### D70: Name the raw disk format, which does not leak

- **Decided in**: implementation, from the sources of Tart 2.43.0 and its issue 1427
- **Status**: active
- **Alternatives**: rely on Tart's default; ASIF, which Tart calls faster
- **Why**: `tart list` asks `diskutil` about each disk in the ASIF format, and that
  leaks kernel memory on macOS 27. A report there found no leak on macOS 26.6.1,
  and none for a raw disk on macOS 27. `tart create` makes a raw disk when no format
  is named (`Create.swift`), and a clone keeps the format. So a base from before this
  change is raw too. The format is named now, so that another default in a later
  Tart changes nothing.
- **Cost**: none
- **Enforced at**: `tasks/mac_vm/tart.py` — `"--disk-format=raw",`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_image.py::test_the_base_is_made_from_the_checked_image_with_the_walls_up`

### D71: Know our own runners by a note, not by their looks

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: remove each runner whose name has our form
- **Why**: any administrator of the repository can choose a name of our form. Each
  name has a random part and is noted before GitHub hears it. So also a registration
  whose answer was lost is found and removed, and any other runner stops the service.
- **Cost**: when the note is lost after a crash, a person removes the old runner on
  GitHub.
- **Enforced at**: `tasks/mac_vm/runners.py` — `if registered - set(self._own()):`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_registrar.py::TestTheRunners::test_one_that_looks_like_ours_and_is_not_noted_is_unknown`
  - `tests/unit/tasks/mac_vm/test_registrar.py::TestTheRunners::test_a_registration_whose_answer_was_lost_is_removed`

### D72: Read GitHub through the recorded form of `gh api --include`

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: read only the document and the exit code
- **Why**: "not found", "not changed" and an error all end `gh` with the code 1, and
  only the status tells them apart. The form was recorded with real questions that
  change nothing: the first line ends in another way than the headers. An answer in
  another form is an error.
- **Cost**: a later `gh` with another form serves nothing until this is corrected.
- **Enforced at**: `tasks/mac_vm/github.py` — `first = _FIRST_LINE.match(told)`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_github.py::test_any_other_answer_to_a_read_is_an_error_without_its_text`

### D73: Clear the switch until it is clear or off by itself

- **Decided in**: the fixes after the review of phase D
- **Status**: active
- **Alternatives**: try a few times and then only say so
- **Why**: a Mac that wakes without a network failed each of a few quick tries, and the
  switch stayed on for hours with nobody serving. The registrar now tries until the
  end time of its own start. Only Ctrl-C, Ctrl-\ or a stop at once ends the tries. A
  closed window and an ordinary `mac-vm:stop` do not: both want the switch off, and
  nobody else would try. The ten minutes of silence count from the first question
  without an answer, because a sleep is none. Ctrl-Z is ignored and Ctrl-\ lets a job
  finish, because a frozen or killed registrar would leave the switch on too.
- **Cost**: without a network, the window stays busy until the end time or Ctrl-C.
- **Enforced at**: `tasks/mac_vm/serving.py` — `def _clear_for_sure(self) -> None:`
- **Pinned by**:
  - `tests/unit/tasks/mac_vm/test_serving.py::TestTheSwitch::test_one_that_cannot_be_cleared_is_told_and_tried_again`
  - `tests/unit/tasks/mac_vm/test_serving.py::TestTheSwitch::test_a_sleep_is_no_silence_of_github`

### D74: Ask what is left before saying that nothing is

- **Decided in**: the fixes after the review of phase D
- **Status**: active
- **Alternatives**: take the end of the registrar for the end of its VM and its runner
- **Why**: a VM that still starts stays for some minutes, and GitHub keeps a runner that
  has a job. The stop asks the keeper and GitHub, and ends with an error when
  something is left or one of them does not answer.
  The keeper reads the whole image before it makes a VM, and its report names that
  VM already. When the registrar has left by then, the keeper makes none. A
  registration whose answer was lost counts as left for five minutes.
- **Cost**: after `-- --now` during a job, the stop says that a runner is still
  registered until GitHub has ended that job.
- **Enforced at**: `tasks/mac_vm/serving.py` — `def _nothing_is_left(post: Post) -> bool:`
- **Pinned by**: `tests/unit/tasks/mac_vm/test_serving.py::TestTheStop::test_the_command_does_not_call_a_machine_deleted_that_may_stay`
