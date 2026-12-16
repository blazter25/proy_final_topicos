from agentforge.metrics import (
    AttemptRecord,
    RunMetrics,
    StageRecord,
    load_metrics,
    render_report,
)


def gate(name, passed, issues=0, **metrics):
    return {
        "name": name,
        "passed": passed,
        "summary": "",
        "details": "",
        "metrics": {"issues": issues, **metrics},
    }


def sample_run(provider="replay", total=10.0, approval=2.0):
    code = StageRecord("code", 1, status="ok")
    code.attempts = [
        AttemptRecord(1, 3.0, 1.0, 0.0, 100, 200, [gate("lint", False, 2)], False),
        AttemptRecord(
            2,
            4.0,
            1.5,
            2.0,
            120,
            220,
            [gate("lint", True), gate("seguridad", True, high=0, medium=0, low=1)],
            True,
        ),
    ]
    tests = StageRecord("tests", 1, status="ok")
    tests.attempts = [
        AttemptRecord(
            1, 3.0, 0.5, 0.0, 50, 60, [gate("pruebas", True, tests_total=12, coverage=91.5)], True
        )
    ]
    return RunMetrics(
        run_id="r1", started_at="2026-12-01T10:00:00-05:00", provider=provider, model="m",
        stages=[code, tests], success=True, total_duration_s=total, reworks=0,
    )  # fmt: skip


def test_summary_aggregates_calls_tokens_defects_and_time():
    summary = sample_run().summary()
    assert summary["llm_calls"] == 3
    assert (summary["input_tokens"], summary["output_tokens"]) == (270, 480)
    assert summary["gate_evaluations"] == 4 and summary["gate_failures"] == 1
    assert summary["defects_caught"] == 2
    assert summary["approval_wait_s"] == 2.0 and summary["machine_time_s"] == 8.0
    assert summary["by_gate"]["lint"] == {"evaluations": 2, "failures": 1, "defects": 2}
    assert summary["first_try_pass_rate"] == 0.5


def test_final_gate_metrics_keep_the_latest_passed_evaluation():
    final = sample_run().summary()["final"]
    assert final["pruebas"] == {"issues": 0, "tests_total": 12, "coverage": 91.5}
    assert final["seguridad"]["low"] == 1
    assert "lint" in final


def test_summary_of_empty_run_is_safe():
    empty = RunMetrics("r", "t", "replay", "m")
    summary = empty.summary()
    assert summary["first_try_pass_rate"] == 0 and summary["llm_calls"] == 0


def test_save_and_load_roundtrip(tmp_path):
    run = sample_run()
    run.save(tmp_path / "metrics.json")
    data = load_metrics(tmp_path / "metrics.json")
    assert data["run_id"] == "r1" and data["summary"]["defects_caught"] == 2
    assert data["stages"][0]["attempts"][1]["approval_s"] == 2.0


def test_report_contains_main_sections_and_figures():
    report = render_report(sample_run().to_dict())
    for heading in (
        "# Informe de corrida AgentForge",
        "## Etapas",
        "## Defectos detectados",
        "## Calidad",
    ):
        assert heading in report
    assert "✅ exitosa" in report
    assert "**2 defectos**" in report
    assert "cobertura 91.5 %" in report
    assert "Comparación contra la línea base" not in report


def test_report_marks_failed_runs_with_the_failed_stage():
    run = sample_run()
    run.success, run.failed_stage = False, "tests"
    assert "❌ fallida (etapa: tests)" in render_report(run.to_dict())


def baseline(minutes=None, quality=None):
    return {
        "minutos_manual": minutes
        or dict.fromkeys(("requirements", "design", "code", "tests", "review", "delivery")),
        "calidad_manual": quality or {},
    }


def test_baseline_with_replay_warns_that_times_are_not_comparable():
    minutes = {k: 10 for k in ("requirements", "design", "code", "tests", "review", "delivery")}
    report = render_report(sample_run("replay").to_dict(), baseline(minutes))
    assert "no son comparables" in report
    assert "Aceleración" not in report


def test_baseline_with_real_provider_computes_speedup():
    minutes = {k: 10 for k in ("requirements", "design", "code", "tests", "review", "delivery")}
    report = render_report(
        sample_run("anthropic", total=12.0, approval=2.0).to_dict(), baseline(minutes)
    )
    assert "**Aceleración:** ≈ 360.0×" in report  # 60 min * 60 / 10 s
    assert "no son comparables" not in report


def test_baseline_with_missing_minutes_asks_to_complete_them_and_shows_quality():
    quality = {"coverage": 55.0, "tests_total": 8, "lint_issues": 3, "security_issues": 1}
    report = render_report(sample_run("anthropic").to_dict(), baseline(quality=quality))
    assert "Completa `minutos_manual`" in report
    assert "| Cobertura (%) | 55.0 | 91.5 |" in report
    assert "| Violaciones de lint | 3 | 0 |" in report
    assert "pendiente" in report
