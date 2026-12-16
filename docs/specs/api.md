# Especificación de interfaces (API)

AgentForge expone **tres interfaces** sobre la misma lógica (`agentforge/api.py`): línea de comandos,
API de Python y servidor MCP. No hay API HTTP propia: el único servicio web del repositorio es la
*Task API* que generan los agentes en la demo (ver abajo).

## 1. Línea de comandos (`agentforge`)

| Comando | Qué hace | Código de salida |
|---|---|---|
| `agentforge run (--requirement ARCHIVO \| --text TEXTO) [--provider anthropic\|replay] [--cassette DIR] [--out DIR] [--approve auto\|interactive] [--min-coverage X] [--max-attempts N] [--max-rework N] [--model M]` | Ejecuta el pipeline completo para un requerimiento | 0 éxito · 1 la corrida falló en un gate · 2 error de configuración o del LLM |
| `agentforge demo [--out DIR] [--approve …] [--min-coverage X] [--max-attempts N] [--max-rework N]` | Corre la demo offline con respuestas pregrabadas (sin red ni clave) | igual |
| `agentforge check PROYECTO [--min-coverage X]` | Aplica lint, seguridad y pruebas a un proyecto existente e imprime JSON `{coverage, tests_total, lint_issues, security_issues}` | 0 si pasa · 1 si no · 2 si la carpeta no existe |
| `agentforge report CORRIDA [--baseline JSON] [--output MD]` | Genera el informe desde `metrics.json`, con comparación contra la línea base manual si se da | 0 · 2 |

Variables de entorno: `ANTHROPIC_API_KEY` (proveedor real), `AGENTFORGE_MODEL` (por defecto `claude-sonnet-5-5`).

## 2. API de Python (`agentforge.api`)

| Función | Parámetros | Devuelve |
|---|---|---|
| `describe_stages()` | — | `list[{stage, gates}]` en orden |
| `check_project(project, min_coverage=80.0)` | carpeta con `app/` y `tests/` | `dict` con `coverage`, `tests_total`, `lint_issues`, `security_issues`, `passed`, `gates` |
| `run_pipeline(requirement, out, llm, provider, config, approver=None, log=None)` | requerimiento y cliente LLM | `RunMetrics`; escribe `metrics.json` y `REPORT.md` en `out` |
| `run_demo(out, config=None, log=None)` | carpeta de salida | `RunMetrics` de la demo (replay) |

## 3. Servidor MCP (`agentforge-mcp`, transporte stdio)

Instalación: `pip install -e ".[mcp]"`. Registro en un cliente MCP (ejemplo para Claude Desktop o Claude Code):

```json
{
  "mcpServers": {
    "agentforge": {
      "command": "agentforge-mcp",
      "env": { "AGENTFORGE_MCP_ROOT": "/ruta/a/mi/carpeta/de/trabajo" }
    }
  }
}
```

| Herramienta | Entrada | Salida | Errores |
|---|---|---|---|
| `list_gates` | — | lista de las 6 etapas con sus gates | — |
| `check_project` | `project_path` (relativa a la raíz), `min_coverage` (0–100, por defecto 80) | métricas, veredicto y detalle por gate | ruta fuera de la raíz · no es carpeta · `min_coverage` fuera de rango |
| `run_demo` | `out_dir` (subcarpeta nueva o vacía) | resumen: éxito, llamadas LLM, evaluaciones y fallos de gates, defectos, retrabajos | ruta fuera de la raíz · `out_dir` es la raíz o no está vacía |
| `get_report` | `run_dir` | texto de `REPORT.md` | ruta fuera de la raíz · no existe el informe · informe > 200 kB |

Riesgo documentado: `check_project` **ejecuta las pruebas del proyecto indicado** (es código); úsalo
solo con proyectos de confianza y con una raíz acotada. Ver BR-33.

## 4. Contratos de archivos

| Archivo | Quién lo produce | Esquema |
|---|---|---|
| `metrics.json` | orquestador | ver [data-model.md](data-model.md) |
| `cassette.json` | autor de la demo | `{"sequence": {"<etapa>": ["<archivo de respuesta>", …]}}` |
| `docs/review.json` | agente revisor | `{verdict: approve\|changes_requested, summary, findings: [{severity: high\|medium\|low, file, line, requirement, message, suggestion}]}` |
| Respuesta de un agente de código | LLM | bloques `<file path="ruta">…</file>`; solo rutas dentro del área del agente |

## 5. La API que generan los agentes (caso de demostración)

La demo pide una **Task API** (FastAPI + Pydantic v2) y los agentes la construyen. Es el producto de
la demo, no de AgentForge:

| Método | Ruta | Éxito | Errores |
|---|---|---|---|
| GET | `/health` | 200 `{"status": "ok"}` | — |
| POST | `/tasks` | 201 con la tarea | 422 (título vacío o > 100, prioridad fuera de 1–5, estado inválido, fecha límite pasada) |
| GET | `/tasks?status=&priority=` | 200 lista ordenada por id | 422 (filtro inválido) |
| GET | `/tasks/{id}` | 200 | 404 |
| PATCH | `/tasks/{id}` | 200 con la tarea | 404 · 422 |
| DELETE | `/tasks/{id}` | 204 | 404 |
