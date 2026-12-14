"""Servidor MCP de AgentForge (transporte stdio).

Expone los quality gates y la demo como herramientas del Model Context Protocol, de modo que
cualquier cliente MCP (Claude Desktop, Claude Code, otro agente) pueda verificar un proyecto
o recorrer la demo sin conocer la CLI.

Seguridad: toda ruta que reciba una herramienta debe quedar **dentro de una carpeta raíz**
(``AGENTFORGE_MCP_ROOT``, por defecto la carpeta desde la que se lanza el servidor). Las
herramientas no aceptan rutas absolutas ni ``..`` hacia fuera de esa raíz. Ojo: ``check_project``
ejecuta las pruebas del proyecto indicado, es decir, código; úsalo solo con proyectos de confianza.
No hay ninguna herramienta que llame a la API de un LLM: no gasta tokens ni usa claves.
"""

from __future__ import annotations

import os
from pathlib import Path

from agentforge import api

ROOT_ENV = "AGENTFORGE_MCP_ROOT"
MAX_REPORT_BYTES = 200_000


class ToolError(ValueError):
    """Entrada inválida de una herramienta; el cliente MCP la recibe como error."""


def resolve_inside(root: Path, value: str) -> Path:
    """Resuelve ``value`` relativo a ``root`` y exige que el resultado quede dentro de ``root``."""
    root = root.resolve()
    candidate = (root / value).resolve()
    if not candidate.is_relative_to(root):
        raise ToolError("La ruta queda fuera de la carpeta raíz permitida.")
    return candidate


def tool_check_project(root: Path, project_path: str, min_coverage: float) -> dict:
    if not 0 <= min_coverage <= 100:
        raise ToolError("min_coverage debe estar entre 0 y 100.")
    project = resolve_inside(root, project_path)
    if not project.is_dir():
        raise ToolError("project_path no es una carpeta existente.")
    return api.check_project(project, min_coverage)


def tool_run_demo(root: Path, out_dir: str) -> dict:
    out = resolve_inside(root, out_dir)
    if out == root.resolve():
        raise ToolError("out_dir debe ser una subcarpeta, no la raíz.")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ToolError("out_dir ya existe y no está vacía; elige otra carpeta.")
    metrics = api.run_demo(out)
    summary = metrics.summary()
    return {
        "success": metrics.success,
        "provider": metrics.provider,
        "run_dir": str(out.relative_to(root.resolve())),
        "llm_calls": summary["llm_calls"],
        "gate_evaluations": summary["gate_evaluations"],
        "gate_failures": summary["gate_failures"],
        "defects_caught": summary["defects_caught"],
        "reworks": metrics.reworks,
    }


def tool_get_report(root: Path, run_dir: str) -> str:
    report = resolve_inside(root, run_dir) / "REPORT.md"
    if not report.is_file():
        raise ToolError("No existe REPORT.md en esa carpeta de corrida.")
    if report.stat().st_size > MAX_REPORT_BYTES:
        raise ToolError("REPORT.md es demasiado grande para devolverlo.")
    return report.read_text(encoding="utf-8")


def build_server(root: Path | None = None):
    """Construye el servidor FastMCP con las cuatro herramientas de AgentForge."""
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - solo sin el extra instalado
        raise RuntimeError("Falta el paquete 'mcp': pip install 'agentforge[mcp]'") from exc

    base = Path(root if root is not None else os.environ.get(ROOT_ENV, ".")).resolve()
    server = FastMCP("agentforge")

    @server.tool()
    def list_gates() -> list[dict]:
        """Lista las 6 etapas del pipeline y los quality gates que debe superar cada una."""
        return api.describe_stages()

    @server.tool()
    def check_project(project_path: str, min_coverage: float = 80.0) -> dict:
        """Aplica lint (ruff), seguridad (bandit) y pruebas con cobertura a un proyecto.

        ``project_path`` es relativo a la carpeta raíz del servidor y debe tener ``app/`` y
        ``tests/``. Ejecuta las pruebas del proyecto: úsalo solo con código de confianza.
        """
        return tool_check_project(base, project_path, min_coverage)

    @server.tool()
    def run_demo(out_dir: str) -> dict:
        """Corre la demo offline (Task API, respuestas pregrabadas) en una carpeta nueva."""
        return tool_run_demo(base, out_dir)

    @server.tool()
    def get_report(run_dir: str) -> str:
        """Devuelve el REPORT.md (métricas, defectos y bucles de corrección) de una corrida."""
        return tool_get_report(base, run_dir)

    return server


def main() -> None:
    """Punto de entrada ``agentforge-mcp``: sirve por stdio hasta que el cliente se desconecta."""
    build_server().run()


if __name__ == "__main__":  # pragma: no cover
    main()
