"""API programática de AgentForge: lo que comparten la CLI y el servidor MCP.

Funciones sin ``argparse`` ni ``print``: reciben rutas y objetos, devuelven datos simples.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from agentforge.agents import AGENT_CLASSES
from agentforge.context import Config, PipelineContext
from agentforge.gates import GateContext, LintGate, SecurityGate, TestsGate, gates_for
from agentforge.llm import LLMClient, ReplayClient
from agentforge.metrics import RunMetrics, render_report
from agentforge.orchestrator import Approver, Pipeline

DEMO_DIR = Path(__file__).parent / "demo"


def describe_stages() -> list[dict]:
    """Etapas del pipeline, en orden, con los quality gates que debe superar cada una."""
    return [
        {"stage": agent_class.name, "gates": [gate.name for gate in gates_for(agent_class.name)]}
        for agent_class in AGENT_CLASSES
    ]


def check_project(project: Path, min_coverage: float = 80.0) -> dict:
    """Aplica lint, seguridad y pruebas a un proyecto existente.

    Devuelve las cuatro métricas de calidad, el veredicto global y el detalle por gate.
    """
    config = Config(min_coverage=min_coverage)
    gctx = GateContext(PipelineContext("", Path(project).resolve()), "", {}, config)
    lint = LintGate(("app", "tests")).run(gctx)
    security = SecurityGate(("app",)).run(gctx)
    tests = TestsGate().run(gctx)
    gates = (lint, security, tests)
    return {
        "coverage": tests.metrics.get("coverage"),
        "tests_total": tests.metrics.get("tests_total"),
        "lint_issues": lint.metrics.get("issues"),
        "security_issues": security.metrics.get("issues"),
        "passed": all(gate.passed for gate in gates),
        "gates": [{"name": g.name, "passed": g.passed, "summary": g.summary} for g in gates],
    }


def run_pipeline(
    requirement: str,
    out: Path,
    llm: LLMClient,
    provider: str,
    config: Config,
    approver: Approver | None = None,
    log: Callable[[str], None] | None = None,
) -> RunMetrics:
    """Ejecuta el pipeline completo y guarda ``metrics.json`` y ``REPORT.md`` en ``out``."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pipeline = Pipeline(llm, out / "project", config, approver, log, provider)
    metrics = pipeline.run(requirement, run_id=out.name)
    metrics.save(out / "metrics.json")
    (out / "REPORT.md").write_text(render_report(metrics.to_dict()), encoding="utf-8")
    return metrics


def run_demo(
    out: Path,
    config: Config | None = None,
    log: Callable[[str], None] | None = None,
) -> RunMetrics:
    """Corre la demo offline: la Task API con respuestas pregrabadas (sin red ni API key)."""
    requirement = (DEMO_DIR / "requirement.txt").read_text(encoding="utf-8")
    llm = ReplayClient(DEMO_DIR / "cassette")
    return run_pipeline(requirement, out, llm, "replay", config or Config(), log=log)
