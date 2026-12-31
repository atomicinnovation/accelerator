import pytest
from invoke import Exit

from tasks.mac_vm import commands
from tasks.mac_vm.setup_steps import STEPS
from tasks.mac_vm.step_runner import Terminal


@pytest.mark.parametrize("key", [step.key for step in STEPS])
def test_each_step_has_one_command_that_reaches_the_terminal(mise, key):
    task = mise["tasks"][f"mac-vm:{key}"]

    assert task["run"] == f"invoke mac-vm.{key}"
    assert task["raw"] is True
    assert "depends" not in task


def test_a_refused_step_ends_with_an_error(monkeypatch):
    asked = []

    def refusing(key, arguments):
        asked.append((key, arguments))
        return 1

    monkeypatch.setattr(commands, "main", refusing)

    with pytest.raises(Exit):
        commands.ns["u3"].body(None, print_=True, undo=True)

    assert asked == [("u3", ["--print", "--undo"])]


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
