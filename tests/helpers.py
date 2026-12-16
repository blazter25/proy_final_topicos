"""Utilidades compartidas por las pruebas: LLM guionado, gates de mentira y proyectos mínimos."""

from __future__ import annotations

from pathlib import Path

from agentforge.context import Config, PipelineContext
from agentforge.gates import Gate, GateContext, GateResult
from agentforge.llm import LLMError, LLMResponse


class ScriptedLLM:
    """LLM que responde con textos predefinidos por etapa y registra los prompts recibidos."""

    model = "scripted"

    def __init__(self, responses: dict[str, list[str]] | None = None) -> None:
        self.responses = {stage: list(items) for stage, items in (responses or {}).items()}
        self.prompts: list[tuple[str, str]] = []

    def complete(self, *, stage: str, system: str, prompt: str) -> LLMResponse:
        self.prompts.append((stage, prompt))
        queue = self.responses.get(stage)
        if not queue:
            raise LLMError(f"sin respuesta guionada para '{stage}'")
        return LLMResponse(
            text=queue.pop(0), input_tokens=10, output_tokens=20, latency_s=0.5, model="scripted"
        )

    def prompts_for(self, stage: str) -> list[str]:
        return [prompt for name, prompt in self.prompts if name == stage]


class StubGate(Gate):
    """Gate cuyo resultado se guiona: True = pasa, False = falla, "rework" = pide retrabajo."""

    def __init__(self, outcomes: list[bool | str], name: str = "stub") -> None:
        self.name = name
        self.outcomes = list(outcomes)
        self.calls = 0

    def check(self, gctx: GateContext) -> GateResult:
        self.calls += 1
        outcome = self.outcomes.pop(0) if self.outcomes else True
        if outcome is True:
            return GateResult(self.name, True, "ok", metrics={"issues": 0})
        return GateResult(
            self.name,
            False,
            "falló",
            f"detalle del fallo #{self.calls}",
            {"issues": 2},
            rework=outcome == "rework",
        )


def file_block(path: str, content: str) -> str:
    return f'<file path="{path}">\n{content}\n</file>'


def code_response(content: str = "VALUE = 1") -> str:
    return file_block("app/__init__.py", content)


def make_gate_ctx(
    workdir: Path,
    text: str = "",
    files: dict[str, str] | None = None,
    docs: dict[str, str] | None = None,
    config: Config | None = None,
) -> GateContext:
    pipeline = PipelineContext("req", workdir, docs=docs or {})
    return GateContext(pipeline, text, files or {}, config or Config())


GOOD_APP = '''"""Tiny app."""


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


def sub(a: int, b: int) -> int:
    """Subtract two numbers."""
    return a - b
'''

GOOD_TESTS = """from app.core import add, sub


def test_add():
    assert add(1, 2) == 3


def test_sub():
    assert sub(3, 1) == 2


def test_add_zero():
    assert add(0, 0) == 0


def test_sub_zero():
    assert sub(0, 0) == 0


def test_add_negative():
    assert add(-1, -1) == -2
"""


def make_project(root: Path, app: str = GOOD_APP, tests: str | None = GOOD_TESTS) -> Path:
    """Crea un proyecto mínimo con app/core.py y tests/test_core.py."""
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "app" / "__init__.py").write_text("", encoding="utf-8")
    (root / "app" / "core.py").write_text(app, encoding="utf-8")
    if tests is not None:
        (root / "tests").mkdir(exist_ok=True)
        (root / "tests" / "test_core.py").write_text(tests, encoding="utf-8")
    return root
