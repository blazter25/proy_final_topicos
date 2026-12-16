# AGENTS.md — guía para agentes que trabajan en este repositorio

AgentForge es un pipeline de 6 agentes de IA con 8 quality gates. Este archivo es para **agentes de
programación** (Claude Code, etc.) que modifiquen el repositorio; los agentes *del pipeline* tienen sus
propios prompts en `agentforge/prompts/`.

## Comandos (ejecútalos antes de dar algo por terminado)

```bash
pip install -e ".[dev]"                          # instala AgentForge + ruff, bandit, pytest, mcp
ruff check agentforge tests                      # lint: debe dar 0 violaciones
bandit -r agentforge -ll                         # seguridad: 0 hallazgos medios o altos
pytest --cov=agentforge --cov-fail-under=80      # pruebas: todas pasan, cobertura ≥ 80 %
agentforge demo --out /tmp/demo                  # corrida offline completa (sin red ni clave)
```

## Mapa del código

| Módulo | Contiene | Depende de |
|---|---|---|
| `context.py` | `Config`, `PipelineContext` | — |
| `files.py` | parseo de `<file>`, validación de rutas, escritura atómica | — |
| `llm.py` | `AnthropicClient`, `ReplayClient`, `LLMResponse` | — |
| `gates.py` | los 8 gates y `gates_for(etapa)` | context, files |
| `agents.py` | los 6 agentes | context, files, llm |
| `metrics.py` | `RunMetrics`, informe | — |
| `orchestrator.py` | `Pipeline`, reintentos, retrabajo, aprobación | agents, context, gates, llm, metrics |
| `api.py` | funciones compartidas por CLI y MCP | todo lo anterior |
| `cli.py`, `mcp_server.py` | puertas de entrada | api |

## Convenciones

- Documentos y mensajes al usuario en **español**; código, identificadores y comentarios de código en **inglés/español existente**: sigue el estilo del archivo que edites.
- Línea máxima de 100 caracteres (ruff). Tipos en funciones públicas. Sin `print` fuera de `cli.py`.
- Toda función nueva lleva prueba; toda regla nueva se agrega a `docs/specs/business-rules.md` y su criterio a `docs/specs/acceptance-criteria.md`.
- Los umbrales viven en `Config`; no los escribas en duro en otro lugar.

## Reglas que no se negocian

1. **Nunca pongas claves ni tokens** en código, pruebas, logs, CI ni documentos. La clave solo se lee de `ANTHROPIC_API_KEY`.
2. **La salida de un LLM no es confiable.** Cualquier ruta que venga de un modelo o de un cliente MCP pasa por `validate_path` / `resolve_inside`. No debilites esas validaciones.
3. **No inventes mediciones.** Las respuestas de `agentforge/demo/cassette/` son guionadas (autoría humana/agente), no salida de la API; con `replay` los tiempos y tokens no significan nada. Cualquier cifra de velocidad debe venir de `benchmarks/` medido de verdad.
4. No cambies los números de la demo (11 llamadas, 22 evaluaciones, 3 fallos, 5 defectos) sin actualizar `examples/demo_run/`, `docs/` y la prueba `test_run_demo_catches_five_defects_with_one_rework`.
5. Los gates ejecutan código generado: no los ejecutes sobre proyectos que no sean de confianza fuera de un contenedor.

## Flujo de trabajo del repositorio

- Una rama por cambio (`feat/…`, `docs/…`, `fix/…`), un issue por cambio, un PR que lo cierre (`Closes #N`). Nada directo a `main` salvo el commit inicial.
- Los commits de agentes llevan el prefijo `[agent:<rol>]` en el asunto y los trailers `Co-Authored-By` y `Claude-Session`; los de una persona van sin prefijo y con su propio autor. Ver [`docs/specs/ai-log.md`](docs/specs/ai-log.md).
- La CI debe estar en verde antes de fusionar.
