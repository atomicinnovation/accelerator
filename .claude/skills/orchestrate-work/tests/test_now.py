import json

DERIVED = """\
Current Date/Time (UTC): 2026-03-04T05:06:07+00:00
Timestamp For Filename: 2026-03-04_05-06-07
Current Revision: abc123
Repository Name: example
Author: Ada Lovelace
"""


def derive():
    return DERIVED


def test_the_utc_time_is_printed_by_default(script, capsys):
    assert script("now").main([], derive=derive) == 0

    assert capsys.readouterr().out == "2026-03-04T05:06:07+00:00\n"


def test_the_filename_stamp_is_printed_on_request(script, capsys):
    script("now").main(["--stamp"], derive=derive)

    assert capsys.readouterr().out == "2026-03-04_05-06-07\n"


def test_the_utc_date_is_printed_on_request(script, capsys):
    script("now").main(["--date"], derive=derive)

    assert capsys.readouterr().out == "2026-03-04\n"


def test_every_derived_field_is_printed_as_json(script, capsys):
    script("now").main(["--json"], derive=derive)

    assert json.loads(capsys.readouterr().out) == {
        "utc": "2026-03-04T05:06:07+00:00",
        "stamp": "2026-03-04_05-06-07",
        "revision": "abc123",
        "repository": "example",
        "author": "Ada Lovelace",
    }


def test_output_without_a_utc_time_is_an_error(script, capsys):
    assert script("now").main([], derive=lambda: "Author: Ada\n") == 1

    assert "no UTC time" in capsys.readouterr().err
