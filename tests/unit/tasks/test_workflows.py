"""Regression guard for the release-pipeline concurrency topology.

Encodes the invariants from the approval-gate split
(meta/plans/2026-06-14-release-concurrency-approval-gate-split.md). The core,
name-agnostic property is: no approval-gated job may carry the
`accelerator-release` lock — a Waiting gated job holds its concurrency group
for the whole, unbounded approval wait, so gating a lock-holding job IS the
original blocking bug. Every environment is presumed approval-gated unless it
is one we know has no reviewers and no wait timer. The two lock members must
also stay symmetric (`queue: max` + `cancel-in-progress: false`), and the
approval gate must hold **no** concurrency group at all — any group on a
Waiting approval-gated job would hold it through the approval wait and block
every later push's gate from reaching its prompt (the original bug, recreated
in the approval lane), which would also prevent picking which pipeline to
release.

These are textual-structure assertions, not behaviour: they fail CI the moment
someone re-couples the gate and lock, drops `queue: max`, or puts a group back
on the gate, but they cannot prove the GHA runtime semantics — that is verified
observationally in CI (see the plan's Testing Strategy).
"""

import copy
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

import tasks
from tasks import measure
from tasks.ci_experiment.workflow import MISE_ACTION, Workflow
from tasks.shared.build_measurement.task_graph import TaskGraph
from tasks.shared.ci_timing.workflow import job_instances
from tests.unit.tasks.cpu_count_report_rules import SHELL_FORM
from tests.unit.tasks.minisign_lock_rules import minisign_lock_findings
from tests.unit.tasks.mise_checksum_rules import mise_checksum_findings
from tests.unit.tasks.mise_task_graph import (
    invoke_body,
    task_graph,
    tasks_named_by_step,
    tasks_reached_by,
    tasks_run_by,
)
from tests.unit.tasks.release_cache_rules import release_cache_findings
from tests.unit.tasks.tool_lock_rules import unchecked_tool_findings
from tests.unit.tasks.workflow_copies import repository_workflows
from tests.unit.tasks.workflow_model import (
    MISE_ACTION_USES_PREFIX,
    push_branches_of,
    steps_of,
    workflow_paths,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = REPO_ROOT / ".github/workflows/main.yml"

LOCK_GROUP = "accelerator-release"

PUBLISH_ENVIRONMENT = "publish"
UNGATED_ENVIRONMENTS = frozenset({PUBLISH_ENVIRONMENT})


def _needs(job):
    # `needs` may be a scalar string or a list.
    n = job.get("needs", [])
    return [n] if isinstance(n, str) else list(n)


def _conc(job):
    # `concurrency` may be a dict OR the string-shorthand `concurrency: group`.
    c = job.get("concurrency")
    if isinstance(c, str):
        return {"group": c}
    return c if isinstance(c, dict) else {}


def _environment_name(job):
    # `environment` may be a string OR a dict carrying `name`.
    environment = job.get("environment")
    if isinstance(environment, dict):
        return environment.get("name")
    return environment


def _is_approval_gated(job):
    name = _environment_name(job)
    return name is not None and name not in UNGATED_ENVIRONMENTS


def _invariants(wf):
    """Raise AssertionError if the workflow violates a topology invariant."""
    jobs = wf["jobs"]

    # Core invariant (name-agnostic): no approval-gated job may carry the
    # release lock. Forbids re-gating the release work job, yet permits a safe
    # defence-in-depth gate on any lock-free job — the only place one could go
    # without reintroducing the bug.
    for name, job in jobs.items():
        if _is_approval_gated(job):
            assert _conc(job).get("group") != LOCK_GROUP, (
                f"{name} gates AND holds the release lock — the original bug"
            )

    # The gate is present where we put it.
    assert jobs["approve-release"].get("environment") == "release"

    # Wiring (named — deliberate): release is gated via approve-release, which
    # sits behind prerelease. prerelease and release carry identical write
    # permissions, so a permissions-based selector would be ambiguous; renaming
    # these jobs is a reviewable act the name-agnostic core invariant backstops.
    assert "approve-release" in _needs(jobs["release"])
    assert "prerelease" in _needs(jobs["approve-release"])

    # The gate holds NO concurrency group. Any group on a Waiting approval-gated
    # job would hold it for the whole approval wait and block every later push's
    # gate from reaching its prompt (the original bug in the approval lane), and
    # would stop you picking which pipeline to release. Stricter than the core
    # invariant above (which only forbids the accelerator-release lock): this
    # forbids ANY group on the gate.
    assert "concurrency" not in jobs["approve-release"], (
        "approve-release must hold no concurrency group"
    )

    # Symmetry: exactly the two lock members exist (so dropping the lock from
    # one job fails here rather than passing on the survivor), each with
    # queue: max and cancel-in-progress: false.
    blocks = [
        _conc(j) for j in jobs.values() if _conc(j).get("group") == LOCK_GROUP
    ]
    assert len(blocks) == 2, f"expected 2 lock members, got {len(blocks)}"
    for c in blocks:
        assert c.get("queue") == "max", "lock block must declare queue: max"
        assert c.get("cancel-in-progress") is False, "must stay false"


SIGN_SECRET = "ACCELERATOR_RELEASE_SECRET_KEY"
RELEASER_SECRET = "ACCELERATOR_RELEASER_SECRET"
RELEASE_SECRETS = (SIGN_SECRET, RELEASER_SECRET)


def _all_steps(jobs):
    for job_name, job in jobs.items():
        for step in job.get("steps") or []:
            yield job_name, step


def _references_secret(step):
    env = step.get("env") or {}
    return any(SIGN_SECRET in str(value) for value in env.values())


@pytest.fixture
def wf():
    return yaml.safe_load(WORKFLOW.read_text())


# --- Release signing secret scope + attestation coverage ---------------


def test_signing_secret_only_in_sign_steps(wf):
    # The secret is scoped to the dedicated Sign* step so it is never in the
    # environment during the cargo-zigbuild compile (untrusted build scripts).
    for job_name, step in _all_steps(wf["jobs"]):
        if _references_secret(step):
            name = step.get("name", "")
            assert name.startswith("Sign"), (
                f"{name!r} in {job_name} carries the signing secret but is "
                "not a Sign step"
            )


def test_every_sign_step_carries_the_secret(wf):
    sign_steps = [
        step
        for _job, step in _all_steps(wf["jobs"])
        if step.get("name", "").startswith("Sign")
    ]
    assert sign_steps, "no Sign* steps found"
    for step in sign_steps:
        assert _references_secret(step), (
            f"{step.get('name')!r} is a Sign step but does not reference "
            "the signing secret"
        )


def _reads_a_release_secret(job):
    text = json.dumps(job)
    return any(f"secrets.{secret}" in text for secret in RELEASE_SECRETS)


def test_only_publish_environment_jobs_read_the_release_secrets(wf):
    # The secrets live only in the main-only `publish` environment, so a job
    # outside it reads an empty value.
    readers = {
        name: job
        for name, job in wf["jobs"].items()
        if _reads_a_release_secret(job)
    }
    assert readers, "no job reads the release secrets"
    for name, job in readers.items():
        assert _environment_name(job) == PUBLISH_ENVIRONMENT, (
            f"{name} reads a release secret outside the publish environment"
        )


def test_prepare_steps_never_carry_the_secret(wf):
    for _job, step in _all_steps(wf["jobs"]):
        if step.get("name", "").startswith("Prepare"):
            assert not _references_secret(step)


def _is_attest(step):
    return str(step.get("uses", "")).startswith(
        "actions/attest-build-provenance"
    )


def _subject_paths(step):
    subject = step.get("with", {}).get("subject-path", "")
    return frozenset(
        line.strip() for line in subject.splitlines() if line.strip()
    )


def _glob_matches(path: str, pattern: str) -> bool:
    # @actions/glob semantics, not fnmatch's: `*` does not cross `/`, so a
    # nested staging tree cannot be matched by a top-level glob.
    expression = "".join(
        "[^/]*" if part == "*" else re.escape(part)
        for part in re.split(r"(\*)", pattern)
    )
    return re.fullmatch(expression, path) is not None


def _indices(steps, predicate):
    return [i for i, step in enumerate(steps) if predicate(step)]


def _named(prefix):
    return lambda step: step.get("name", "").startswith(prefix)


def test_every_signing_step_is_attested_before_it_publishes(wf):
    # A count rather than `assert attest_steps`: one attestation per Sign* step
    # per job survives a fourth release lane, and fails if the stable track's
    # attest step is deleted.
    for job_name, job in wf["jobs"].items():
        steps = job.get("steps") or []
        signs = _indices(steps, _named("Sign"))
        attests = _indices(steps, _is_attest)
        finalises = _indices(steps, _named("Finalise"))
        assert len(attests) == len(signs), job_name
        assert len(finalises) == len(signs), job_name
        for sign, attest, finalise in zip(
            signs, attests, finalises, strict=True
        ):
            # Otherwise a reordering could publish before attesting, or publish
            # and then fail before attesting, leaving assets unattested.
            assert sign < attest < finalise, job_name


def test_every_attest_block_declares_the_same_subjects(wf):
    subjects = {
        _subject_paths(step)
        for _job, step in _all_steps(wf["jobs"])
        if _is_attest(step)
    }
    assert len(subjects) == 1, "the attest blocks have drifted apart"


def test_attest_globs_cover_every_published_asset(wf):
    from tasks.github import _release_uploads
    from tasks.shared.paths import TREE_ARTEFACTS

    # Include the tree artifacts and their sidecars, flat in dist/release/, so
    # the check proves the accelerator-* glob covers them rather than assuming
    # the flat naming does.
    published = [
        path.relative_to(REPO_ROOT).as_posix()
        for path in _release_uploads(tree_tokens=TREE_ARTEFACTS)
    ]
    assert any(".tar.gz" in path for path in published), (
        "tree archives absent from the publish set — the derivation broke"
    )
    for _job, step in _all_steps(wf["jobs"]):
        if not _is_attest(step):
            continue
        patterns = _subject_paths(step)
        for path in published:
            assert any(_glob_matches(path, p) for p in patterns), (
                f"{path} is published but matched by no subject-path glob"
            )


def test_the_attribution_artefact_is_published_and_attested(wf):
    # Presence in the published set; the per-path glob loop above then proves
    # the accelerator-* attest glob covers it, so a dropped append fails here
    # rather than shipping an unattested, unlisted notice.
    from tasks.github import _release_uploads
    from tasks.shared.paths import TREE_ARTEFACTS

    published = [
        path.name for path in _release_uploads(tree_tokens=TREE_ARTEFACTS)
    ]
    assert "accelerator-third-party-notices.txt" in published


def test_workflow_topology_invariants_hold(wf):
    _invariants(wf)


# --- Releaser app-token wiring -----------------------------------------
#
# The publishing jobs push commits + tags (release.py:_publish). A push made
# with the default GITHUB_TOKEN neither re-triggers Main CI nor satisfies
# branch protection, so each publishing job mints a GitHub App token via
# actions/create-github-app-token and checks the repo out WITH that token.
# Both jobs push, so both must be wired — the guard forbids the "only wired
# one job" asymmetry that shipped before this test existed.

APP_TOKEN_ACTION = "actions/create-github-app-token"
APP_TOKEN_OUTPUT = "steps.app-token.outputs.token"
# Jobs that call release.py:_publish (commit + tag + push) and therefore need
# an app-token-authenticated checkout.
PUBLISHING_JOBS = ("prerelease", "release")


def _step_action(step):
    return str(step.get("uses", "")).split("@", 1)[0]


def _app_token_step(job):
    for step in job.get("steps") or []:
        if _step_action(step) == APP_TOKEN_ACTION:
            return step
    return None


def _checkout_step(job):
    for step in job.get("steps") or []:
        if _step_action(step) == "actions/checkout":
            return step
    return None


@pytest.mark.parametrize("job_name", PUBLISHING_JOBS)
def test_publishing_job_mints_releaser_app_token(wf, job_name):
    job = wf["jobs"][job_name]
    step = _app_token_step(job)
    assert step is not None, (
        f"{job_name} pushes commits/tags but has no {APP_TOKEN_ACTION} step"
    )
    assert step.get("id") == "app-token", (
        f"{job_name}'s app-token step must have id: app-token so the "
        "checkout can consume its output"
    )
    with_ = step.get("with") or {}
    # Identify the app by client-id (the app-id input is deprecated upstream).
    assert "${{ vars.ACCELERATOR_RELEASER_CLIENT_ID }}" in str(
        with_.get("client-id", "")
    ), f"{job_name}'s app-token step must pass the releaser client-id"
    assert "${{ secrets.ACCELERATOR_RELEASER_SECRET }}" in str(
        with_.get("private-key", "")
    ), f"{job_name}'s app-token step must pass the releaser private-key secret"


@pytest.mark.parametrize("job_name", PUBLISHING_JOBS)
def test_publishing_job_checks_out_with_app_token(wf, job_name):
    job = wf["jobs"][job_name]
    checkout = _checkout_step(job)
    assert checkout is not None, f"{job_name} has no checkout step"
    token = str((checkout.get("with") or {}).get("token", ""))
    assert APP_TOKEN_OUTPUT in token, (
        f"{job_name} must check out with the releaser app token "
        f"({APP_TOKEN_OUTPUT}), not the default GITHUB_TOKEN"
    )


# --- Fresh app token at push time --------------------------------------
#
# The checkout token is minted at job start, but a GitHub App token expires
# after 60 minutes and the four-target cross-compile in *:prepare routinely
# outlives it — so by the time release.py:_publish runs `git push` the checkout
# credential is dead, and the push fell back to an interactive prompt the
# headless runner cannot answer ("could not read Username ... Device not
# configured"). Each finalise step must therefore be immediately preceded by a
# fresh create-github-app-token step whose output is handed to the push as
# RELEASER_TOKEN. The checkout must also NOT persist its soon-stale credential,
# whose host-matched extraheader would otherwise collide with the fresh token.

PUSH_TOKEN_ENV = "RELEASER_TOKEN"


@pytest.mark.parametrize("job_name", PUBLISHING_JOBS)
def test_publishing_checkout_does_not_persist_credentials(wf, job_name):
    checkout = _checkout_step(wf["jobs"][job_name])
    with_ = checkout.get("with") or {}
    assert with_.get("persist-credentials") is False, (
        f"{job_name} must set persist-credentials: false so the stale checkout "
        "extraheader cannot collide with the fresh push token"
    )


@pytest.mark.parametrize("job_name", PUBLISHING_JOBS)
def test_each_finalise_is_preceded_by_a_fresh_push_token(wf, job_name):
    steps = wf["jobs"][job_name].get("steps") or []
    finalises = _indices(steps, _named("Finalise"))
    assert finalises, f"{job_name} has no Finalise step"
    for index in finalises:
        minted = steps[index - 1]
        assert _step_action(minted) == APP_TOKEN_ACTION, (
            f"{job_name}'s finalise at step {index} must be immediately "
            "preceded by a fresh app-token step — the checkout token has "
            "expired by the time *:prepare finishes compiling"
        )
        token_id = minted.get("id")
        assert token_id and token_id != "app-token", (
            "the push-token refresh step needs its own id, distinct from the "
            "checkout's app-token step"
        )
        env = steps[index].get("env") or {}
        assert f"steps.{token_id}.outputs.token" in str(
            env.get(PUSH_TOKEN_ENV, "")
        ), (
            f"{job_name}'s finalise must hand the fresh token to the push as "
            f"{PUSH_TOKEN_ENV}"
        )


# --- Encoded negative tests: each mutation breaks exactly one invariant, so
#     the guard's own discriminating power is under test and cannot rot. ---


def _gate_on_lock_dict(jobs):
    # Re-gate the release work job (it already holds the lock as a dict).
    jobs["release"]["environment"] = "release"


def _gate_on_lock_string(jobs):
    # A gated job (approve-release) carrying the lock via string-shorthand —
    # the form a naive dict-only check would miss.
    jobs["approve-release"]["concurrency"] = LOCK_GROUP


def _lock_holder_in_unvetted_environment(jobs):
    # An environment not known to be ungated is presumed approval-gated.
    jobs["prerelease"]["environment"] = {"name": "staging"}


def _drop_queue_from_lock(jobs):
    jobs["release"]["concurrency"].pop("queue")


def _group_on_approval_gate(jobs):
    # Any group on the gate recreates the approval-lane blocking bug — even a
    # benign-looking dedicated approval group.
    jobs["approve-release"]["concurrency"] = {
        "group": "accelerator-release-approval",
        "cancel-in-progress": False,
    }


def _cancel_in_progress_true(jobs):
    jobs["release"]["concurrency"]["cancel-in-progress"] = True


def _missing_approval_edge(jobs):
    jobs["approve-release"]["needs"] = []


_BAD_MUTATIONS = [
    _gate_on_lock_dict,
    _gate_on_lock_string,
    _lock_holder_in_unvetted_environment,
    _drop_queue_from_lock,
    _group_on_approval_gate,
    _cancel_in_progress_true,
    _missing_approval_edge,
]


@pytest.mark.parametrize("mutate", _BAD_MUTATIONS)
def test_invariants_reject_known_bad_shapes(wf, mutate):
    bad = copy.deepcopy(wf)
    mutate(bad["jobs"])
    with pytest.raises(AssertionError):
        _invariants(bad)


# --- Nightly-lane isolation: the pinned nightly toolchain must stay confined
#     to a single job, so a nightly break gates the architecture check alone
#     and never a stable-lane check or the product build. Every build step that
#     reaches for it therefore belongs to that one job.

# A job consumes the nightly iff its steps run any of these (name-agnostic
# detection, so renaming the job cannot smuggle a second consumer past the
# guard). A new nightly-lane build step must add its task name here, or a later
# leak of it into a stable job goes undetected.
_NIGHTLY_MARKERS = (
    "deps:install:nightly",
    "pup:check",
    "deps:install:pup",
    "public-api:check",
    "deps:install:public-api",
    "+nightly",
)
_NIGHTLY_JOB = "check-architecture"
# The aggregators — the release pipeline and the CI gate — MAY wait on
# check-architecture (nothing should merge or ship with it red); everything
# else must not couple to it.
_AGGREGATOR_JOBS = {"prerelease", "approve-release", "release", "ci-passed"}


def _job_run_text(job):
    return "\n".join(step.get("run", "") for step in job.get("steps") or [])


def _nightly_consumers(jobs):
    return {
        name
        for name, job in jobs.items()
        if any(marker in _job_run_text(job) for marker in _NIGHTLY_MARKERS)
    }


def _isolation_invariants(wf):
    jobs = wf["jobs"]

    # Exactly one nightly consumer, and it is check-architecture.
    consumers = _nightly_consumers(jobs)
    assert consumers == {_NIGHTLY_JOB}, (
        f"nightly consumers must be exactly {{{_NIGHTLY_JOB}}}, got {consumers}"
    )

    # Confinement alone would also be satisfied by a job that runs none of the
    # nightly-lane steps at all.
    text = _job_run_text(jobs[_NIGHTLY_JOB])
    assert "pup:check" in text, "check-architecture must run pup:check"
    assert "test:integration:pup" in text, (
        "check-architecture must run the pup regression"
    )
    assert "public-api:check" in text, (
        "check-architecture must run public-api:check"
    )

    # No stable-lane / product job couples to the nightly lane via needs.
    for name, job in jobs.items():
        if name == _NIGHTLY_JOB or name in _AGGREGATOR_JOBS:
            continue
        assert _NIGHTLY_JOB not in _needs(job), (
            f"{name} needs {_NIGHTLY_JOB} — couples a stable job to the "
            f"nightly lane"
        )


def test_nightly_lane_isolation_holds(wf):
    _isolation_invariants(wf)


# --- Documentation-site publishing lane --------------------------------
#
# The docs lane lives in main.yml: check-docs runs the strict Starlight
# build on every PR and push and gates the prerelease; build-docs builds
# and uploads the Pages artifact unprivileged AFTER a stable release ships
# (needs: release, so an unapproved release skips the docs deploy);
# deploy-docs publishes it to GitHub Pages. The permission set must stay
# minimal, and the npm/Astro build must never run in the job holding the
# Pages/OIDC permissions.

DOCS_CHECK_JOB = "check-docs"
DOCS_BUILD_JOB = "build-docs"
DOCS_DEPLOY_JOB = "deploy-docs"


def _job_run_text_workflows(job):
    return "\n".join(step.get("run", "") for step in job.get("steps") or [])


def test_check_docs_runs_docs_check(wf):
    job = wf["jobs"][DOCS_CHECK_JOB]
    assert "mise run docs:check" in _job_run_text_workflows(job), (
        "check-docs must run the strict docs gate (mise run docs:check)"
    )


def test_check_docs_gates_the_prerelease(wf):
    assert DOCS_CHECK_JOB in _needs(wf["jobs"]["prerelease"]), (
        "prerelease must wait on check-docs so broken docs block a release"
    )


def test_deploy_docs_targets_github_pages_environment(wf):
    job = wf["jobs"][DOCS_DEPLOY_JOB]
    environment = job.get("environment")
    name = environment.get("name") if isinstance(environment, dict) else None
    assert name == "github-pages", (
        "deploy-docs must target the github-pages environment"
    )


def test_docs_deploy_chain_orders_release_build_deploy(wf):
    # Docs are rebuilt and published only when a stable release ships.
    build = wf["jobs"][DOCS_BUILD_JOB]
    deploy = wf["jobs"][DOCS_DEPLOY_JOB]
    assert "release" in _needs(build), "build-docs must wait on release"
    assert DOCS_BUILD_JOB in _needs(deploy), (
        "deploy-docs must wait on build-docs"
    )


def test_build_docs_runs_unprivileged(wf):
    job = wf["jobs"][DOCS_BUILD_JOB]
    assert job.get("permissions") == {"contents": "read"}, (
        "build-docs runs npm lifecycle scripts and must hold only "
        "contents: read"
    )
    assert "mise run docs:build" in _job_run_text_workflows(job), (
        "build-docs must run the docs build (mise run docs:build)"
    )


def test_deploy_docs_has_minimal_pages_permissions(wf):
    job = wf["jobs"][DOCS_DEPLOY_JOB]
    permissions = job.get("permissions") or {}
    assert permissions == {
        "pages": "write",
        "id-token": "write",
    }, "deploy-docs must hold exactly the minimal Pages deploy permissions"


def test_deploy_docs_runs_no_build_commands(wf):
    # The npm/Astro build must stay out of the job holding the Pages/OIDC
    # permissions — a compromised dependency must not run with them in scope.
    job = wf["jobs"][DOCS_DEPLOY_JOB]
    commands = [step["run"].strip() for step in job["steps"] if "run" in step]
    assert commands == [SHELL_FORM], (
        "deploy-docs must only report its CPU count and run "
        "configure-pages/deploy-pages on the uploaded artifact, never build "
        "commands"
    )


def test_main_push_trigger_covers_only_main(wf):
    assert push_branches_of(wf) == ("main",), (
        "main.yml push trigger must cover exactly main"
    )


def test_no_stray_docs_workflow_exists():
    # The docs lane merged into main.yml; a resurrected docs.yml would run a
    # second, competing Pages deploy pipeline.
    assert not (REPO_ROOT / ".github/workflows/docs.yml").exists()


def _needs_edge_into_stable_job(jobs):
    # A stable check job made to depend on the nightly lane.
    jobs["check-cli"]["needs"] = [_NIGHTLY_JOB]


def _nightly_step_in_another_job(jobs):
    # A +nightly step smuggled into a stable job.
    jobs["check-cli"].setdefault("steps", []).append(
        {"name": "sneaky", "run": "cargo +nightly-2026-01-22 build"}
    )


_BAD_ISOLATION_MUTATIONS = [
    _needs_edge_into_stable_job,
    _nightly_step_in_another_job,
]


@pytest.mark.parametrize("mutate", _BAD_ISOLATION_MUTATIONS)
def test_isolation_rejects_known_bad_shapes(wf, mutate):
    bad = copy.deepcopy(wf)
    mutate(bad["jobs"])
    with pytest.raises(AssertionError):
        _isolation_invariants(bad)


# --- Vendored-runtime assembly / smoke jobs ----------------------------


def test_assemble_and_smoke_hold_no_permissions(wf):
    # Both jobs handle untrusted third-party input, so neither may reach the
    # release secret, mint an OIDC token, or write attestations.
    for name in ("assemble-runtime", "smoke-runtime"):
        assert wf["jobs"][name].get("permissions") == {}, (
            f"{name} must declare permissions: {{}}"
        )


def test_assemble_and_smoke_never_reference_the_signing_secret(wf):
    for job_name, step in _all_steps(wf["jobs"]):
        if job_name in ("assemble-runtime", "smoke-runtime"):
            assert not _references_secret(step), (
                f"{job_name} references the signing secret"
            )


def test_release_and_prerelease_need_both_runtime_jobs(wf):
    for name in ("prerelease", "release"):
        needs = _needs(wf["jobs"][name])
        assert "assemble-runtime" in needs, f"{name} must need assemble-runtime"
        assert "smoke-runtime" in needs, f"{name} must need smoke-runtime"


def test_smoke_runtime_covers_every_target_natively(wf):
    from tasks.shared.targets import ALIASES

    matrix = wf["jobs"]["smoke-runtime"]["strategy"]["matrix"]["include"]
    covered = {leg["platform"] for leg in matrix}
    assert covered == set(ALIASES), "the smoke matrix must cover every target"
    images = {leg["os"] for leg in matrix}
    assert "macos-13" not in images, "macos-13 is a retired runner image"


def test_smoke_runtime_needs_the_assembly(wf):
    assert "assemble-runtime" in _needs(wf["jobs"]["smoke-runtime"])


_PINNED_ACTION = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _workflow_uses(path):
    workflow = yaml.safe_load(path.read_text())
    for job_name, step in _all_steps(workflow["jobs"]):
        if "uses" in step:
            yield job_name, step["uses"]


def _mise_floor():
    return tomllib.loads((REPO_ROOT / "mise.toml").read_text())["min_version"]


@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_every_mise_action_installs_the_mise_floor(workflow_path):
    workflow = yaml.safe_load(workflow_path.read_text())
    versions = [
        (step.get("with") or {}).get("version")
        for _, step in _all_steps(workflow["jobs"])
        if step.get("uses", "").startswith(MISE_ACTION_USES_PREFIX)
    ]

    assert versions == [_mise_floor()] * len(versions)


def test_every_mise_action_checks_mise_against_its_release_checksum():
    assert mise_checksum_findings(repository_workflows()) == []


def test_the_release_jobs_restore_no_cache_but_their_own_cargo_cache():
    assert release_cache_findings(repository_workflows()) == []


def test_the_lock_holds_a_checksum_of_minisign_for_every_platform():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]
    lock = tomllib.loads((REPO_ROOT / "mise.lock").read_text())

    assert minisign_lock_findings(tools, lock) == []


def test_the_lock_holds_a_checksum_of_every_tool_but_rust_and_cosign():
    tools = tomllib.loads((REPO_ROOT / "mise.toml").read_text())["tools"]
    lock = tomllib.loads((REPO_ROOT / "mise.lock").read_text())

    assert unchecked_tool_findings(tools, lock) == []


@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_every_action_is_pinned_to_a_commit(workflow_path):
    uses = list(_workflow_uses(workflow_path))
    assert uses, f"{workflow_path.name} uses no action"
    for job_name, action in uses:
        assert _PINNED_ACTION.match(action), (
            f"{workflow_path.name} {job_name} uses {action}, not a 40-hex SHA"
        )


def _step_index(job, name):
    names = [step.get("name") for step in job["steps"]]
    assert name in names, f"{name!r} is not a step"
    return names.index(name)


_RUNTIME_TREE_CACHE = "Cache the design-automation runtime trees"


def test_the_integration_job_restores_the_runtime_trees_before_the_tests(wf):
    job = wf["jobs"]["test-integration"]
    cache = job["steps"][_step_index(job, _RUNTIME_TREE_CACHE)]

    assert _step_action(cache) == "actions/cache"
    assert cache["with"]["path"] == "cli/target/design-automation-cache"
    assert "hashFiles('pins.toml')" in cache["with"]["key"]
    assert "runner.os" in cache["with"]["key"]
    assert _step_index(job, _RUNTIME_TREE_CACHE) < _step_index(
        job, "Run integration tests"
    )


# --- Job token permissions ---------------------------------------------


JOB_ALLOWED_THE_DEFAULT_TOKEN = "approve-release"


def _installs_packages(job):
    return any(step.action == MISE_ACTION for step in job.steps)


def _may_hold_the_default_token(job):
    return job.id == JOB_ALLOWED_THE_DEFAULT_TOKEN and not _installs_packages(
        job
    )


def _jobs_wrongly_holding_the_default_token(workflow):
    return [
        job.id
        for job in workflow.jobs.values()
        if job.effective_permissions.is_repository_default
        and not _may_hold_the_default_token(job)
    ]


def _main_workflow_without_permissions_on(job_name):
    workflow = Workflow.load(WORKFLOW.read_text())
    del workflow.document["jobs"][job_name]["permissions"]
    return workflow


@pytest.mark.parametrize("job_name", [DOCS_BUILD_JOB, DOCS_DEPLOY_JOB])
def test_the_permissions_guard_names_a_job_that_declares_none(job_name):
    workflow = _main_workflow_without_permissions_on(job_name)

    assert _jobs_wrongly_holding_the_default_token(workflow) == [job_name]


def test_the_permissions_guard_names_an_exempt_job_that_installs_packages():
    workflow = Workflow.load(WORKFLOW.read_text())
    workflow.document["jobs"][JOB_ALLOWED_THE_DEFAULT_TOKEN]["steps"].append(
        {"uses": f"{MISE_ACTION}@v4"}
    )

    assert _jobs_wrongly_holding_the_default_token(workflow) == [
        JOB_ALLOWED_THE_DEFAULT_TOKEN
    ]


def test_the_permissions_guard_accepts_permissions_set_for_the_workflow():
    workflow = _main_workflow_without_permissions_on(DOCS_BUILD_JOB)
    workflow.document["permissions"] = {"contents": "read"}

    assert _jobs_wrongly_holding_the_default_token(workflow) == []


@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_every_job_but_the_release_approval_declares_its_permissions(
    workflow_path,
):
    workflow = Workflow.load(workflow_path.read_text())

    assert _jobs_wrongly_holding_the_default_token(workflow) == []


READ_ONLY_CHECKS = (
    "check-build-system",
    "check-docs",
    "check-measure-harness",
    "check-supply-chain",
    "check-visualiser-frontend",
)


@pytest.mark.parametrize("job_name", READ_ONLY_CHECKS)
def test_a_check_that_only_reads_the_code_holds_a_read_only_token(wf, job_name):
    assert wf["jobs"][job_name].get("permissions") == {"contents": "read"}


# --- Pull-request contention -------------------------------------------

PUSH_ONLY = "github.event_name == 'push'"
GATE_JOB = "ci-passed"


def test_editing_a_pull_request_description_does_not_rerun_ci(wf):
    types = wf[True]["pull_request"]["types"]
    assert "edited" not in types
    assert "synchronize" in types


def test_a_new_push_to_a_pull_request_cancels_its_superseded_run(wf):
    concurrency = wf["concurrency"]
    assert "github.event.pull_request.number" in concurrency["group"]
    assert (
        concurrency["cancel-in-progress"]
        == "${{ github.event_name == 'pull_request' }}"
    )


def test_runs_outside_pull_requests_never_share_a_concurrency_group(wf):
    # A main run can wait on release approval indefinitely; a shared group
    # would hold back, then evict, every push queued behind it.
    assert "github.run_id" in wf["concurrency"]["group"]


def test_the_measurement_harness_runs_only_on_main(wf):
    assert wf["jobs"]["check-measure-harness"].get("if") == PUSH_ONLY


def _push_only_jobs(jobs):
    push_only = {
        name for name, job in jobs.items() if job.get("if") == PUSH_ONLY
    }
    while True:
        grown = push_only | {
            name for name, job in jobs.items() if set(_needs(job)) & push_only
        }
        if grown == push_only:
            return push_only
        push_only = grown


def _blocking_pull_request_checks(jobs):
    excluded = _push_only_jobs(jobs) | {GATE_JOB}
    return {
        name
        for name, job in jobs.items()
        if name not in excluded and not job.get("continue-on-error")
    }


def test_the_gate_is_the_check_the_ruleset_requires(wf):
    assert wf["jobs"][GATE_JOB]["name"] == "CI passed"


def test_the_gate_waits_on_every_blocking_pull_request_check(wf):
    jobs = wf["jobs"]
    checks = _blocking_pull_request_checks(jobs)
    assert {"test-unit", "check-cli"} <= checks
    assert set(_needs(jobs[GATE_JOB])) == checks


def test_the_gate_reports_even_when_a_check_fails(wf):
    # A skipped required check counts as passing.
    assert wf["jobs"][GATE_JOB].get("if") == "always()"


_GATE_STEP = "Require every check to have succeeded"


def _run_gate(wf, results):
    job = wf["jobs"][GATE_JOB]
    step = job["steps"][_step_index(job, _GATE_STEP)]
    env = {
        **os.environ,
        **{name: json.dumps(results) for name in step.get("env", {})},
    }
    return subprocess.run(
        ["bash", "-c", step["run"]], env=env, check=False
    ).returncode


@pytest.mark.parametrize(
    ("results", "passes"),
    [
        (["success", "success"], True),
        (["success", "failure"], False),
        (["success", "cancelled"], False),
        (["success", "skipped"], False),
    ],
)
def test_the_gate_passes_only_when_every_check_succeeded(wf, results, passes):
    assert (_run_gate(wf, results) == 0) is passes


LINUX = "ubuntu-latest"
MACOS = "macos-latest"
BOTH_SYSTEMS = {LINUX, MACOS}
MACOS_LEFT_OUT_OF_PULL_REQUESTS = (
    "${{ github.event_name == 'pull_request' && 'macos-latest' || 'none' }}"
)
_SYSTEMS_EXCLUDED = {
    "pull_request": {MACOS_LEFT_OUT_OF_PULL_REQUESTS: MACOS},
    "push": {MACOS_LEFT_OUT_OF_PULL_REQUESTS: "none"},
}


def _systems_tested(job, event):
    resolved = copy.deepcopy(job)
    for excluded in resolved["strategy"]["matrix"].get("exclude", []):
        excluded["os"] = _SYSTEMS_EXCLUDED[event][excluded["os"]]
    return {
        instance.combination["os"] for instance in job_instances("", resolved)
    }


@pytest.mark.parametrize(
    ("job_name", "event", "systems"),
    [
        ("test-unit", "pull_request", BOTH_SYSTEMS),
        ("test-integration", "pull_request", {LINUX}),
        ("test-e2e", "pull_request", {LINUX}),
        ("test-unit", "push", BOTH_SYSTEMS),
        ("test-integration", "push", BOTH_SYSTEMS),
        ("test-e2e", "push", BOTH_SYSTEMS),
    ],
)
def test_each_event_runs_the_tests_on_its_systems(wf, job_name, event, systems):
    assert _systems_tested(wf["jobs"][job_name], event) == systems


@pytest.mark.parametrize(
    "job_name", ["test-unit", "test-integration", "test-e2e"]
)
def test_the_prerelease_and_the_gate_wait_on_every_test_job(wf, job_name):
    jobs = wf["jobs"]

    assert job_name in _needs(jobs["prerelease"])
    assert job_name in _needs(jobs[GATE_JOB])
    assert "if" not in jobs[job_name]
    assert "continue-on-error" not in jobs[job_name]


def test_the_architecture_job_caches_cargo_pups_build_directory(wf):
    job = wf["jobs"]["check-architecture"]
    rust_cache = next(
        step
        for step in job["steps"]
        if _step_action(step) == "Swatinem/rust-cache"
    )

    assert rust_cache["with"]["workspaces"].splitlines() == [
        "cli",
        "cli -> .pup",
    ]


# The CI timing tasks read GitHub Actions runs with the operator's `gh` login,
# so no workflow may run one. Keyed on the invoke target rather than the task
# name, so a renamed or alias task is caught too.
CI_TIMING_TASK_BODIES = frozenset(
    {
        measure.ci_run.body,
        measure.compare_ci.body,
        measure.calibrate_speed.body,
        measure.check_ci_accuracy.body,
        measure.baseline_inventory.body,
        measure.check_coverage.body,
        measure.estimate_release.body,
    }
)
_INVOKE_TARGET = re.compile(r"\binvoke (?P<name>[\w.-]+)")


def _invoked_body(name):
    try:
        return tasks.ns[name].body
    except KeyError, ValueError:
        return None


def _ci_timing_offences(workflow, reached, body_of):
    offences = []
    for job_name, job in workflow["jobs"].items():
        offences.extend(
            f"{job_name} reaches {task}"
            for task in sorted(reached(job))
            if body_of(task) in CI_TIMING_TASK_BODIES
        )
        offences.extend(
            f"{job_name} runs invoke {invoked['name']}"
            for step in steps_of(job)
            for invoked in _INVOKE_TARGET.finditer(step.get("run", ""))
            if _invoked_body(invoked["name"]) in CI_TIMING_TASK_BODIES
        )
    return offences


@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_no_workflow_reaches_a_ci_timing_task(workflow_path):
    workflow = yaml.safe_load(workflow_path.read_text())

    assert not _ci_timing_offences(workflow, tasks_reached_by, invoke_body)


def _synthetic_mise(*entries):
    run_lines = {name: run for name, _, run in entries}
    graph = TaskGraph.parse(
        json.dumps(
            [
                {"name": name, "depends": list(depends), "run": list(run)}
                for name, depends, run in entries
            ]
        )
    )

    def reached(job):
        roots = tasks_run_by(job)
        return frozenset(roots).union(*(graph.closure(r) for r in roots))

    def body_of(task):
        return next(
            (
                _invoked_body(line.removeprefix("invoke "))
                for line in run_lines[task]
                if line.startswith("invoke ")
            ),
            None,
        )

    return reached, body_of


def test_the_ci_timing_fence_catches_an_alias_reached_through_a_dependent():
    reached, body_of = _synthetic_mise(
        ("lint", ["timing-alias"], ["true"]),
        ("timing-alias", [], ["invoke measure.ci-run"]),
    )
    workflow = {"jobs": {"check": {"steps": [{"run": "mise run lint"}]}}}

    assert _ci_timing_offences(workflow, reached, body_of) == [
        "check reaches timing-alias"
    ]


def test_the_ci_timing_fence_catches_a_step_invoking_the_task_directly():
    reached, body_of = _synthetic_mise()
    workflow = {
        "jobs": {
            "check": {
                "steps": [{"run": "uv run --frozen invoke measure.ci-run"}]
            }
        }
    }

    assert _ci_timing_offences(workflow, reached, body_of) == [
        "check runs invoke measure.ci-run"
    ]


def test_every_ci_timing_body_is_the_body_of_a_mise_task():
    bodies = {invoke_body(task) for task in task_graph().depends}

    assert bodies >= CI_TIMING_TASK_BODIES


MEASURE_TASK_PREFIX = "measure:"


def _measure_task_offences(workflow, reached):
    offences = []
    for job_name, job in workflow["jobs"].items():
        for step in steps_of(job):
            for task in tasks_named_by_step(step.get("run", "")):
                offences.extend(
                    f"{job_name} runs {task}"
                    if offender == task
                    else f"{job_name} runs {task}, reaching {offender}"
                    for offender in sorted({task, *reached(task)})
                    if offender.startswith(MEASURE_TASK_PREFIX)
                )
    return offences


def _synthetic_closure(*entries):
    return TaskGraph.parse(
        json.dumps(
            [
                {"name": name, "depends": list(depends), "run": ["true"]}
                for name, depends in entries
            ]
        )
    ).closure


def _workflow_running(*runs):
    return {"jobs": {"check": {"steps": [{"run": run} for run in runs]}}}


@pytest.mark.parametrize(
    "workflow_path",
    workflow_paths(REPO_ROOT / ".github/workflows"),
    ids=lambda path: path.name,
)
def test_no_workflow_runs_a_measure_task(workflow_path):
    workflow = yaml.safe_load(workflow_path.read_text())

    assert not _measure_task_offences(workflow, task_graph().closure)


def test_the_measure_fence_catches_a_measure_task_run_by_a_step():
    workflow = _workflow_running("mise run measure:estimate-release")

    assert _measure_task_offences(workflow, _synthetic_closure()) == [
        "check runs measure:estimate-release"
    ]


@pytest.mark.parametrize(
    "run", ["mise run lint ::: measure:x", "mise run -q measure:x"]
)
def test_the_measure_fence_catches_a_measure_task_in_a_multi_task_step(run):
    assert _measure_task_offences(
        _workflow_running(run), _synthetic_closure()
    ) == ["check runs measure:x"]


@pytest.mark.parametrize(
    ("run", "dependent"),
    [("mise run lint", "lint"), ("mise run lint ::: foo", "foo")],
)
def test_the_measure_fence_catches_a_measure_task_reached_through_a_dependent(
    run, dependent
):
    reached = _synthetic_closure((dependent, ["measure:x"]), ("measure:x", []))

    assert _measure_task_offences(_workflow_running(run), reached) == [
        f"check runs {dependent}, reaching measure:x"
    ]


def test_the_measure_fence_leaves_the_harness_smoke_check_alone():
    workflow = _workflow_running(
        "mise run test:integration:measure -- --engine=git"
    )

    assert _measure_task_offences(workflow, task_graph().closure) == []
