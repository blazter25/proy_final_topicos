"""Pruebas de la API programática (la comparten la CLI y el servidor MCP)."""

from __future__ import annotations

import json

from agentforge import api
from agentforge.context import Config
from agentforge.llm import ReplayClient
from tests.helpers import make_project


def test_describe_stages_lists_the_six_stages_in_order_with_their_gates():
    stages = api.describe_stages()
    assert [s["stage"] for s in stages] == [
        "requirements",
        "design",
        "code",
        "tests",
        "review",
        "delivery",
    ]
    by_stage = {s["stage"]: s["gates"] for s in stages}
    assert by_stage["code"] == ["sintaxis", "lint", "seguridad"]
    assert by_stage["tests"][-1] == "pruebas"
    assert by_stage["review"] == ["revisión"]


def test_check_project_reports_metrics_and_verdict(tmp_path):
    make_project(tmp_path)
    result = api.check_project(tmp_path)
    assert result["passed"] is True
    assert result["lint_issues"] == 0 and result["security_issues"] == 0
    assert result["tests_total"] >= 1 and result["coverage"] >= 80
    assert [g["name"] for g in result["gates"]] == ["lint", "seguridad", "pruebas"]


def test_check_project_fails_when_the_threshold_cannot_be_met(tmp_path):
    make_project(tmp_path)
    assert api.check_project(tmp_path, min_coverage=100.1)["passed"] is False


def test_run_pipeline_writes_metrics_and_report(tmp_path):
    out = tmp_path / "run"
    metrics = api.run_pipeline(
        "Quiero una API de tareas.",
        out,
        ReplayClient(api.DEMO_DIR / "cassette"),
        "replay",
        Config(),
    )
    assert metrics.success
    data = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert data["run_id"] == "run" and data["provider"] == "replay"
    assert (out / "REPORT.md").read_text(encoding="utf-8").startswith("#")


def test_run_demo_catches_five_defects_with_one_rework(tmp_path):
    metrics = api.run_demo(tmp_path / "demo")
    summary = metrics.summary()
    assert metrics.success and metrics.reworks == 1
    assert summary["defects_caught"] == 5
    assert summary["llm_calls"] == 11
