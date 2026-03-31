"""Smoke tests for CLI entrypoint."""

from typer.testing import CliRunner

from navall.cli import app

runner = CliRunner()


class TestCLI:
    def test_version(self) -> None:
        result = runner.invoke(app, ["version"])
        assert result.exit_code == 0
        assert "navall" in result.stdout

    def test_no_args_shows_help(self) -> None:
        result = runner.invoke(app, [])
        # Typer no_args_is_help exits with code 0 or 2 depending on version
        assert result.exit_code in (0, 2)
        assert "Usage" in result.stdout or "navall" in result.stdout

    def test_sources_check_runs(self) -> None:
        result = runner.invoke(app, ["sources", "check"])
        # exit 0 if sources are reachable, 1 if not — either is valid in tests
        assert result.exit_code in (0, 1)
        assert "amfi" in result.stdout.lower() or "mfapi" in result.stdout.lower()

    def test_bootstrap_runs(self) -> None:
        result = runner.invoke(app, ["bootstrap"])
        # Succeeds if live AMFI is reachable, fails gracefully otherwise
        assert result.exit_code in (0, 1)
        assert "bootstrap" in result.stdout.lower() or "fetch" in result.stdout.lower()

    def test_validate_runs(self) -> None:
        result = runner.invoke(app, ["validate"])
        # Succeeds if curated outputs exist, fails otherwise — both valid
        assert result.exit_code in (0, 1)
        assert "check" in result.stdout.lower() or "valid" in result.stdout.lower()

    def test_report_runs(self) -> None:
        result = runner.invoke(app, ["report"])
        assert result.exit_code == 0
        assert "gap" in result.stdout.lower()
