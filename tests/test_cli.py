from click.testing import CliRunner

from docforge.cli import cli


def test_cli_extract_finds_known_entity():
    res = CliRunner().invoke(cli, ["extract", "Patient has type 2 diabetes mellitus"])
    assert res.exit_code == 0
    assert "E11" in res.output


def test_cli_extract_unknown_text_has_no_fake_diabetes():
    res = CliRunner().invoke(cli, ["extract", "The weather is sunny today"])
    assert res.exit_code == 0
    assert "E11.9" not in res.output
    assert "diabetes" not in res.output.lower()


def test_cli_extract_requires_input():
    res = CliRunner().invoke(cli, ["extract"])
    assert res.exit_code != 0


def test_cli_bench_runs():
    res = CliRunner().invoke(cli, ["bench"])
    assert res.exit_code == 0
    assert "F1=" in res.output
