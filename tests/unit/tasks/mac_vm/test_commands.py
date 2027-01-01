import pytest
from invoke import Exit

from tasks.mac_vm import commands
from tasks.mac_vm.setup_steps import STEPS
from tasks.mac_vm.step_runner import StepStoppedError, Terminal


@pytest.mark.parametrize("key", [step.key for step in STEPS])
def test_each_step_has_one_command_that_reaches_the_terminal(mise, key):
    task = mise["tasks"][f"mac-vm:{key}"]

    assert task["run"] == f"invoke mac-vm.{key}"
    assert task["raw"] is True
    assert "depends" not in task


@pytest.mark.parametrize("step", STEPS, ids=lambda step: step.key)
def test_the_description_of_a_command_gives_the_steps_place(mise, step):
    description = mise["tasks"][f"mac-vm:{step.key}"]["description"]

    assert description.lower().startswith(step.place)
    assert step.place or not description.startswith("Step")


def test_a_refused_step_ends_with_an_error(monkeypatch):
    asked = []

    def refusing(key, arguments):
        asked.append((key, arguments))
        return 1

    monkeypatch.setattr(commands, "main", refusing)

    with pytest.raises(Exit):
        commands.ns["create-account"].body(None, print_=True, undo=True)

    assert asked == [("create-account", ["--print", "--undo"])]


def test_a_fetch_that_stops_says_why_and_shows_no_traceback(monkeypatch):
    def stopped(work):
        raise StepStoppedError("this is not a jj workspace")

    monkeypatch.setattr(commands.LiveWork, "fetch", stopped)

    with pytest.raises(Exit, match="jj workspace"):
        commands.ns["fetch"].body(None)


def _typing(monkeypatch, *answers):
    given = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _: next(given))


def test_only_a_whole_yes_is_a_yes(monkeypatch):
    _typing(monkeypatch, "", "y", "ja", " YES ")
    assert Terminal().confirm("Go on?")

    _typing(monkeypatch, "n", "no")
    assert not Terminal().confirm("Go on?")


def test_a_choice_is_one_of_the_numbers(monkeypatch):
    _typing(monkeypatch, "0", "3", "b", "2")

    assert Terminal().choose("Which?", ["a", "b"]) == "b"


def test_a_pause_says_what_the_return_does(monkeypatch):
    prompts = []
    monkeypatch.setattr("builtins.input", prompts.append)

    Terminal().wait("Read this.", "Press Return to go on")

    assert prompts == ["Read this.\nPress Return to go on: "]


def test_a_name_is_taken_as_it_was_typed(monkeypatch):
    _typing(monkeypatch, " Ci-Vm ")

    assert Terminal().type_in("Which one?") == "Ci-Vm"


def test_a_pipe_is_no_person(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)

    assert not Terminal().is_a_person


def test_a_terminal_that_is_gone_does_not_stop_the_closing_work(monkeypatch):
    class Gone:
        def write(self, text):
            raise OSError("no terminal")

        def flush(self):
            raise OSError("no terminal")

    monkeypatch.setattr("sys.stdout", Gone())

    Terminal().say("this goes nowhere")


def test_a_text_cannot_steer_the_terminal(capsys):
    Terminal().say("a file\x1b[2J\x07\nand \u202eanother")

    assert capsys.readouterr().out == "a file?[2J?\nand ?another\n"
