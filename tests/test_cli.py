import json
from pathlib import Path

import pytest

from agentforge import __version__
from agentforge.cli import DEMO_DIR, build_parser, main
from tests.helpers import make_project


def test_demo_cassette_is_consistent():
    index = json.loads((DEMO_DIR / "cassette" / "cassette.json").read_text(encoding="utf-8"))
    for stage, files in index["sequence"].items():
        assert files, f"etapa sin respuestas: {stage}"
        for name in files:
            assert (DEMO_DIR / "cassette" / name).is_file(), name
    assert (DEMO_DIR / "requirement.txt").read_text(encoding="utf-8").strip()


def test_parser_requires_a_command_and_reports_version(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args([])
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    assert __version__ in capsys.readouterr().out


def test_run_with_anthropic_provider_and_no_key_exits_with_config_error(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    code = main(["run", "--text", "algo", "--out", str(tmp_path / "out")])
    assert code == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err


def test_run_with_exhausted_cassette_reports_llm_error(tmp_path):
    cassette = tmp_path / "cassette"
    cassette.mkdir()
    (cassette / "cassette.json").write_text(json.dumps({"sequence": {}}))
    out = tmp_path / "out"
    code = main(
        [
            "run",
            "--text",
            "algo",
            "--provider",
            "replay",
            "--cassette",
            str(cassette),
            "--out",
            str(out),
        ]
    )
    assert code == 2
    assert json.loads((out / "metrics.json").read_text())["error"]


def test_check_command_runs_gates_on_an_existing_project(tmp_path, capsys):
    make_project(tmp_path / "manual")
    code = main(["check", str(tmp_path / "manual")])
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out) == {
        "coverage": 100.0, "tests_total": 5, "lint_issues": 0, "security_issues": 0,
    }  # fmt: skip
    assert "✔ pruebas" in captured.err


def test_check_command_returns_failure_for_poor_projects_and_missing_directory(tmp_path, capsys):
    make_project(tmp_path / "bad", app='"""Doc."""\n\nimport os\n\nX = 1\n')
    assert main(["check", str(tmp_path / "bad")]) == 1
    assert main(["check", str(tmp_path / "no_existe")]) == 2
    assert "no es una carpeta" in capsys.readouterr().err


def test_report_command_requires_metrics_file(tmp_path, capsys):
    assert main(["report", str(tmp_path)]) == 2
    assert "no existe" in capsys.readouterr().err


@pytest.mark.integration
def test_demo_end_to_end_in_replay_mode(tmp_path, capsys):
    out = tmp_path / "demo"
    assert main(["demo", "--out", str(out)]) == 0

    data = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    summary = data["summary"]
    assert data["success"] and data["provider"] == "replay"
    # La demo ejercita a propósito los tres mecanismos de corrección.
    assert data["reworks"] == 1
    assert summary["defects_caught"] == 5
    assert summary["by_gate"]["lint"]["failures"] == 1
    assert summary["by_gate"]["pruebas"]["failures"] == 1
    assert summary["by_gate"]["revisión"]["failures"] == 1
    assert summary["final"]["pruebas"]["coverage"] >= 80
    assert (
        summary["final"]["seguridad"]["high"] == 0 and summary["final"]["seguridad"]["medium"] == 0
    )

    project = out / "project"
    for name in ("app/main.py", "tests/test_due_date.py", "README.md", "requirements.txt",
                 "Dockerfile", ".github/workflows/ci.yml", "docs/requirements.md", "docs/design.md",
                 "docs/review.json"):  # fmt: skip
        assert (project / name).is_file(), name
    assert "due_date cannot be in the past" in (project / "app/models.py").read_text()
    assert (out / "REPORT.md").read_text(encoding="utf-8").startswith("# Informe de corrida")
    assert "Éxito" in (out / "run.log").read_text(encoding="utf-8")

    # El proyecto generado supera los mismos controles ejecutados de forma independiente.
    capsys.readouterr()
    assert main(["check", str(project)]) == 0
    assert json.loads(capsys.readouterr().out)["coverage"] >= 80


@pytest.mark.integration
def test_demo_with_one_attempt_fails_at_the_lint_gate_and_report_shows_baseline(tmp_path, capsys):
    out = tmp_path / "strict"
    assert main(["demo", "--out", str(out), "--max-attempts", "1"]) == 1
    data = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert not data["success"] and data["failed_stage"] == "code"

    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"minutos_manual": {}, "calidad_manual": {"coverage": 50}}))
    target = tmp_path / "informe.md"
    assert main(["report", str(out), "--baseline", str(baseline), "--output", str(target)]) == 0
    text = Path(target).read_text(encoding="utf-8")
    assert "❌ fallida (etapa: code)" in text
    assert "Comparación contra la línea base manual" in text
    capsys.readouterr()
    assert main(["report", str(out)]) == 0
    assert "# Informe de corrida" in capsys.readouterr().out
