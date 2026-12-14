from agentforge.agents import CodeAgent
from agentforge.context import Config
from agentforge.orchestrator import (
    ApprovalDecision,
    AutoApprover,
    InteractiveApprover,
    Pipeline,
    Stage,
    build_stages,
    scaffold,
)
from tests.helpers import ScriptedLLM, StubGate, code_response

CFG = Config(max_attempts=3, max_rework_rounds=2)


def one_stage_pipeline(tmp_path, llm, gates, approver=None, config=CFG, log=None):
    stages = [Stage(CodeAgent(llm, config), gates)]
    return Pipeline(llm, tmp_path / "p", config, approver, log, "scripted", stages)


def test_happy_path_runs_single_attempt_and_records_metrics(tmp_path):
    llm = ScriptedLLM({"code": [code_response()]})
    metrics = one_stage_pipeline(tmp_path, llm, [StubGate([True])]).run("req", run_id="r1")
    assert metrics.success and metrics.run_id == "r1"
    assert metrics.provider == "scripted" and metrics.model == "scripted"
    record = metrics.stages[0]
    assert (record.name, record.visit, record.status) == ("code", 1, "ok")
    attempt = record.attempts[0]
    assert attempt.passed and attempt.input_tokens == 10 and attempt.output_tokens == 20
    assert attempt.llm_latency_s == 0.5
    assert metrics.summary()["llm_calls"] == 1


def test_failed_gate_sends_concrete_feedback_to_the_next_attempt(tmp_path):
    llm = ScriptedLLM({"code": [code_response("A = 1"), code_response("A = 2")]})
    gate = StubGate([False, True])
    metrics = one_stage_pipeline(tmp_path, llm, [gate]).run("req")
    assert metrics.success
    first, second = llm.prompts_for("code")
    assert "Correcciones requeridas" not in first
    assert "Correcciones requeridas" in second
    assert "[stub] falló" in second and "detalle del fallo #1" in second
    assert [a.passed for a in metrics.stages[0].attempts] == [False, True]
    assert metrics.summary()["defects_caught"] == 2


def test_run_fails_after_exhausting_attempts(tmp_path):
    llm = ScriptedLLM({"code": [code_response()] * 3})
    metrics = one_stage_pipeline(tmp_path, llm, [StubGate([False, False, False])]).run("req")
    assert not metrics.success
    assert metrics.failed_stage == "code"
    assert metrics.stages[0].status == "failed"
    assert len(metrics.stages[0].attempts) == 3


def test_gates_stop_at_the_first_failure(tmp_path):
    llm = ScriptedLLM({"code": [code_response(), code_response()]})
    first, second = StubGate([False, True], "uno"), StubGate([True, True], "dos")
    one_stage_pipeline(tmp_path, llm, [first, second]).run("req")
    assert first.calls == 2 and second.calls == 1


def test_malformed_agent_output_counts_as_failed_attempt_and_retries(tmp_path):
    llm = ScriptedLLM({"code": ["sin bloques de archivo", code_response()]})
    metrics = one_stage_pipeline(tmp_path, llm, [StubGate([True])]).run("req")
    assert metrics.success
    first = metrics.stages[0].attempts[0]
    assert first.gates[0]["name"] == "formato_salida" and not first.passed
    assert "ningún bloque" in llm.prompts_for("code")[1]


def test_review_rework_returns_to_code_with_findings_then_continues(tmp_path):
    llm = ScriptedLLM(
        {
            "code": [code_response("V = 1"), code_response("V = 2")],
            "review": ['{"verdict": "approve", "findings": []}'] * 2,
        }
    )
    stages = build_stages(llm, CFG)
    by_name = {s.agent.name: s for s in stages}
    review_gate = StubGate(["rework", True], "revisión")
    stages = [
        Stage(by_name["code"].agent, [StubGate([True, True], "codigo")]),
        Stage(by_name["review"].agent, [review_gate], on_rework="code"),
    ]
    metrics = Pipeline(llm, tmp_path / "p", CFG, None, None, "scripted", stages).run("req")
    assert metrics.success and metrics.reworks == 1
    assert [(s.name, s.visit, s.status) for s in metrics.stages] == [
        ("code", 1, "ok"),
        ("review", 1, "rework"),
        ("code", 2, "ok"),
        ("review", 2, "ok"),
    ]
    assert "detalle del fallo #1" in llm.prompts_for("code")[1]
    assert (tmp_path / "p" / "app" / "__init__.py").read_text() == "V = 2\n"


def test_rework_is_bounded_by_max_rework_rounds(tmp_path):
    config = Config(max_rework_rounds=1)
    llm = ScriptedLLM(
        {"code": [code_response()] * 3, "review": ['{"verdict": "approve", "findings": []}'] * 3}
    )
    stages = build_stages(llm, config)
    by_name = {s.agent.name: s for s in stages}
    stages = [
        Stage(by_name["code"].agent, [StubGate([True, True, True], "codigo")]),
        Stage(by_name["review"].agent, [StubGate(["rework"] * 3, "revisión")], on_rework="code"),
    ]
    metrics = Pipeline(llm, tmp_path / "p", config, None, None, "scripted", stages).run("req")
    assert not metrics.success
    assert metrics.failed_stage == "review" and metrics.reworks == 1
    assert metrics.stages[-1].status == "failed"


class RejectOnce:
    def __init__(self):
        self.calls = []

    def review(self, stage, summary):
        self.calls.append((stage, summary))
        if len(self.calls) == 1:
            return ApprovalDecision(False, "usa nombres más claros")
        return ApprovalDecision(True)


def test_human_rejection_retries_with_comment_and_excludes_wait_from_machine_time(tmp_path):
    llm = ScriptedLLM({"code": [code_response("A = 1"), code_response("B = 2")]})
    approver = RejectOnce()
    metrics = one_stage_pipeline(tmp_path, llm, [StubGate([True, True])], approver).run("req")
    assert metrics.success
    assert len(approver.calls) == 2 and "- stub: ok" in approver.calls[0][1]
    assert "usa nombres más claros" in llm.prompts_for("code")[1]
    first = metrics.stages[0].attempts[0]
    assert not first.passed and "rechazado por revisión humana" in first.note
    summary = metrics.summary()
    assert summary["machine_time_s"] <= metrics.total_duration_s
    assert summary["approval_wait_s"] >= 0


def test_human_rejection_without_comment_uses_default_feedback(tmp_path):
    class RejectSilently:
        def __init__(self):
            self.n = 0

        def review(self, stage, summary):
            self.n += 1
            return ApprovalDecision(self.n > 1)

    llm = ScriptedLLM({"code": [code_response(), code_response()]})
    one_stage_pipeline(tmp_path, llm, [StubGate([True, True])], RejectSilently()).run("req")
    assert "rechazó la salida" in llm.prompts_for("code")[1]


def test_llm_error_aborts_run_with_error_message_and_saved_state(tmp_path):
    llm = ScriptedLLM({})  # no hay respuestas: el LLM falla
    logs = []
    metrics = one_stage_pipeline(tmp_path, llm, [StubGate([True])], log=logs.append).run("req")
    assert not metrics.success
    assert "sin respuesta guionada" in metrics.error
    assert metrics.failed_stage == "code"
    assert any("ERROR del LLM" in line for line in logs)


def test_llm_error_before_any_stage_leaves_no_failed_stage(tmp_path):
    pipeline = Pipeline(ScriptedLLM(), tmp_path / "p", CFG, stages=[])
    metrics = pipeline.run("req")
    assert metrics.success and metrics.stages == []


def test_default_pipeline_has_six_stages_and_review_reworks_code(tmp_path):
    stages = build_stages(ScriptedLLM(), CFG)
    assert [s.agent.name for s in stages] == [
        "requirements", "design", "code", "tests", "review", "delivery",
    ]  # fmt: skip
    assert {s.agent.name: s.on_rework for s in stages if s.on_rework} == {"review": "code"}


def test_scaffold_creates_base_files_without_overwriting_existing_ones(tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    (project / "pytest.ini").write_text("[pytest]\ntestpaths = custom\n")
    scaffold(project)
    scaffold(project)
    assert (project / "pytest.ini").read_text() == "[pytest]\ntestpaths = custom\n"
    assert ".coverage" in (project / ".gitignore").read_text()
    assert (project / "docs").is_dir()


def test_auto_approver_always_approves():
    assert AutoApprover().review("code", "resumen") == ApprovalDecision(True)


def test_interactive_approver_accepts_on_enter_and_collects_feedback_on_no():
    shown = []
    answers = iter(["", "n", "agrega validación"])
    approver = InteractiveApprover(input_fn=lambda prompt: next(answers), print_fn=shown.append)
    assert approver.review("code", "- lint: ok").approved
    decision = approver.review("tests", "- pruebas: ok")
    assert decision == ApprovalDecision(False, "agrega validación")
    assert any("Revisión humana: tests" in text for text in shown)
