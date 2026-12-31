from tasks.shared.yaml_documents import load_yaml

RUN_BY_A_CI_EXPERIMENT_PUSH = [
    "on: {push: {branches: [ci-experiment/**]}}",
    "on: {push: {branches: [ci-experiment/*]}}",
    "on: {push: {branches: [ci-experiment/pp-1015]}}",
    "on: {push: {branches: ci-experiment/**}}",
    "on: push",
    "on: [push, pull_request]",
    "on: {push: }",
    "on: {push: {paths: [cli/**]}}",
    "on: {push: {branches: ['**']}}",
    "on: {push: {branches: [main, 'ci-*/**']}}",
    "on: {push: {branches-ignore: [main]}}",
    "on: {push: {branches-ignore: [ci-experiment/pp-1015]}}",
    "on: {push: {branches: ['**', '!ci-experiment/**']}}",
    "on: create",
    "on: [create, pull_request]",
    "on: {push: {branches: ['*/*/*/[0-9]']}}",
    "on: {push: {branches: ['*/*/candidate/*']}}",
    "on: {push: {branches: ['ci-*/*/baseline/[0-9][0-9]']}}",
    "on: {push: {branches-ignore: ['*/*/*/[0-9]']}}",
]

NOT_RUN_BY_A_CI_EXPERIMENT_PUSH = [
    "on: {push: {branches: [main]}}",
    "on: {push: {branches: [experiment/**]}}",
    "on: {push: {branches: [ci-experiments/**]}}",
    "on: {push: {branches: ['ci-*']}}",
    "on: {push: {branches-ignore: [ci-experiment/**]}}",
    "on: {push: {branches-ignore: ['**']}}",
    "on: {push: {tags: ['v*']}}",
    "on: {push: {tags-ignore: ['v*']}}",
    "on: pull_request",
    "on: {pull_request: {branches: [ci-experiment/**]}}",
    "on: {schedule: [{cron: '0 0 * * *'}]}",
    "",
]

GUARD_ONLY_SHAPES = [
    "on: {pull_request: {branches: [ci-experiment/other/**]}}",
    "on: {push: {branches: ['ci-experiment/*/*/*']}}",
    "on: {push: {branches: ['ci-experiment/warm-*/**']}}",
    "on: {push: {branches: ['*']}}",
    "on: {push: {branches: [ci-experiment/**, '!ci-experiment/warm*/**']}}",
    "on: {push: {branches: ['!ci-experiment/warm*/**', ci-experiment/**]}}",
    "on: {push: {branches-ignore: ci-experiment/**}}",
    "on: {push: {branches: main}}",
    "on: [pull_request, workflow_dispatch]",
]

EVERY_TRIGGER_SHAPE = [
    *RUN_BY_A_CI_EXPERIMENT_PUSH,
    *NOT_RUN_BY_A_CI_EXPERIMENT_PUSH,
    *GUARD_ONLY_SHAPES,
]


def workflow_with_triggers(shape: str) -> dict:
    return {**(load_yaml(shape) or {}), "jobs": {}}
