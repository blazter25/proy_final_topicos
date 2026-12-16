# AgentForge

Pipeline de **agentes de IA generativa** que cubre todo el ciclo de desarrollo de software —requisitos, diseño, código, pruebas, revisión y entrega— y **verifica cada etapa con controles de calidad automáticos** antes de continuar. Responde a la pregunta: *¿cómo usar IA para acelerar el ciclo completo de desarrollo sin sacrificar calidad?*

Proyecto final de DSaIA-241 (UTP). Tema: **AgentForge**.

![Arquitectura final](docs/diagrams/architecture_final.png)

*Arquitectura final. El diagrama original (1 de diciembre) y qué cambió están en [`docs/specs/architecture.md`](docs/specs/architecture.md).*

## Qué hace

Recibes un requerimiento en lenguaje natural y obtienes un proyecto listo para integrar:

| # | Agente | Produce | Control de calidad (gate) que debe superar |
|---|---|---|---|
| 1 | Requisitos | Historias de usuario + criterios de aceptación | ≥ 3 historias, ≥ 2 criterios cada una |
| 2 | Diseño | Arquitectura, endpoints, diagrama Mermaid | Tabla de endpoints, diagrama, trazabilidad a todas las HU |
| 3 | Código | `app/` (FastAPI + Pydantic v2) | Sintaxis, **ruff** (lint), **bandit** (0 hallazgos medios/altos) |
| 4 | Pruebas | `tests/` (pytest) | ruff, **pytest** con **cobertura ≥ 80 %** |
| 5 | Revisión | Informe JSON de trazabilidad requisitos → código → pruebas | Sin hallazgos de severidad alta |
| 6 | Entrega | README, `requirements.txt`, Dockerfile, CI de GitHub Actions | Archivos presentes, YAML válido, dependencias declaradas |

### Tres mecanismos de corrección

1. **Reintento por gate** — si un gate falla, el agente recibe el diagnóstico concreto (salida de ruff, líneas sin cubrir, hallazgos de bandit…) y reintenta (máx. 3 intentos por etapa).
2. **Retrabajo por revisión** — si el revisor encuentra un hallazgo `high`, el pipeline vuelve a *Código* con los hallazgos y recorre de nuevo pruebas y revisión (máx. 2 vueltas).
3. **Aprobación humana opcional** — `--approve interactive` pide a una persona aceptar o rechazar (con comentarios) cada etapa.

## Inicio rápido

Requisitos: Python 3.11+.

```bash
pip install -e ".[dev]"

# Demo offline (sin API key, sin red): respuestas pregrabadas de los 6 agentes
agentforge demo --out runs/demo
```

La demo está guionada para ejercitar los tres mecanismos: un fallo de lint, una cobertura insuficiente y un criterio de aceptación sin implementar. Al terminar encontrarás en `runs/demo/`:

- `project/` — la API generada (con README, Dockerfile y CI propio)
- `metrics.json` y `REPORT.md` — métricas de la corrida
- `run.log` — bitácora

Una corrida de referencia ya incluida está en [`examples/demo_run/`](examples/demo_run/).

**En Windows**, si `agentforge` no se reconoce (la carpeta `Scripts` de Python no está en el PATH), usa `python -m agentforge demo --out runs\demo`, o ejecuta [`scripts/demo-windows.bat`](scripts/demo-windows.bat), que instala, corre la demo, verifica el proyecto generado y muestra el informe.

### Corrida real con Claude

```bash
export ANTHROPIC_API_KEY=...            # nunca la subas al repositorio
agentforge run --provider anthropic \
  --requirement agentforge/demo/requirement.txt --out runs/live-1
```

Opciones útiles: `--approve interactive`, `--model`, `--min-coverage`, `--max-attempts`, `--max-rework`. El modelo también puede fijarse con `AGENTFORGE_MODEL` (por defecto `claude-sonnet-5-5`).

### Servidor MCP

AgentForge incluye un servidor **MCP** (Model Context Protocol, transporte stdio) para usar los gates desde Claude Desktop, Claude Code u otro cliente:

```bash
pip install -e ".[mcp]"
```

```json
{ "mcpServers": { "agentforge": { "command": "agentforge-mcp",
    "env": { "AGENTFORGE_MCP_ROOT": "/ruta/a/mi/carpeta" } } } }
```

Herramientas: `list_gates`, `check_project`, `run_demo`, `get_report`. Todas las rutas se restringen a `AGENTFORGE_MCP_ROOT`; ninguna llama a un LLM. Contrato completo en [`docs/specs/api.md`](docs/specs/api.md).

### Otros comandos

```bash
agentforge check ruta/a/un/proyecto     # lint + seguridad + pruebas sobre cualquier proyecto (p. ej. la versión manual)
agentforge report runs/live-1 --baseline benchmarks/baseline_manual.json --output COMPARACION.md
```

## Medición: AgentForge vs. desarrollo manual

Cada corrida registra tiempo, llamadas al LLM, tokens, intentos por etapa y **defectos detectados por los gates**. Para compararla contra una línea base manual sigue [`docs/medicion_linea_base.md`](docs/medicion_linea_base.md). El informe avisa cuando una corrida usó `replay`, porque ahí los tiempos no son comparables (no hay latencia real del modelo).

## Seguridad

El código generado por un modelo **no es confiable** y los gates lo ejecutan (pytest). Medidas incluidas:

- Rutas de archivos validadas: sin rutas absolutas, `..`, ni escapes por enlaces simbólicos; cada agente solo escribe en su área (`app/`, `tests/`…).
- Las herramientas se ejecutan **sin shell**, con **timeout** y con un **entorno limpio**: se eliminan variables que parecen secretos (`*KEY*`, `*TOKEN*`, `*SECRET*`, `*PASSWORD*`…), de modo que el código evaluado no ve tu `ANTHROPIC_API_KEY`.
- Aun así no hay aislamiento de sistema de archivos ni de red: para uso real, ejecuta AgentForge en un contenedor o en CI (ver `.github/workflows/live.yml`).

## Estructura

```
agentforge/
├── agentforge/
│   ├── agents.py        # los 6 agentes (prompt + parseo + persistencia)
│   ├── gates.py         # quality gates (ruff, bandit, pytest+coverage, revisión...)
│   ├── orchestrator.py  # etapas, reintentos, retrabajo, aprobación humana
│   ├── llm.py           # clientes: Anthropic (real) y Replay (cassettes)
│   ├── files.py         # parseo y escritura segura de archivos
│   ├── metrics.py       # métricas e informe
│   ├── api.py           # funciones compartidas por la CLI y el servidor MCP
│   ├── cli.py           # agentforge run | demo | check | report
│   ├── mcp_server.py    # servidor MCP (agentforge-mcp)
│   ├── prompts/         # plantillas de prompt (editables)
│   └── demo/            # requerimiento y cassette de la demo
├── tests/               # 134 pruebas del propio AgentForge
├── docs/specs/          # outcome, arquitectura, reglas de negocio, API, criterios, modelo de datos, AI log
├── docs/diagrams/       # arquitectura original y final (.drawio/.svg/.png)
├── skills/              # skill agentforge-check (SKILL.md)
├── AGENTS.md  CLAUDE.md # guía para agentes que trabajen en el repositorio
├── examples/demo_run/   # corrida de referencia (proyecto generado + métricas)
├── benchmarks/          # plantilla de línea base manual
└── .github/workflows/   # CI (lint, bandit, pytest ≥ 80 %, demo) y corrida live manual
```

## Desarrollo

```bash
ruff check agentforge tests
bandit -r agentforge -ll
pytest --cov=agentforge --cov-fail-under=80
```

AgentForge se somete a sus propios criterios: 0 violaciones de lint, 0 hallazgos de bandit medios/altos y cobertura superior al 80 % (ver CI).

## Flujo de trabajo y trazabilidad

Todo el trabajo entra por **issue → rama → pull request** (CI en verde antes de fusionar). Los commits se identifican por su asunto:

| Prefijo | Quién |
|---|---|
| `[agent:<rol>]` (`code`, `tests`, `docs`, `design`, `requirements`, `delivery`) | Agente de IA (Claude); además lleva los trailers `Co-Authored-By` y `Claude-Session` |
| `[human]` | Persona (Angel, director del proyecto). Los PR #14 a #23 los fusionó el agente con el token de Angel, por orden suya; su mensaje de fusión lo dice |

Cómo se desarrolló con IA, qué decidió cada parte, qué errores cometió el agente y cómo se organizó este historial: [`docs/specs/ai-log.md`](docs/specs/ai-log.md).

## Documentación

| Documento | Contenido |
|---|---|
| [`docs/specs/outcome.md`](docs/specs/outcome.md) | Problema, usuario, outcome y criterios de éxito |
| [`docs/specs/architecture.md`](docs/specs/architecture.md) | Arquitectura original y final, componentes y decisiones |
| [`docs/specs/business-rules.md`](docs/specs/business-rules.md) | Reglas de negocio del pipeline (BR-xx) |
| [`docs/specs/api.md`](docs/specs/api.md) | CLI, API de Python, servidor MCP y contratos de archivos |
| [`docs/specs/acceptance-criteria.md`](docs/specs/acceptance-criteria.md) | Criterios de aceptación trazados a pruebas |
| [`docs/specs/data-model.md`](docs/specs/data-model.md) | Modelo de datos (diagrama ER y esquemas de archivos) |
| [`docs/specs/agents-roles.md`](docs/specs/agents-roles.md) | Rol, entradas y salidas de cada agente |
| [`docs/specs/ai-log.md`](docs/specs/ai-log.md) | **AI Development Log**: cómo se construyó con IA, decisiones y errores |
| [`docs/director-notes.md`](docs/director-notes.md) | Notas del director (humano): decisiones y observaciones propias |
| [`docs/informe_proyecto_final.md`](docs/informe_proyecto_final.md) | Informe del proyecto final |
| [`docs/medicion_linea_base.md`](docs/medicion_linea_base.md) | Cómo medir la línea base manual |

## Lo que está probado y lo que no

- **Medido:** 134 pruebas, 98 % de cobertura de AgentForge; la demo reproduce 11 llamadas, 22 evaluaciones de gates, 3 fallos y 5 defectos; el proyecto generado tiene 42 pruebas y 100 % de cobertura.
- **No medido todavía:** latencia y tokens reales con Claude, y la línea base de desarrollo manual. Las respuestas de la demo están **pregrabadas** (guionadas), no salen de la API; por eso este repositorio no afirma ninguna aceleración.
