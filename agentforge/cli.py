"""Línea de comandos: ``agentforge run | demo | check | report``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from agentforge import __version__
from agentforge.context import Config, PipelineContext
from agentforge.gates import GateContext, LintGate, SecurityGate, TestsGate
from agentforge.llm import AnthropicClient, LLMClient, LLMError, ReplayClient
from agentforge.metrics import load_metrics, render_report
from agentforge.orchestrator import AutoApprover, InteractiveApprover, Pipeline

DEMO_DIR = Path(__file__).parent / "demo"


def _add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--out", type=Path, help="carpeta de la corrida (por defecto runs/<fecha>)")
    parser.add_argument("--approve", choices=("auto", "interactive"), default="auto")
    parser.add_argument("--min-coverage", type=float, default=80.0)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--max-rework", type=int, default=2)
    parser.add_argument("--model", help="modelo de Anthropic (por defecto AGENTFORGE_MODEL)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentforge",
        description="Pipeline de agentes de IA para todo el ciclo de desarrollo de software.",
    )
    parser.add_argument("--version", action="version", version=f"agentforge {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="ejecuta el pipeline completo para un requerimiento")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--requirement", type=Path, help="archivo de texto con el requerimiento")
    source.add_argument("--text", help="requerimiento como texto")
    run.add_argument("--provider", choices=("anthropic", "replay"), default="anthropic")
    run.add_argument("--cassette", type=Path, help="carpeta del cassette (solo replay)")
    _add_run_options(run)

    demo = sub.add_parser("demo", help="corre la demo offline (replay) con la Task API")
    _add_run_options(demo)

    check = sub.add_parser("check", help="aplica lint, seguridad y pruebas a cualquier proyecto")
    check.add_argument("project", type=Path)
    check.add_argument("--min-coverage", type=float, default=80.0)

    report = sub.add_parser("report", help="genera el informe de una corrida")
    report.add_argument("run_dir", type=Path)
    report.add_argument("--baseline", type=Path, help="JSON con la línea base manual")
    report.add_argument("--output", type=Path, help="archivo de salida (por defecto, stdout)")
    return parser


def _make_logger(log_path: Path | None) -> Callable[[str], None]:
    def log(message: str) -> None:
        line = f"[{datetime.now():%H:%M:%S}] {message}"
        print(line, flush=True)
        if log_path is not None:
            with log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

    return log


def _make_llm(args: argparse.Namespace, config: Config) -> tuple[LLMClient, str]:
    provider = "replay" if args.command == "demo" else args.provider
    if provider == "replay":
        cassette = getattr(args, "cassette", None) or DEMO_DIR / "cassette"
        return ReplayClient(cassette), "replay"
    return AnthropicClient(model=args.model, max_tokens=config.max_tokens), "anthropic"


def cmd_run(args: argparse.Namespace) -> int:
    config = Config(
        min_coverage=args.min_coverage,
        max_attempts=args.max_attempts,
        max_rework_rounds=args.max_rework,
    )
    if args.command == "demo":
        requirement = (DEMO_DIR / "requirement.txt").read_text(encoding="utf-8")
    elif args.requirement:
        requirement = args.requirement.read_text(encoding="utf-8")
    else:
        requirement = args.text
    out = args.out or Path("runs") / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    try:
        llm, provider = _make_llm(args, config)
    except LLMError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    approver = InteractiveApprover() if args.approve == "interactive" else AutoApprover()
    log = _make_logger(out / "run.log")
    pipeline = Pipeline(llm, out / "project", config, approver, log, provider)
    metrics = pipeline.run(requirement, run_id=out.name)
    metrics.save(out / "metrics.json")
    (out / "REPORT.md").write_text(render_report(metrics.to_dict()), encoding="utf-8")
    summary = metrics.summary()
    log(
        f"{'✅ Éxito' if metrics.success else '❌ Falló'} en {metrics.total_duration_s}s — "
        f"{summary['llm_calls']} llamadas LLM, {summary['defects_caught']} defectos detectados "
        f"por los gates, {metrics.reworks} retrabajo(s). Resultado en {out}"
    )
    if metrics.error:
        return 2
    return 0 if metrics.success else 1


def cmd_check(args: argparse.Namespace) -> int:
    """Corre los gates de código sobre un proyecto existente (p. ej., la versión manual)."""
    project = args.project.resolve()
    if not project.is_dir():
        print(f"Error: {project} no es una carpeta", file=sys.stderr)
        return 2
    config = Config(min_coverage=args.min_coverage)
    gctx = GateContext(PipelineContext("", project), "", {}, config)
    lint = LintGate(("app", "tests")).run(gctx)
    security = SecurityGate(("app",)).run(gctx)
    tests = TestsGate().run(gctx)
    result = {
        "coverage": tests.metrics.get("coverage"),
        "tests_total": tests.metrics.get("tests_total"),
        "lint_issues": lint.metrics.get("issues"),
        "security_issues": security.metrics.get("issues"),
    }
    print(json.dumps(result, indent=2))
    for gate in (lint, security, tests):
        print(f"{'✔' if gate.passed else '✖'} {gate.name}: {gate.summary}", file=sys.stderr)
    return 0 if all(g.passed for g in (lint, security, tests)) else 1


def cmd_report(args: argparse.Namespace) -> int:
    metrics_path = args.run_dir / "metrics.json"
    if not metrics_path.is_file():
        print(f"Error: no existe {metrics_path}", file=sys.stderr)
        return 2
    baseline = None
    if args.baseline:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    text = render_report(load_metrics(metrics_path), baseline)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"Informe escrito en {args.output}")
    else:
        print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command in ("run", "demo"):
        return cmd_run(args)
    if args.command == "check":
        return cmd_check(args)
    return cmd_report(args)


if __name__ == "__main__":
    sys.exit(main())
