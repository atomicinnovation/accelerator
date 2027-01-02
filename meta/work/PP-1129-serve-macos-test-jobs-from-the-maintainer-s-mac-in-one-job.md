---
type: "work-item"
id: "PP-1129"
external_id: "PP-1129"
aliases: ["draft-ywx0aa"]
title: "Serve macOS test jobs from the maintainer's Mac in one-job virtual machines"
date: "2026-12-30T15:13:20+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "story"
priority: "high"
relates_to: ["work-item:PP-1014", "work-item:PP-1015", "work-item:PP-1020", "work-item:PP-1034", "work-item:PP-1116", "work-item:PP-1119"]
tags: ["ci", "security", "github-actions", "macos", "runners"]
last_updated: "2027-01-02T13:21:43+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1129: Serve macOS test jobs from the maintainer's Mac in one-job virtual machines

**Kind**: Story
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

As the maintainer, I want my own Mac to run some of this repository's macOS
test jobs, so that a pull request does not wait hours for a GitHub-hosted Mac.

Each job gets a new macOS virtual machine (VM), which is deleted after that one
job. Only pull requests from this repository's own branches use it, and at first
only the maintainer's own. Release jobs never do. When the Mac is away, every
job runs on GitHub's machines, as it does today, and no merge waits for the Mac
for ever.

## Context

**Why.** On 30 December 2026, in about four hours, 34 of 62 macOS jobs got no
machine. At most three ran at once, although GitHub documents a limit of five
for the Free, Pro and Team plans [1]. Merges waited for hours. In 60
pull-request runs that ended that day, the macOS jobs that did get a machine
and passed had waited a median of 5 minutes and at most 43.

**The decision (30 December 2026, number D47 in the CI work's run).** The
maintainer chose option A, the one described here. Two options were rejected:

- a runner directly on macOS, because a harmful job would then have the
  maintainer's own access
- a request to GitHub Support for a higher limit

**Limits the maintainer set.** This item may not change them:

1. Never `prerelease`, `release`, `approve-release`, or any job that holds a
   signing key or a release secret.
2. Never a pull request from a fork.
3. One switch sends every job back to GitHub-hosted machines.
4. The CI timing tools leave these jobs out of their samples.
5. Nothing is installed on the Mac before the maintainer has seen and approved
   the plan.

**What GitHub says.** Its advice is against this: "self-hosted runners should
almost never be used for public repositories" [2]. It says that destroying the
runner after each job "might not be as effective as intended" [2]. So this item
treats every job as hostile, and the wall around the VM as the real defence.

**Where things stand** (read on 30 December 2026):

| Fact | Value |
| --- | --- |
| Repository | Public, 3 forks, Free plan |
| People with write access or more | 17: 10 admin, 5 maintain, 2 write |
| Fork pull requests | Every run by an external contributor needs approval. The setting is already `all_external_contributors` (read again at 15:20 UTC) |
| Self-hosted runners | None |
| Secrets | None at repository or organisation level. The release secrets are in environments that only `main` can use |
| Required check to merge | `CI passed`, which waits for the test jobs |
| The Mac | A laptop with 16 cores and 128 GB of memory. It sleeps, moves, and runs heavy local tests |

### Terms

- **The Mac**: the maintainer's Mac. **The host**: macOS on it, outside any VM.
- **Mac VM job**: a CI job that runs in a VM on the Mac.
- **The label**: the name in `runs-on` that asks for the Mac. It has one fixed
  beginning, and ends with the run's number and the job. So each job has a label
  of its own, and a runner can take only the job it was made for.
- **The host program**: our program on the Mac. It has two parts. The
  **registrar** runs in the maintainer's account. It checks jobs and registers
  runners. The **VM keeper** runs in a separate account. It starts and deletes
  VMs.
- **Tart and Softnet**: the VM tool recommended in open question 4, and its
  network filter.
- **The choosing job**: a small job on a GitHub-hosted Linux machine that picks
  the machine for each macOS test job. **The watcher** moves a job that the Mac
  does not finish. See section 4.
- **The start check**: a script in the VM image that can refuse a job. See
  section 1.
- **The rehearsal pull request**: a pull request of the maintainer's that is
  never merged. Its workflow is wired as in stage 4, so `CI passed` depends on
  its Mac VM jobs.

## Requirements

### 1. Who can get a job onto the Mac

A pull request runs the workflow file from its own branch. So no condition in
our workflow stops a changed workflow from asking for the label. This is what
each defence stops:

| Defence | Stops | Does not stop |
| --- | --- | --- |
| Approval setting "all external contributors" [3] | A stranger's fork run starting by itself | A run that one of the 17 approves by mistake |
| Runner registered only while an allowed job waits | Most other jobs: no runner exists to take them | A job that asks for the same label at that moment. The run's number in the label is public |
| **Start check, stored in the VM image** | Any job of a person who is not allowed, before its first step. It ends the runner itself (see 3 below) | A job of an allowed person that is itself harmful |
| Runner group limited to named workflows | It would stop changed workflow files | **Not available**: GitHub documents it for Enterprise Cloud only [4]. The Free plan has one default group [5] |
| The VM's walls (section 2) | A harmful job reaching the host or the home network | A flaw in Apple's virtualisation |

Required:

1. Before the first runner is registered, the approval setting is "Require
   approval for all external contributors". It is so today. The registrar reads
   it at each start and stops if it is weaker. GitHub warns that this setting
   alone is not enough [3].
2. Every runner is a just-in-time runner: GitHub gives it at most one job and
   then removes it [2]. It is registered at the repository, not at the
   organisation. No runner stays registered while no allowed job waits.
3. A start check runs before the job's first step. It uses GitHub's pre-job
   script, which is set on the runner and not in the workflow [6]. GitHub says
   that a failed script stops the job. The runner's source shows that steps with
   `if: always()` would still run, and our jobs have such steps. So a refusal,
   or any error in the check, also ends the runner's worker program before the
   script returns. It lets a job run only when all of these hold, read from the
   event that GitHub sent:
   - the event is `pull_request`
   - the branch is in this repository, not in a fork
   - the pull request goes into `main` of this repository. A stacked pull request
     uses GitHub's machines
   - the workflow file is `main.yml`, and the job is the Mac VM version of one
     of the three jobs in section 3. The plan fixes their ids. If they come
     from a shared workflow, `main.yml` is the file that calls it
   - the pull request's author, and whoever caused this run, are both on the
     list of allowed people. By default that is the maintainer only. Bots such
     as Dependabot and Copilot are never on it. The list holds GitHub's account
     numbers, because an account name can change hands
   - the event's action is `opened` or `synchronize`, and it is the run's first
     attempt
   - it is the very job that the registrar chose: the same run, job and commit

   Only the check of the people stops an attacker. A changed branch can give any
   steps the right job name and workflow path, so those two only stop mistakes.
   A script that cannot start is a refusal too. Before a runner is registered,
   the host program tries the check in the VM with a false event.
4. The registrar makes the same checks through GitHub's API before it registers
   a runner. It also asks GitHub who pushed to the head branch. If anyone who is
   not on the list did, or if the answer is not complete, it refuses.
   After three refusals in one hour, by either check, the host program finishes
   its current jobs, clears the switch, says why and stops. Each job counts once.
   A refusal because of who pushed does not count. Only the
   maintainer's start command starts it again.
5. The label's beginning is a new name. It is never one of GitHub's own names,
   and it does not start with `macos-` or `ubuntu-`.

**If an account is taken over.** With the default list, a collaborator's
account cannot get a job of its own past the start check, even with a changed
workflow. There is a shorter way in, and the registrar closes it: such an account
pushes to the maintainer's branch and waits until the maintainer edits or reopens
the pull request. The event then names only the maintainer, so the registrar asks
who pushed. There is also a longer way, which stays open: code that such an
account merges into `main` is part of the maintainer's next pull request, and
`main` needs no review today. The maintainer's own account can get past the
check directly, and so can a harmful package in the maintainer's pull request.
In each case the code reaches the VM, not the host. When the maintainer tests
the same branch locally, it already runs on the host with no wall at all.

### 2. What a job can reach from inside a VM

| It could reach | How it is closed |
| --- | --- |
| The host: its services, files and screen | Network filter that blocks every address of the host. No shared folders, clipboard, sound, USB or screen sharing |
| The home network, and any VPN the Mac is on | The filter blocks private, shared and link-local ranges, IPv4 and IPv6, and local name lookups. The host program does not start a VM while a VPN is connected, unless the walls were proved with that VPN |
| Another VM | No traffic between VMs |
| An earlier or later job | A new copy of the image for each job, deleted afterwards |
| Caches on the host | None are shared with a VM |
| GitHub, with the job's token | The token has `contents: read` and nothing else |
| GitHub, with the runner's own registration | It is for one job, and GitHub removes it after that job |
| The internet, from the home connection | **Open** by default. See open question 6 |

Required:

1. All of the table. The filter is set out rule by rule and does not depend on
   a tool's defaults. By default Tart's filter, Softnet, lets a VM reach the
   host's side of the VM network, on every port [7]. Tart's own FAQ says the
   opposite [8]. The host is also the VM's name server by default, so closing it
   means that the image uses public name servers.
2. The test jobs hold `actions: write` today. A Mac VM job must not, because
   that right can delete caches and start or cancel runs. A job's rights cannot
   depend on which machine it gets, so the Mac VM jobs need their own job
   definition or a shared workflow that is called with fewer rights.
3. The VM is deleted after success, failure, cancellation and time-out. When
   the host program starts, it first deletes any VM and any registration left
   by a crash or a restart. A job may run for 60 minutes at most. The longest
   macOS test job that passed in the 60 runs above took 32.
4. The host program keeps a short log: the job, its times, its result and any
   refusal. The log holds no secret. All text from a VM is treated as untrusted.
5. The VM keeper and the VMs run under a separate macOS account that is not an
   administrator and holds no personal files and no GitHub sign-in. This is a
   second wall. See open question 5. The account is not in the group `staff`,
   because macOS lets that group look into other people's home folders. The host
   program, the VM tool and its filter are in a folder that only an
   administrator can change.

**The right to register a runner.** Registering needs admin rights on the
repository [9]. A registration token lasts one hour [9]. The registrar uses a
just-in-time configuration instead, which is good for one runner.

- The maintainer holds the right. The registrar uses the GitHub sign-in that is
  already on the Mac, in the maintainer's own account. No new long-lived secret
  is made. See open question 7.
- The registrar passes the configuration to the VM keeper, and the keeper to
  the VM, through a private channel on the Mac. It is never in a
  command's arguments, in a file on the host, in a log, in a chat, in the image
  or in this repository. The sign-in itself never enters a VM.
- Any of the 10 admins can also register or remove a runner, as they can today.
  An admin could add a machine of their own with our label and take our jobs.
  The 7 others cannot. Each time the registrar starts, it lists the
  repository's runners and stops if it finds one it does not know.

### 3. Which jobs

| Job | On the Mac? | Why |
| --- | --- | --- |
| `test-unit`, `test-integration`, `test-e2e` on macOS | **Yes**, for pull requests | These are the jobs that wait. Median times are 25, 10 and 6 minutes |
| `smoke-runtime` on `darwin-arm64` | No | It runs only on `main`, takes about 1.5 minutes, and `prerelease` depends on it |
| `smoke-runtime` on `darwin-x64` | No | It needs an Intel Mac. The VM is ARM |
| `check-measure-harness` | No | It runs only on `main` |
| `prerelease`, `release`, `approve-release`, and any job with a secret or an environment | **Never** | The maintainer's limit |
| Every job of a push, a schedule or a manual start | No | See below |

**Pull requests only.** This is the safest first step:

- A pull request's cache is kept apart from `main`. GitHub says it "cannot be
  restored by the base branch" [10]. So a Mac VM job cannot feed a release job.
- Each merge is tested again on GitHub's machines before a prerelease. A wrong
  "pass" from the Mac is caught there.

What it gives up: jobs on `main` stay on GitHub's machines. In the week to
30 December that was 49 of 323 runs. Those jobs still gain, because pull
requests take fewer of the shared machines.

Required:

1. A unit test reads the workflow files. It fails and names the job when the
   label can reach a job that is not in the first row, or an event other than
   `pull_request`, or a job with an environment, a secret other than the job
   token, or a right other than `contents: read`.
2. A Mac VM job uses no cache at all: it saves none and restores none. The job
   sets `cache-mode: none`, which GitHub enforces in the job's cache token [10]. This
   is required. Our workflow linter does not know the key yet, so the linter
   ignores that one message for these jobs, and the workflow test checks the
   value.
3. A Mac VM job uploads no artifact that another job uses.
4. The VM has the same user name and folder layout as GitHub's image, so that
   the tests find what they expect.

### 4. The switch, and a Mac that goes away

GitHub fixes a job's machine when the job is queued. A job for a machine that
is not there waits up to 24 hours and then fails [11]. So the workflow must
choose well, and something must notice when the choice was wrong.

1. **The switch** is one repository variable that holds an end time. A start
   command on the Mac sets it, for 12 hours at most, and a stop command clears
   it. When it is missing, unreadable, in the past, or more than 12 hours ahead,
   every job runs on GitHub's machines. **That is the default.** Anyone with
   write access can clear it from the GitHub website, without the Mac. They can
   also set it. That costs at most a wait until the watcher acts, because the
   registrar works only after the maintainer's own start command, and stops at
   the end time that this command gave.
2. **The choosing job** reads the switch and chooses for each of the three
   macOS jobs on its own. It sends a job to the Mac only when the switch is on,
   the pull request passes the rules in section 1, and a VM is free for that
   job, by GitHub's own list of jobs. The longest job is placed first. So with
   one free VM, `test-unit` goes to the Mac and the other two to GitHub. If the
   choosing job fails, all jobs go to GitHub, and `CI passed` can still pass.
3. **Any second attempt runs on GitHub's machines.** So "re-run failed jobs"
   always gets a pull request off the Mac.
4. **A watcher** that does not run on the Mac moves a job to GitHub's machines
   without anyone's help. It never runs a pull request's code. These are the
   limits:

   | What happened | The job is queued on GitHub's machines within |
   | --- | --- |
   | It waits for the Mac and has not started, for any reason | 15 minutes of being queued |
   | It started, and the Mac then slept, lost its network, restarted or crashed | 30 minutes of the loss |
   | It hangs in the VM | 75 minutes of its start |

   After that it waits for a GitHub-hosted Mac as it would today. The host
   program enforces the 60 minutes of section 2, and such a job counts as a
   hang. A job that ends by itself with a failed test is a real failure and is
   not moved.
5. The host program starts no VM on battery power, with less than 50 GB of free
   disk, or after the switch's end time. It keeps the Mac awake while a job
   runs. It cannot stop sleep when the lid is closed, and the watcher covers
   that.
6. The registrar reads the switch before each registration. When the switch is
   off by the rules in 1, it registers nothing. Running jobs
   finish, and the watcher moves waiting ones. So clearing the switch on the
   website is enough to stop.
7. In the trial, an ordinary pull request has its normal jobs as well. A Mac VM
   job that is not placed, or is late, is then dropped and not moved. The rules
   above apply in full to the rehearsal pull request.
8. The stop command has two forms: finish the current jobs, or stop now and
   delete the VMs.

### 5. The virtual machines

1. **Tool.** Recommended: Tart, with its network filter Softnet. See open
   question 4.
2. **Size.** 3 CPUs, 7 GB of memory and at least 14 GB of free disk for the
   job, as GitHub's `macos-latest` has [12]. An equal CPU count makes the tests
   run with the same parallelism. The Mac's cores are faster, so times still
   cannot be compared.
3. **How many.** Two VMs at most, and one in the trial. Apple's licence allows
   "up to two (2) additional copies" in VMs on each Mac, for uses that include
   "testing during software development", and forbids service-bureau and
   time-sharing use [13]. A macOS VM that the maintainer runs for other work
   counts too.
4. **Image.** A script in this repository builds it, starting from Apple's own
   macOS image. It pins the version and checksum of everything it adds. It has
   the same major macOS version as `macos-latest`. It has no known password,
   remote login is off, and it holds no secret. The host program records its
   checksum and refuses a changed image.
5. **Updates.** The image is rebuilt at least every month. GitHub stops giving
   jobs to a runner program that is 63 days behind [11]. A VM never updates
   itself. An image older than 45 days gives a warning, and one older than 60
   days is refused.
6. **Effect on the maintainer's work.** Two VMs use at most 6 of 16 cores and
   14 of 128 GB. The plan states the disk space that the image and copies need.

What to expect: a pull-request run has about 41 minutes of macOS jobs. By
arithmetic, one VM can take about 17 of these jobs in four hours, and two about
35, before the time to start a VM. This is an estimate, not a target.

### 6. The CI timing tools

These tools compare how long CI jobs take. They sort jobs by system, CPU count
and measured speed. `tasks/shared/ci_timing` tells systems apart by the label's
first letters. With a new label, a Mac VM job would have no system. It would
drop out of some samples by accident, but its run would still count as a good
sample. With a `macos-` label and 3 CPUs it would pass as a GitHub-hosted Mac.

1. A Mac VM job is recognised by the label's fixed beginning alone, held in one
   place in the code.
   Its job name, CPU count and speed are not used.
2. It is left out, with a reason of its own that the reports show and count,
   from job times, queue times, speed classes and their calibration, and the
   run's critical path and total time. No speed class is made for it.
3. A run with a Mac VM job does not qualify as a sample, and the reason names
   the job.
4. The experiment tools in `tasks/ci_experiment` never send a job to the Mac,
   and do not count a Mac VM job as a GitHub-hosted macOS job.
5. The baseline and coverage tools can still read the changed workflow.
6. For runs without a Mac VM job, every figure stays as it is now.

### 7. Stages

Each stage starts only when its conditions hold.

| Stage | What happens | It starts when | It ends with |
| --- | --- | --- | --- |
| 1. Plan | The plan is written. Nothing is installed and no setting is changed | Now | The maintainer's approval and answers |
| 2. Walls | The image and the VM keeper are built, and the VM is attacked by our own test, with no connection to GitHub's job system | The plan is approved | **A yes or no.** If the walls do not hold, the work stops here and the maintainer decides again |
| 3. Trial | Mac VM jobs run beside the normal ones. `CI passed` does not wait for them. The rehearsal pull request tries the final wiring | The walls hold, the host program's own limits are proved, and these are on `main`: the registrar, the start check, the timing and experiment tools' changes, the workflow test, the choosing job and the watcher. No open child of PP-1014 collects samples from pull requests | The results, shown to the maintainer |
| 4. Use | Mac VM jobs replace the GitHub-hosted ones for allowed pull requests | The trial's criteria are met, removal has been rehearsed, and the maintainer agrees | The figures of the first 20 runs |

The timing tools' changes need no VM. They come first, can merge alone, and stay
even if the walls do not hold.

### 8. What only the maintainer can do

| Step | Needed before |
| --- | --- |
| Answer the open questions and approve the plan | Stage 2 |
| Accept the software licences, and judge that Apple's licence fits this use | Stage 2 |
| Create the separate macOS account | Stage 2 |
| Install the VM tool, and give its network filter the administrator right it needs. This asks for a password | Stage 2 |
| Update macOS on the Mac, if the plan finds that the image needs it | Stage 2 |
| Keep the fork approval setting on GitHub as it is. It is already the strict one | Stage 3 |
| Agree to the trial, and later to the use | Stages 3 and 4 |
| Start and stop serving. Keep the Mac on power, awake and off VPNs | Each time |
| Decide whether 10 admins are still needed. This is advice, not a condition | Any time |

### 9. Complete removal

`tasks/README.md` lists every step that undoes this: the workflow back to
GitHub's labels only, the variable deleted, no runner registered, the VMs, the
image, the tool, its administrator right, the host program and the separate
account gone from the Mac, and changed system settings put back. The stricter
fork approval stays, because it is better in any case. The rule in the timing
tools stays, because old runs still need it.

### Out of scope

- **Later, if at all:** jobs of a push to `main`, `smoke-runtime`, and other
  people's pull requests.
- Intel jobs and Linux jobs.
- Other people's machines, and other repositories.
- The cache rights of other jobs (PP-1127) and the release jobs' tools
  (PP-1126).
- More GitHub-hosted machines, or a paid plan.

## Acceptance Criteria

Approvals, run ids and results are recorded under "Approvals and results" in
the Technical Notes.

**Before anything is installed**

- [ ] Given the plan, when the first install or setting change is made, then
      the maintainer's approval, its date and an answer to each open question
      are already recorded. The fork approval setting is the one exception.

**Walls** (stage 2)

- [ ] Given a VM that is set up as for a job, when a test in it tries each of
      these, then each try fails: the host at every address it has, the router,
      another device on the home network, a second VM, one address in each
      blocked range that the plan lists, a VPN address if VPN use is allowed,
      and a local name. For each network target a try is TCP and UDP to a known
      listener, and ICMP, over IPv4, and over IPv6 where the target has it. The
      same try from a place where it is allowed succeeds, so a failure proves
      the wall and not a dead target.
- [ ] Given the same VM, when its devices are listed from the host and from
      inside, then it has no shared folder, clipboard, sound, USB or screen
      sharing, and it is owned by the separate account, which is not an
      administrator.
- [ ] Given the separate account, when it tries to read a test file in the
      maintainer's home folder that the group `staff` may read, or to change the
      host program, the VM tool or its filter, then each try fails. The
      maintainer's account can read the same file.
- [ ] Given a new image, when it is inspected, then it has the size, layout and
      macOS version of section 5, remote login is off, common default passwords
      are refused, and each added tool has a pinned version and checksum. For
      Apple's own command line tools, the recorded version and Apple's valid
      signature take the checksum's place.
- [ ] Given a first VM in which a test left a file, a running process, a login
      item and a keychain entry, when the next VM starts, then it has none of
      them, and the image's checksum has not changed.
- [ ] Given a job that passes, one that fails, one that is cancelled and one
      that passes its time limit, when each ends, then its VM is gone from the
      disk within 5 minutes. Given a VM that is running, when the host program
      is killed or the Mac is restarted, then after the next start no old VM and
      no old registration is left. In stage 2 the jobs are stand-ins.

**The host program's own limits** (before stage 3)

- [ ] Given each of these, when an allowed job waits, then no VM starts and the
      log gives the reason: a changed image, an image older than 60 days, a
      runner that it does not know, battery power, less than 50 GB of free disk,
      a connected VPN that is not proved, an end time in the past, and three
      refusals in an hour. An image of 46 days gives a warning and works.
- [ ] Given a running job, when the "finish" stop is used, then the job ends
      normally and no new one starts. When the "now" stop is used, then the VM
      is gone within 1 minute. Both clear the switch. A start command that asks
      for more than 12 hours is refused.

**Who gets in** (stage 3)

- [ ] Given a recorded event for the start check, and the recorded API answers
      for the registrar, when each reads these cases, then both refuse them and
      name the reason: a fork, a pull request that does not go into `main` of this
      repository, an author not on the list, a run caused by
      someone not on the list, Dependabot, a push, a
      reopened or edited pull request, a head commit pushed by someone not on the
      list (registrar only), another workflow file, a
      second attempt, and a job not on the list. An allowed case passes both.
- [ ] Given a runner that waits for an allowed job, when a job that is not on
      the list takes it, then the job fails and none of its steps runs, a step
      with `if: always()` included. The job's log or the host program's log gives
      the reason. The job comes from a branch of this repository whose workflow
      asks for the label and also tries to switch the check off. A separate command registers this one runner; the
      normal start command cannot switch a check off. An allowed job with the same
      `if: always()` step runs first, and its step is seen.
- [ ] Given the fork approval setting, when it is read through GitHub's API
      before the first registration, then it is `all_external_contributors`.
- [ ] Given a day of the trial with at least 5 finished Mac VM jobs, when the
      host's files and logs, the jobs' logs, the image and this repository are
      searched, then no registration token, just-in-time configuration or GitHub
      sign-in is found outside the place where the sign-in was already kept. The
      same search first finds a planted, false sample of each. While a runner
      starts, the list of processes on the host shows none of them either.
- [ ] Given a Mac VM job, when its log is read, then its token has `contents:
      read` and at most GitHub's own `metadata: read`. When the job tries to
      save a cache on purpose, then no entry with that name appears. When it
      tries to restore one, then it gets none.
- [ ] Given the workflow files, when the test in section 3 runs, then it
      passes. Given a copy with one of the breakages it names, then it fails and
      names the job.

**The switch** (stage 3, on the rehearsal pull request)

- [ ] Given the variable missing, unreadable, in the past or more than 12 hours
      ahead, or a choosing job that fails, when the pull request runs, then all its macOS jobs run on
      GitHub's machines and `CI passed` can still pass.
- [ ] Given the switch on and a VM free, when the choosing job reads a pull
      request from a fork, from a bot or from an author who is not on the list,
      then all its macOS jobs are queued on GitHub's machines from the start.
- [ ] Given each of these, when nobody helps, then the job is queued on GitHub's
      machines within the limits in section 4, and `CI passed` ends with that
      job's result: the Mac asleep before the job starts, asleep during it,
      without a network, restarted, and a job that hangs. Each is tried once.
      Its run id and times are recorded.
- [ ] Given a failed Mac VM job, when "re-run failed jobs" is used, then it runs
      on a GitHub-hosted machine.
- [ ] Given the switch on, when the last VM is in use, then the next job goes
      to a GitHub-hosted machine.
- [ ] Given two VMs, before the first use in stage 4, when two jobs overlap,
      then both finish, each VM is deleted on time, and a third job goes to
      GitHub.

**Same results** (stage 3)

- [ ] Given at least 10 commits, when each of the three jobs has run on both
      kinds of machine for each commit, then the list of tests and their
      outcomes, taken from the test tools' own reports, are the same. A
      different outcome is accepted as a flaky test only if the same test on the
      same commit also differs on GitHub's machines within 5 repeats. Every
      other difference counts as caused by the Mac, and is fixed before stage 4.

**Timing tools** (before stage 3)

- [ ] Given a stored run that is built by hand with a Mac VM job, and later a
      real one from the trial, when the timing, comparison, calibration and
      coverage tools read it, then the job is in no sample, the reports show it
      as left out with its own reason, and the run does not qualify.
- [ ] Given a set of at least 10 stored runs without one, named in the pull
      request, when the same tools read them before and after the change, then
      their reports are identical.
- [ ] Given a request for an experiment that would use the label, when the
      experiment tools read it, then they refuse it. A running Mac VM job does
      not count towards their limit on macOS jobs.

**Use and removal**

- [ ] Given the removal steps, when the VMs, the image, the variable and the
      runner registrations are removed once before stage 4, then a check of the
      Mac and of GitHub finds none of them, and the set-up steps bring them
      back. The other steps in section 9 are checked by reading.
- [ ] Given `tasks/README.md`, when a maintainer reads it, then it says how to
      start, stop, update, check and remove the Mac's part, and which risks
      remain.
- [ ] Given the change, when `mise run` runs locally, then it exits 0.
- [ ] Given the results above, when the first pull request merges on a Mac VM
      job's result, then the maintainer's agreement and its date are already
      recorded.
- [ ] Given the first 20 pull-request runs in stage 4 that used the Mac, when
      they are read, then the jobs first sent to the Mac started, on either kind
      of machine, after a median of at most 3 minutes from being queued. At most
      2 of the 20 runs had a job moved, and each move was within the limits in
      section 4. After a miss, the cause is fixed and the count starts again.
      The waiting times are recorded beside those of GitHub-hosted jobs of the
      same days, with the maintainer's decision to keep, change or remove the
      Mac.

## Open Questions

None stops the plan from being written. A different answer to question 2, or
option (b) in question 4, changes this item's size, and it is then revised
before stage 2. The maintainer answers them with the
plan's approval. Until then the plan uses the recommendation.

1. **Whose pull requests may use the Mac?** (a) Only the maintainer's; (b) a
   named list of people; (c) all 17. Recommendation: **a**. With it,
   another person's stolen account cannot reach a VM directly. The
   maintainer's pull requests include those that agents raise from the
   maintainer's account.
2. **Pull requests only, or `main` too?** Recommendation: **pull requests
   only**. Look at `main` again only after PP-1127's design is built.
3. **One VM or two?** Recommendation: **one in the trial, two from stage 4**.
   Two is what clears a queue like that of 30 December.
4. **Which VM tool?**
   - (a) Tart with Softnet. It uses Apple's framework, had a release this month,
     and is maintained by OpenAI since its makers joined in 2026. Its licence,
     FSL-1.1, allows internal use and becomes Apache 2.0 after two years [14].
     Softnet needs administrator rights to start.
   - (b) A small program of our own on Apple's Virtualization framework. It
     depends on nobody else, but we would write and maintain the network filter
     too, which is the most sensitive part.

   Recommendation: **a**, at a pinned version. Its roadmap under the new owner
   is not known, so the host program keeps all use of it in one place.
5. **A separate macOS account for the VMs?** Recommendation: **yes**. If a flaw
   lets a job out of the VM, it then lands in an account with nothing in it. It
   costs one more sign-in after each restart. The plan checks that the tool
   works this way. If it does not, the maintainer decides again before stage 2.
6. **May a VM use the whole internet?** (a) Yes, except the closed ranges; (b)
   only a list of named services. With (a), a harmful job could send traffic to
   others from the home connection. With (b), the list must cover GitHub's
   changing storage addresses and all package servers, and tests fail when it
   is wrong. Recommendation: **a** while only the maintainer's pull requests are
   allowed, and **b** before any other person's are.
7. **How does the host program get the right to register?**
   - (a) The maintainer's existing GitHub sign-in on the Mac: no new secret.
   - (b) A GitHub App for this repository. It needs the `administration` right,
     which can also change the repository's rules, so its key would be a new and
     powerful secret.
   - (c) A GitHub App for the organisation that may only manage runners. That is
     the narrowest right, but its runners go into the organisation's default
     group, which would have to be opened to a public repository.

   Recommendation: **a**.
8. **PP-1014's text says "No paid or self-hosted runners".** D47 goes against
   that line. Recommendation: the maintainer agrees to a short note in PP-1014
   that points here. Nothing else in the epic changes.

## Dependencies

- Blocked by: no work item. Each stage waits for the maintainer's steps in
  section 8.
- Blocks: none.
- PP-1014, the CI epic, says "No paid or self-hosted runners". The decision goes
  against that line. A note in the epic is due with the plan's approval. See
  open question 8.
- PP-1020 and PP-1015 built the timing and experiment tools that section 6
  changes. A pull request that uses the Mac gives no sample. The start command
  says so, and the maintainer does not start it while an open child of PP-1014
  collects samples from pull requests.
- PP-1119 (merged as pull request #390) added a test that every job which
  installs packages declares its rights. It applies to the Mac VM jobs. The
  choosing job and the watcher declare theirs too.
- PP-1126 changes the install steps of `main.yml` and its tests. The Mac VM
  jobs must keep its checksum for mise. Whichever merges second adapts.
- PP-1127 decides how other jobs lose the right to save caches. This item needs
  only `cache-mode: none` on its own jobs. If PP-1127 first solves the linter
  problem with that key, this item uses the solution.
- PP-1034 was to study which GitHub label gives which Mac. The user closed it
  on 2 January 2027 without the probe, so this item does not wait for it.
- PP-1116 may let Dependabot merge by itself. Its pull requests bring in new
  packages, so they never run on the Mac.
- Later changes to `test-unit`, `test-integration` or `test-e2e` must reach
  their Mac VM versions too. A shared workflow does this by itself. If the plan
  copies the jobs instead, a test compares the copies.
- Outside systems:

  | System | If it fails or changes |
  | --- | --- |
  | GitHub's `macos-latest`, when it moves to a new macOS | The switch stays off until the image matches |
  | GitHub's API and runner service | No runner is registered, and the watcher moves the jobs |
  | GitHub's rule on old runner programs | The image is rebuilt every month |
  | Package servers and GitHub's storage | A job fails, as on GitHub's machines |
  | Tart and Softnet | The pinned version goes on working. Open question 4 names the other choice |
  | Apple's macOS images and licence | The image cannot be rebuilt, or the use must end |

## Assumptions

- The start check cannot be switched off from a workflow. GitHub documents that
  the setting is on the runner. The live test in stage 3 proves it here.
- Apple's licence covers this use: the repository's own software, tested during
  its development, on a Mac that the maintainer owns or controls. This is a
  reading, not legal advice. The maintainer confirms it.
- The macOS version of GitHub's image can run on the Mac. A VM newer than the
  host may need an update of the host first.
- A second attempt reads the attempt number again when it chooses its machine.
  The re-run test in stage 3 proves it.

## Technical Notes

**Size**: L — a host program with tests, an image script, the choosing job, the
watcher, a second definition of three jobs, workflow tests, the timing tools,
the documentation, and a trial. It needs several pull requests.

**Why one item.** The maintainer asked for one item. Its parts share one set of
risks and one approval, and none but the timing tools' change is useful alone.
If the maintainer wants to see progress by part, `/refine-work-item` can split
it along the stages after the plan's approval.

**The host program.** Its source and tests are in this repository, without any
detail of the Mac. The plan chooses the folder and the language. The maintainer
starts it by hand. After a restart nothing serves until the maintainer starts it
again.

**Approvals and results**

| What | Date and record |
| --- | --- |
| Plan approved, with the answers to the open questions | |
| Walls hold: yes or no | |
| Licences accepted | |
| Fork approval setting read | |
| Host program's limits, and the live start check: run ids | |
| Trial agreed | |
| Search for tokens and sign-ins | |
| Switch and watcher tests: run ids and times | |
| Same results: commits, run ids and differences | |
| Removal rehearsed | |
| Use agreed | |
| First 20 runs: waiting times, and keep, change or remove | |

**The risk that remains**, for the maintainer to accept with the plan:

- A flaw in Apple's virtualisation, or in the network filter, could let a
  harmful job out. The separate account limits what it then finds on the Mac. It
  does not keep that job from the home network.
- A harmful package in one of the maintainer's own pull requests can use the
  Mac's power and internet connection for up to 60 minutes.
- A stolen account of the maintainer, or of one of the 10 admins, can do more
  harm through GitHub itself than through this Mac.
- A harmful job could report a false "pass", as it can on GitHub's machines.
  The run on `main` tests the merge again before a prerelease.

**The watcher.** GitHub cannot move one queued job, so the plan picks one of
these and proves it:

- A workflow on `main` that cancels the run and starts its failed jobs again.
  The second attempt then goes to GitHub's machines. It needs `actions: write`,
  and it must run no code from the pull request.
- A job in the same run that watches the Mac VM jobs, starts GitHub-hosted
  copies when they are late, and gives `CI passed` the final result. It needs no
  write right, but the late job stays queued in the run for up to 24 hours.

**What the research found** (30 December 2026, see the References)

- The release jobs need the test jobs. GitHub skips a job when any job above it
  was skipped, so the final wiring leaves no skipped job above `prerelease`.
- GitHub does not say how soon it fails a job whose machine vanished. The trial
  measures it. If it is more than 30 minutes, the maintainer decides on the
  measured value before stage 4.
- GitHub's pages disagree on how old a runner program may be: 63 days or 30. The
  monthly image keeps to the shorter one.

**Existing code that this touches**

- `tests/unit/tasks/rust_cache_rules.py` requires `actions: write` in jobs that
  run the cargo cache guard, which finds and deletes stale build caches. The Mac
  VM jobs cannot have that right, so they do not run the guard, or the rule
  gains an exception.
- `ci_timing/runner_os.py` reads the label, and `ci_timing/qualification.py`
  judges the CPU count only for jobs whose system is known.
- `ci_experiment/actions_state.py` counts any label that is not Ubuntu as macOS.
- `baseline_inventory/workflow_jobs.py` refuses a `runs-on` expression that it
  does not know.
- `actionlint` accepts a label that ends with the run's number. It does not know
  `cache-mode`.
- The jobs' display names contain `(macos-latest)`. The timing tools find a job
  by its name, so the names need care.

**A measurement.** The waiting times above come from the 60 pull-request runs
that ended between 01:41 and 14:29 UTC on 30 December. In them, 56 macOS test
jobs passed. The unit, integration and E2E jobs passed 15, 20 and 21 times.
Newer pushes cancelled many of the others.

## Drafting Notes

- "Own branches" is read strictly: the branch is in this repository and its
  author is on the list. D47 says only the first part. The list is this draft's
  addition, as open question 1.
- The time limits in section 4, the 60 minutes for a job, the 12 hours for the
  switch, the 50 GB of free disk, the image ages, and the numbers in the
  acceptance criteria are this draft's choices.
- The switch has an end time, so that a forgotten switch turns itself off. The
  maintainer asked only for one switch.
- PP-1014 is not the parent. Its limits exclude self-hosted runners, and its
  targets leave out the time that a job waits for a machine.
- PP-1126 and PP-1127 are named in the text but not linked in the frontmatter,
  because their files are not on `main` yet.
- The item gives no name, address or serial number of the Mac, and it describes
  risks without attack steps, because this repository is public.

## References

- Related: PP-1014, PP-1015, PP-1020, PP-1034, PP-1116, PP-1119, PP-1126 and
  PP-1127
- Codebase research:
  `meta/research/codebase/2026-12-30-PP-1129-macos-jobs-in-one-job-virtual-machines.md`
- [1] GitHub, limits:
  <https://docs.github.com/en/actions/reference/limits>
- [2] GitHub, secure use, "Hardening for self-hosted runners":
  <https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners>
- [3] GitHub, changes from forks to workflows in public repositories:
  <https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository#controlling-changes-from-forks-to-workflows-in-public-repositories>
- [4] GitHub Enterprise Cloud, which workflows can use a runner group:
  <https://docs.github.com/en/enterprise-cloud@latest/actions/how-tos/manage-runners/self-hosted-runners/manage-access#changing-which-workflows-can-access-a-runner-group>
- [5] GitHub, runner groups:
  <https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/manage-access>
- [6] GitHub, scripts before or after a job:
  <https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/run-scripts>
- [7] Softnet, README: <https://github.com/openai/softnet>
- [8] Tart, frequently asked questions: <https://tart.run/faq/>
- [9] GitHub, API for self-hosted runners:
  <https://docs.github.com/en/rest/actions/self-hosted-runners>
- [10] GitHub, dependency caching:
  <https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching>
- [11] GitHub, self-hosted runners reference:
  <https://docs.github.com/en/actions/reference/runners/self-hosted-runners>
- [12] GitHub, GitHub-hosted runners:
  <https://docs.github.com/en/actions/reference/runners/github-hosted-runners>
- [13] Apple, macOS Tahoe licence, section 2B(iii):
  <https://www.apple.com/legal/sla/docs/macOSTahoe.pdf>
- [14] Tart, licence: <https://github.com/openai/tart/blob/main/LICENSE>
