import pytest

from agentforge.agents import (
    AGENT_CLASSES,
    PROMPTS_DIR,
    AgentOutputError,
    CodeAgent,
    DeliveryAgent,
    DesignAgent,
    RequirementsAgent,
    ReviewAgent,
    TestAgent,
    render,
)
from agentforge.context import Config, PipelineContext
from tests.helpers import ScriptedLLM, code_response, file_block


def make_ctx(tmp_path, **docs):
    return PipelineContext("Quiero una API de tareas", tmp_path, docs=dict(docs))


def test_render_replaces_placeholders_and_leaves_json_braces_alone():
    text = render('Hola {{nombre}} {"clave": "valor"} {{otro}}', nombre="Ana")
    assert text == 'Hola Ana {"clave": "valor"} {{otro}}'


def test_every_agent_has_a_prompt_template_and_no_unresolved_placeholders(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "x.py").write_text("X = 1\n")
    ctx = make_ctx(tmp_path, requirements="REQ", design="DIS")
    ctx.gate_metrics["pruebas"] = {"tests_total": 7, "coverage": 91.5}
    for agent_class in AGENT_CLASSES:
        agent = agent_class(ScriptedLLM(), Config())
        prompt = agent.build_prompt(ctx)
        assert "{{" not in prompt, f"{agent.name} dejó placeholders sin resolver"
        assert "{{" not in agent.system_prompt()
        assert agent.role in agent.system_prompt()
    assert {p.stem for p in PROMPTS_DIR.glob("*.md")} == {a.name for a in (
        c(ScriptedLLM(), Config()) for c in AGENT_CLASSES)} | {"system"}  # fmt: skip


def test_build_prompt_appends_feedback_section(tmp_path):
    agent = CodeAgent(ScriptedLLM(), Config())
    ctx = make_ctx(tmp_path, requirements="REQ", design="DIS")
    plain = agent.build_prompt(ctx)
    with_feedback = agent.build_prompt(ctx, "[lint] app/x.py:1 F401")
    assert "Correcciones requeridas" not in plain
    assert "Correcciones requeridas" in with_feedback
    assert with_feedback.endswith("[lint] app/x.py:1 F401\n")


def test_requirements_agent_uses_requirement_and_story_minimum(tmp_path):
    prompt = RequirementsAgent(ScriptedLLM(), Config(min_user_stories=4)).build_prompt(
        make_ctx(tmp_path)
    )
    assert "Quiero una API de tareas" in prompt
    assert "Mínimo 4 historias" in prompt


def test_design_agent_receives_requirements_document(tmp_path):
    prompt = DesignAgent(ScriptedLLM(), Config()).build_prompt(
        make_ctx(tmp_path, requirements="HU-77")
    )
    assert "HU-77" in prompt


def test_code_agent_switches_to_correction_mode_when_code_exists(tmp_path):
    agent = CodeAgent(ScriptedLLM(), Config())
    ctx = make_ctx(tmp_path, requirements="REQ", design="DIS")
    assert "Implementa la aplicación completa" in agent.build_prompt(ctx)
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("VALOR = 1\n")
    prompt = agent.build_prompt(ctx)
    assert "SOLO los archivos que modifiques" in prompt
    assert 'path="app/main.py"' in prompt and "VALOR = 1" in prompt


def test_tests_agent_sees_code_and_existing_tests_and_coverage_target(tmp_path):
    for folder, name, body in (
        ("app", "main.py", "CODIGO = 1"),
        ("tests", "test_a.py", "PRUEBA = 1"),
    ):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / name).write_text(body + "\n")
    prompt = TestAgent(ScriptedLLM(), Config(min_coverage=85.0)).build_prompt(make_ctx(tmp_path))
    assert "CODIGO = 1" in prompt and "PRUEBA = 1" in prompt
    assert "85.0 %" in prompt


def test_review_agent_includes_quality_report(tmp_path):
    ctx = make_ctx(tmp_path, requirements="REQ", design="DIS")
    ctx.gate_metrics["pruebas"] = {"tests_total": 42, "coverage": 97.5}
    ctx.gate_metrics["seguridad"] = {"high": 0, "medium": 1, "low": 3}
    prompt = ReviewAgent(ScriptedLLM(), Config()).build_prompt(ctx)
    assert "Pruebas: 42 (todas pasan), cobertura 97.5 %" in prompt
    assert "medio 1, bajo 3" in prompt


def test_delivery_agent_asks_for_the_coverage_threshold_in_ci(tmp_path):
    prompt = DeliveryAgent(ScriptedLLM(), Config(min_coverage=90.0)).build_prompt(
        make_ctx(tmp_path)
    )
    assert "--cov-fail-under=90" in prompt


def test_files_agent_parses_validates_and_persists(tmp_path):
    llm = ScriptedLLM({"code": [code_response("VALOR = 1")]})
    agent = CodeAgent(llm, Config())
    ctx = make_ctx(tmp_path)
    result = agent.run(ctx)
    assert result.files == {"app/__init__.py": "VALOR = 1\n"}
    assert result.response.input_tokens == 10
    assert agent.persist(ctx, result) == ["app/__init__.py"]
    assert (tmp_path / "app" / "__init__.py").read_text() == "VALOR = 1\n"
    assert llm.prompts[0][0] == "code"


def test_files_agent_rejects_output_without_file_blocks(tmp_path):
    agent = CodeAgent(ScriptedLLM({"code": ["Aquí está tu código: print('hola')"]}), Config())
    with pytest.raises(AgentOutputError, match="ningún bloque"):
        agent.run(make_ctx(tmp_path))


@pytest.mark.parametrize("path", ["tests/x.py", "../x.py", "/tmp/x.py", "app/../../x.py"])
def test_files_agent_rejects_paths_outside_its_allowed_area(tmp_path, path):
    agent = CodeAgent(ScriptedLLM({"code": [file_block(path, "X = 1")]}), Config())
    with pytest.raises(AgentOutputError):
        agent.run(make_ctx(tmp_path))


def test_markdown_agent_strips_outer_fence_and_persists_document(tmp_path):
    llm = ScriptedLLM({"requirements": ["```markdown\n# Especificación\n```"]})
    agent = RequirementsAgent(llm, Config())
    ctx = make_ctx(tmp_path)
    result = agent.run(ctx)
    assert result.text == "# Especificación\n"
    assert agent.persist(ctx, result) == ["docs/requirements.md"]
    assert ctx.docs["requirements"] == "# Especificación\n"
    assert (tmp_path / "docs" / "requirements.md").read_text() == "# Especificación\n"


def test_json_agent_persists_review_as_json_document(tmp_path):
    agent = ReviewAgent(
        ScriptedLLM({"review": ['{"verdict": "approve", "findings": []}']}), Config()
    )
    ctx = make_ctx(tmp_path)
    result = agent.run(ctx)
    assert agent.persist(ctx, result) == ["docs/review.json"]
    assert (tmp_path / "docs" / "review.json").exists()


def test_non_file_agents_reject_blank_output(tmp_path):
    agent = DesignAgent(ScriptedLLM({"design": ["   \n"]}), Config())
    with pytest.raises(AgentOutputError, match="vacía"):
        agent.run(make_ctx(tmp_path))
