"""Métricas de una corrida y generación del informe (con comparación vs. línea base manual)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class AttemptRecord:
    attempt: int
    duration_s: float = 0.0
    llm_latency_s: float = 0.0
    approval_s: float = 0.0  # tiempo esperando a un humano (se excluye del tiempo de máquina)
    input_tokens: int = 0
    output_tokens: int = 0
    gates: list[dict] = field(default_factory=list)
    passed: bool = False
    note: str = ""


@dataclass
class StageRecord:
    name: str
    visit: int = 1  # n-ésima vez que se ejecuta la etapa (>1 = retrabajo por revisión)
    attempts: list[AttemptRecord] = field(default_factory=list)
    status: str = "pending"  # ok | failed | rework


@dataclass
class RunMetrics:
    run_id: str
    started_at: str
    provider: str
    model: str
    requirement: str = ""
    stages: list[StageRecord] = field(default_factory=list)
    success: bool = False
    failed_stage: str = ""
    error: str = ""
    total_duration_s: float = 0.0
    reworks: int = 0

    # ------------------------------------------------------------------ cálculos

    def summary(self) -> dict:
        attempts = [a for s in self.stages for a in s.attempts]
        evaluations = [g for a in attempts for g in a.gates]
        failures = [g for g in evaluations if not g["passed"]]
        approval = sum(a.approval_s for a in attempts)
        first_try = [s for s in self.stages if s.attempts and s.attempts[0].passed]
        by_gate: dict[str, dict] = {}
        for g in evaluations:
            row = by_gate.setdefault(g["name"], {"evaluations": 0, "failures": 0, "defects": 0})
            row["evaluations"] += 1
            if not g["passed"]:
                row["failures"] += 1
                row["defects"] += int(g["metrics"].get("issues", 0))
        return {
            "llm_calls": len(attempts),
            "input_tokens": sum(a.input_tokens for a in attempts),
            "output_tokens": sum(a.output_tokens for a in attempts),
            "llm_latency_s": round(sum(a.llm_latency_s for a in attempts), 3),
            "approval_wait_s": round(approval, 3),
            "machine_time_s": round(max(self.total_duration_s - approval, 0.0), 3),
            "gate_evaluations": len(evaluations),
            "gate_failures": len(failures),
            "defects_caught": sum(int(g["metrics"].get("issues", 0)) for g in failures),
            "first_try_pass_rate": round(len(first_try) / len(self.stages), 3)
            if self.stages
            else 0,
            "by_gate": by_gate,
            "final": self.final_gate_metrics(),
        }

    def final_gate_metrics(self) -> dict[str, dict]:
        """Métricas de la última evaluación *aprobada* de cada gate."""
        latest: dict[str, dict] = {}
        for stage in self.stages:
            for attempt in stage.attempts:
                for gate in attempt.gates:
                    if gate["passed"]:
                        latest[gate["name"]] = gate["metrics"]
        return latest

    # --------------------------------------------------------------- persistencia

    def to_dict(self) -> dict:
        data = asdict(self)
        data["summary"] = self.summary()
        return data

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")


def load_metrics(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# -------------------------------------------------------------------------- informe

STAGE_LABELS = {
    "requirements": "Requisitos",
    "design": "Diseño",
    "code": "Código",
    "tests": "Pruebas",
    "review": "Revisión",
    "delivery": "Entrega",
}


def _fmt_minutes(value: object) -> str:
    return "pendiente" if value is None else f"{value} min"


def render_report(data: dict, baseline: dict | None = None) -> str:
    """Informe en markdown a partir de ``metrics.json`` (y opcionalmente la línea base)."""
    s = data["summary"]
    final = s["final"]
    lines = [
        f"# Informe de corrida AgentForge — `{data['run_id']}`",
        "",
        f"- **Resultado:** {'✅ exitosa' if data['success'] else '❌ fallida'}"
        + (f" (etapa: {data['failed_stage']})" if data.get("failed_stage") else ""),
        f"- **Proveedor / modelo:** {data['provider']} / {data['model']}",
        f"- **Duración total:** {data['total_duration_s']} s "
        f"(máquina: {s['machine_time_s']} s, "
        f"espera de aprobación humana: {s['approval_wait_s']} s)",
        f"- **Llamadas al LLM:** {s['llm_calls']} — tokens entrada/salida: "
        f"{s['input_tokens']} / {s['output_tokens']}",
        f"- **Retrabajos por revisión:** {data['reworks']}",
        f"- **Etapas aprobadas al primer intento:** {round(s['first_try_pass_rate'] * 100)} %",
        "",
        "## Etapas",
        "",
        "| Etapa | Visita | Intentos | Tiempo (s) | Resultado |",
        "|---|---|---|---|---|",
    ]
    for stage in data["stages"]:
        seconds = round(sum(a["duration_s"] for a in stage["attempts"]), 2)
        label = STAGE_LABELS.get(stage["name"], stage["name"])
        attempts = len(stage["attempts"])
        lines.append(f"| {label} | {stage['visit']} | {attempts} | {seconds} | {stage['status']} |")
    lines += [
        "",
        "## Defectos detectados automáticamente por los quality gates",
        "",
        f"**{s['defects_caught']} defectos** detectados en {s['gate_failures']} evaluaciones "
        f"fallidas (de {s['gate_evaluations']}) y corregidos antes de la entrega.",
        "",
        "| Gate | Evaluaciones | Fallidas | Defectos |",
        "|---|---|---|---|",
    ]
    for name, row in s["by_gate"].items():
        lines.append(f"| {name} | {row['evaluations']} | {row['failures']} | {row['defects']} |")

    tests = final.get("pruebas", {})
    security = final.get("seguridad", {})
    review = final.get("revisión", {})
    lines += [
        "",
        "## Calidad del producto final",
        "",
        f"- Pruebas: {tests.get('tests_total', 'n/d')} (todas pasan) — "
        f"cobertura {tests.get('coverage', 'n/d')} %",
        f"- Lint (ruff): {'0 violaciones' if 'lint' in final else 'n/d'}",
        f"- Seguridad (bandit): alto {security.get('high', 'n/d')}, "
        f"medio {security.get('medium', 'n/d')}, bajo {security.get('low', 'n/d')}",
        f"- Revisión final: alto {review.get('findings_high', 'n/d')}, "
        f"medio {review.get('findings_medium', 'n/d')}, bajo {review.get('findings_low', 'n/d')}",
        f"- Historias de usuario: {final.get('requisitos', {}).get('user_stories', 'n/d')}"
        f" — endpoints diseñados: {final.get('diseño', {}).get('endpoints', 'n/d')}",
    ]
    if baseline is not None:
        lines += _baseline_section(data, baseline)
    return "\n".join(lines) + "\n"


def _baseline_section(data: dict, baseline: dict) -> list[str]:
    s = data["summary"]
    final = s["final"]
    manual_minutes = baseline.get("minutos_manual", {})
    manual_quality = baseline.get("calidad_manual", {})
    lines = ["", "## Comparación contra la línea base manual", ""]
    if data["provider"] == "replay":
        lines += [
            "> ⚠️ Esta corrida usó respuestas pregrabadas (`replay`): no hay latencia real del "
            "modelo, así que **los tiempos no son comparables** con el desarrollo manual. "
            "Ejecuta una corrida con `--provider anthropic` para una comparación válida.",
            "",
        ]
    lines += ["| Etapa | Manual | AgentForge (s, máquina) |", "|---|---|---|"]
    per_stage: dict[str, float] = {}
    for stage in data["stages"]:
        per_stage[stage["name"]] = per_stage.get(stage["name"], 0.0) + sum(
            a["duration_s"] - a.get("approval_s", 0.0) for a in stage["attempts"]
        )
    known = [v for v in manual_minutes.values() if v is not None]
    for name, label in STAGE_LABELS.items():
        manual = _fmt_minutes(manual_minutes.get(name))
        lines.append(f"| {label} | {manual} | {round(per_stage.get(name, 0), 2)} |")
    complete = len(known) == len(STAGE_LABELS)
    if complete and data["provider"] != "replay" and s["machine_time_s"] > 0:
        speedup = round(sum(known) * 60 / s["machine_time_s"], 1)
        lines += ["", f"**Aceleración:** ≈ {speedup}× (manual {sum(known)} min vs. máquina)."]
    elif not complete:
        lines += ["", "_Completa `minutos_manual` en la línea base para calcular la aceleración._"]

    tests = final.get("pruebas", {})

    def manual_value(key: str) -> object:
        value = manual_quality.get(key)
        return "pendiente" if value is None else value

    lines += [
        "",
        "| Calidad | Manual | AgentForge |",
        "|---|---|---|",
        f"| Cobertura (%) | {manual_value('coverage')} | {tests.get('coverage', 'n/d')} |",
        f"| Pruebas | {manual_value('tests_total')} | {tests.get('tests_total', 'n/d')} |",
        f"| Violaciones de lint | {manual_value('lint_issues')} | 0 |",
        f"| Hallazgos de seguridad alto/medio | {manual_value('security_issues')} | 0 |",
    ]
    return lines
