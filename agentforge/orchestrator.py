"""Orquestador: ejecuta las etapas, aplica los quality gates y gestiona los bucles de corrección.

Tres mecanismos para lograr calidad sin intervención manual:

1. **Reintento por gate**: si un gate falla, el agente recibe el diagnóstico concreto
   (salida de ruff, líneas sin cubrir, hallazgos de bandit...) y vuelve a intentarlo.
2. **Retrabajo por revisión**: si el revisor pide cambios, el pipeline vuelve a la etapa de
   código con los hallazgos y vuelve a recorrer pruebas y revisión.
3. **Aprobación humana** (opcional): un humano puede aceptar o rechazar con comentarios
   cada etapa antes de continuar.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from agentforge.agents import AGENT_CLASSES, Agent, AgentOutputError
from agentforge.context import Config, PipelineContext
from agentforge.gates import Gate, GateContext, GateResult, gates_for
from agentforge.llm import LLMClient, LLMError
from agentforge.metrics import AttemptRecord, RunMetrics, StageRecord

GITIGNORE = "__pycache__/\n*.pyc\n.coverage\n.pytest_cache/\n.ruff_cache/\n.venv/\n.env\n"
PYTEST_INI = "[pytest]\ntestpaths = tests\n"


# ------------------------------------------------------------------------- aprobación


@dataclass
class ApprovalDecision:
    approved: bool
    feedback: str = ""


class Approver(Protocol):
    def review(self, stage: str, summary: str) -> ApprovalDecision: ...


class AutoApprover:
    """Aprueba todo automáticamente (modo por defecto, para CI y demos)."""

    def review(self, stage: str, summary: str) -> ApprovalDecision:
        return ApprovalDecision(True)


class InteractiveApprover:
    """Pregunta a una persona en la terminal si aprueba la etapa o pide cambios."""

    def __init__(
        self,
        input_fn: Callable[[str], str] = input,
        print_fn: Callable[[str], None] = print,
    ) -> None:
        self._input = input_fn
        self._print = print_fn

    def review(self, stage: str, summary: str) -> ApprovalDecision:
        self._print(f"\n--- Revisión humana: {stage} ---\n{summary}")
        answer = self._input("¿Aprobar? [Enter = sí / n = pedir cambios]: ").strip().lower()
        if answer in ("", "s", "si", "sí", "y", "yes"):
            return ApprovalDecision(True)
        comment = self._input("Indica qué debe cambiar el agente: ").strip()
        return ApprovalDecision(False, comment)


# --------------------------------------------------------------------------- etapas


@dataclass
class Stage:
    agent: Agent
    gates: list[Gate]
    max_attempts: int | None = None
    on_rework: str | None = None  # etapa a la que se vuelve si el gate pide retrabajo


@dataclass
class StageOutcome:
    ok: bool
    rework: bool = False
    feedback: str = ""


def build_stages(llm: LLMClient, config: Config) -> list[Stage]:
    stages = []
    for agent_class in AGENT_CLASSES:
        agent = agent_class(llm, config)
        rework = "code" if agent.name == "review" else None
        stages.append(Stage(agent, gates_for(agent.name), on_rework=rework))
    return stages


def scaffold(workdir: Path) -> None:
    """Archivos base deterministas del proyecto generado (no los escribe ningún LLM)."""
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "docs").mkdir(exist_ok=True)
    for name, content in ((".gitignore", GITIGNORE), ("pytest.ini", PYTEST_INI)):
        path = workdir / name
        if not path.exists():
            path.write_text(content, encoding="utf-8")


# ------------------------------------------------------------------------ pipeline


class Pipeline:
    def __init__(
        self,
        llm: LLMClient,
        workdir: Path,
        config: Config | None = None,
        approver: Approver | None = None,
        log: Callable[[str], None] | None = None,
        provider: str = "custom",
        stages: list[Stage] | None = None,
    ) -> None:
        self.llm = llm
        self.workdir = Path(workdir)
        self.config = config or Config()
        self.approver = approver or AutoApprover()
        self.log = log or (lambda message: None)
        self.provider = provider
        self.stages = stages if stages is not None else build_stages(llm, self.config)

    def run(self, requirement: str, run_id: str | None = None) -> RunMetrics:
        metrics = RunMetrics(
            run_id=run_id or datetime.now().strftime("%Y%m%d-%H%M%S"),
            started_at=datetime.now().astimezone().isoformat(timespec="seconds"),
            provider=self.provider,
            model=getattr(self.llm, "model", ""),
            requirement=requirement.strip()[:500],
        )
        ctx = PipelineContext(requirement=requirement, workdir=self.workdir)
        scaffold(self.workdir)
        started = time.perf_counter()
        try:
            metrics.success = self._loop(ctx, metrics)
        except LLMError as exc:
            metrics.success = False
            metrics.error = str(exc)
            if metrics.stages:
                metrics.failed_stage = metrics.stages[-1].name
                metrics.stages[-1].status = "failed"
            self.log(f"ERROR del LLM: {exc}")
        metrics.total_duration_s = round(time.perf_counter() - started, 3)
        return metrics

    def _loop(self, ctx: PipelineContext, metrics: RunMetrics) -> bool:
        names = [stage.agent.name for stage in self.stages]
        visits: dict[str, int] = {}
        rework_rounds = 0
        feedback: str | None = None
        index = 0
        while index < len(self.stages):
            stage = self.stages[index]
            name = stage.agent.name
            visits[name] = visits.get(name, 0) + 1
            self.log(f"▶ Etapa {name} (visita {visits[name]})")
            outcome = self._run_stage(stage, ctx, metrics, visits[name], feedback)
            if outcome.ok:
                index += 1
                feedback = None
                continue
            can_rework = (
                outcome.rework
                and stage.on_rework in names
                and rework_rounds < self.config.max_rework_rounds
            )
            if can_rework:
                rework_rounds += 1
                metrics.reworks = rework_rounds
                feedback = outcome.feedback
                index = names.index(stage.on_rework)
                self.log(
                    f"↩ Retrabajo #{rework_rounds}: vuelvo a '{stage.on_rework}' con el feedback"
                )
                continue
            metrics.stages[-1].status = "failed"
            metrics.failed_stage = name
            self.log(f"✖ La etapa {name} no superó los controles")
            return False
        return True

    def _run_stage(
        self,
        stage: Stage,
        ctx: PipelineContext,
        metrics: RunMetrics,
        visit: int,
        feedback: str | None,
    ) -> StageOutcome:
        record = StageRecord(name=stage.agent.name, visit=visit)
        metrics.stages.append(record)
        limit = stage.max_attempts or self.config.max_attempts
        last_feedback = feedback or ""
        for number in range(1, limit + 1):
            started = time.perf_counter()
            attempt = AttemptRecord(attempt=number)
            record.attempts.append(attempt)
            results: list[GateResult] = []
            try:
                result = stage.agent.run(ctx, feedback)
            except AgentOutputError as exc:
                results.append(
                    GateResult("formato_salida", False, str(exc), str(exc), {"issues": 1})
                )
            else:
                response = result.response
                attempt.llm_latency_s = response.latency_s
                attempt.input_tokens = response.input_tokens
                attempt.output_tokens = response.output_tokens
                stage.agent.persist(ctx, result)
                for gate in stage.gates:
                    outcome = gate.run(GateContext(ctx, result.text, result.files, self.config))
                    results.append(outcome)
                    ctx.gate_metrics[outcome.name] = outcome.metrics
                    self.log(
                        f"   {'✔' if outcome.passed else '✖'} {outcome.name}: {outcome.summary}"
                    )
                    if not outcome.passed:
                        break
            attempt.gates = [r.to_dict() for r in results]
            failed = [r for r in results if not r.passed]
            if failed:
                last_feedback = "\n\n".join(f"[{r.name}] {r.summary}\n{r.details}" for r in failed)
                attempt.duration_s = round(time.perf_counter() - started, 3)
                if any(r.rework for r in failed):
                    record.status = "rework"
                    return StageOutcome(False, True, last_feedback)
                feedback = last_feedback
                self.log(f"   ↻ Reintento {number}/{limit} con feedback de los gates")
                continue

            summary = "\n".join(f"- {r.name}: {r.summary}" for r in results)
            waited = time.perf_counter()
            decision = self.approver.review(stage.agent.name, summary)
            attempt.approval_s = round(time.perf_counter() - waited, 3)
            attempt.duration_s = round(time.perf_counter() - started, 3)
            if decision.approved:
                attempt.passed = True
                record.status = "ok"
                return StageOutcome(True)
            attempt.note = f"rechazado por revisión humana: {decision.feedback}"
            feedback = decision.feedback or "La persona que revisa rechazó la salida."
            last_feedback = feedback
            self.log(f"   ↻ Rechazo humano; reintento {number}/{limit}")
        record.status = "failed"
        return StageOutcome(False, False, last_feedback)
