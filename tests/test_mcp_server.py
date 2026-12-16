"""Pruebas del servidor MCP: lógica de las herramientas y protocolo MCP en memoria."""

from __future__ import annotations

import json

import anyio
import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from agentforge import mcp_server
from agentforge.mcp_server import ToolError, build_server, resolve_inside
from tests.helpers import make_project

# ----------------------------------------------------------------- rutas y raíz permitida


def test_resolve_inside_accepts_subfolders(tmp_path):
    (tmp_path / "a").mkdir()
    assert resolve_inside(tmp_path, "a") == (tmp_path / "a").resolve()


@pytest.mark.parametrize("value", ["..", "../otra", "/etc", "a/../../fuera"])
def test_resolve_inside_rejects_paths_that_escape_the_root(tmp_path, value):
    with pytest.raises(ToolError, match="fuera de la carpeta raíz"):
        resolve_inside(tmp_path, value)


def test_resolve_inside_rejects_symlinks_that_point_outside(tmp_path):
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ToolError, match="fuera de la carpeta raíz"):
        resolve_inside(root, "link")


# ----------------------------------------------------------------- lógica de herramientas


def test_tool_check_project_validates_inputs(tmp_path):
    with pytest.raises(ToolError, match="min_coverage"):
        mcp_server.tool_check_project(tmp_path, ".", 120.0)
    with pytest.raises(ToolError, match="no es una carpeta"):
        mcp_server.tool_check_project(tmp_path, "no-existe", 80.0)


def test_tool_check_project_runs_the_gates(tmp_path):
    make_project(tmp_path / "proyecto")
    result = mcp_server.tool_check_project(tmp_path, "proyecto", 80.0)
    assert result["passed"] is True


def test_tool_run_demo_refuses_the_root_and_non_empty_folders(tmp_path):
    with pytest.raises(ToolError, match="subcarpeta"):
        mcp_server.tool_run_demo(tmp_path, ".")
    busy = tmp_path / "ocupada"
    busy.mkdir()
    (busy / "x.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ToolError, match="no está vacía"):
        mcp_server.tool_run_demo(tmp_path, "ocupada")


def test_tool_get_report_errors_when_missing_or_oversized(tmp_path, monkeypatch):
    with pytest.raises(ToolError, match="No existe REPORT.md"):
        mcp_server.tool_get_report(tmp_path, "nada")
    (tmp_path / "run").mkdir()
    (tmp_path / "run" / "REPORT.md").write_text("# informe", encoding="utf-8")
    assert mcp_server.tool_get_report(tmp_path, "run") == "# informe"
    monkeypatch.setattr(mcp_server, "MAX_REPORT_BYTES", 3)
    with pytest.raises(ToolError, match="demasiado grande"):
        mcp_server.tool_get_report(tmp_path, "run")


# ----------------------------------------------------------------- protocolo MCP (en memoria)


def _payload(result) -> object:
    """Extrae el contenido útil de la respuesta de una herramienta."""
    structured = getattr(result, "structuredContent", None)
    if structured:
        return structured.get("result", structured)
    return json.loads(result.content[0].text)


async def _call(server, name: str, arguments: dict):
    async with create_connected_server_and_client_session(server._mcp_server) as client:
        return await client.call_tool(name, arguments)


def call(server, name: str, arguments: dict | None = None):
    return anyio.run(_call, server, name, arguments or {})


def test_server_exposes_the_four_tools(tmp_path):
    server = build_server(tmp_path)

    async def list_tools():
        async with create_connected_server_and_client_session(server._mcp_server) as client:
            return await client.list_tools()

    names = {tool.name for tool in anyio.run(list_tools).tools}
    assert names == {"list_gates", "check_project", "run_demo", "get_report"}


def test_list_gates_over_the_protocol(tmp_path):
    result = call(build_server(tmp_path), "list_gates")
    assert not result.isError
    stages = _payload(result)
    assert [s["stage"] for s in stages][:3] == ["requirements", "design", "code"]


def test_path_escape_is_returned_as_a_tool_error(tmp_path):
    result = call(build_server(tmp_path), "check_project", {"project_path": "../.."})
    assert result.isError
    assert "fuera de la carpeta raíz" in result.content[0].text


def test_demo_then_report_over_the_protocol(tmp_path):
    server = build_server(tmp_path)
    demo = call(server, "run_demo", {"out_dir": "corrida"})
    assert not demo.isError
    summary = _payload(demo)
    assert summary["success"] is True and summary["defects_caught"] == 5
    assert summary["run_dir"] == "corrida"

    report = call(server, "get_report", {"run_dir": "corrida"})
    assert not report.isError
    assert "defectos" in report.content[0].text.lower()

    checked = call(server, "check_project", {"project_path": "corrida/project"})
    assert _payload(checked)["passed"] is True


def test_root_is_read_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv(mcp_server.ROOT_ENV, str(tmp_path))
    (tmp_path / "run").mkdir()
    (tmp_path / "run" / "REPORT.md").write_text("# desde el entorno", encoding="utf-8")
    result = call(build_server(), "get_report", {"run_dir": "run"})
    assert "desde el entorno" in result.content[0].text
