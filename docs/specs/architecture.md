# Arquitectura de AgentForge

## Diagrama final

![Arquitectura final de AgentForge](../diagrams/architecture_final.png)

Editable en [draw.io](https://app.diagrams.net): [`architecture_final.drawio`](../diagrams/architecture_final.drawio).

## Diagrama original (entregado el 1 de diciembre)

![Arquitectura original de AgentForge](../diagrams/architecture_original.png)

Editable: [`architecture_original.drawio`](../diagrams/architecture_original.drawio). Ambos se generan desde una sola especificación con `python docs/diagrams/build_architecture.py [original|final]`.

## Qué cambió respecto al diseño original

El núcleo (6 agentes, 8 gates, tres mecanismos de corrección, LLM intercambiable) **no cambió**. Se añadió:

| Cambio | Por qué | Dónde |
|---|---|---|
| **Servidor MCP** (`agentforge-mcp`, stdio) con 4 herramientas | Permitir que cualquier cliente MCP (Claude Desktop, Claude Code) use los gates y la demo sin conocer la CLI | `agentforge/mcp_server.py` |
| **API programática compartida** (`agentforge/api.py`) | Evitar duplicar lógica entre CLI y MCP | `agentforge/api.py` |
| **Contexto para agentes** (`AGENTS.md`, `CLAUDE.md`, skill `agentforge-check`) | Que un agente que trabaje en el repo o verifique proyectos tenga instrucciones versionadas | raíz y `skills/` |
| **Flujo de trabajo en GitHub**: issues → ramas → PR → CI | El desarrollo del repo quedó trazable (commits identificados, PR que cierran issues) | [ai-log.md](ai-log.md) |

## Componentes

| Componente | Responsabilidad | Archivo |
|---|---|---|
| CLI | Punto de entrada: `run`, `demo`, `check`, `report` | `agentforge/cli.py` |
| API programática | Funciones comunes a la CLI y al servidor MCP | `agentforge/api.py` |
| Servidor MCP | Expone `list_gates`, `check_project`, `run_demo`, `get_report` por stdio, con raíz acotada | `agentforge/mcp_server.py` |
| Orquestador | Ejecuta las etapas en orden, aplica gates, gestiona reintentos, retrabajo y aprobación humana | `orchestrator.py` |
| Agentes (6) | Arman el prompt, llaman al LLM, validan el formato de salida y persisten artefactos | `agents.py`, `prompts/` |
| Quality gates (8) | Verifican cada artefacto con herramientas reales y producen el feedback para el agente | `gates.py` |
| Cliente LLM | Interfaz común con dos implementaciones: **Anthropic** (API real) y **Replay** (cassettes) | `llm.py` |
| Archivos seguros | Parseo de bloques `<file>`, validación de rutas y escritura atómica | `files.py` |
| Métricas | Registro por intento/etapa, resumen e informe con comparación manual | `metrics.py` |

## Flujo del pipeline

```mermaid
flowchart LR
    U([Requerimiento]) --> R[1 Requisitos] --> D[2 Diseño] --> C[3 Código] --> T[4 Pruebas] --> V[5 Revisión] --> E[6 Entrega]
    E --> P([Proyecto + métricas])
    V -- "hallazgo HIGH<br/>(máx. 2 vueltas)" --> C
```

## Ciclo de una etapa

```mermaid
sequenceDiagram
    participant O as Orquestador
    participant A as Agente
    participant L as LLM (Claude / Replay)
    participant G as Gates
    participant H as Humano (opcional)
    loop hasta superar los gates (máx. 3 intentos)
        O->>A: contexto + feedback previo
        A->>L: system + prompt
        L-->>A: respuesta
        A->>A: valida formato y rutas, escribe archivos
        O->>G: ejecuta gates en orden
        alt algún gate falla
            G-->>O: diagnóstico concreto
        else todos pasan
            O->>H: ¿aprobar? (si --approve interactive)
            H-->>O: sí / no + comentarios
        end
    end
```

## Decisiones de diseño

1. **El LLM es intercambiable.** El pipeline depende de una interfaz mínima (`complete(stage, system, prompt)`); `Replay` permite demo y CI deterministas, gratuitos y sin red.
2. **La verificación no la hace el modelo.** Lint, seguridad, pruebas y cobertura los miden ruff, bandit y pytest; solo la revisión de trazabilidad es del modelo.
3. **El feedback es concreto.** Cada gate devuelve líneas, archivos y valores medidos, no mensajes genéricos; es lo que hace converger los reintentos.
4. **Retrabajo explícito.** Un defecto de requisitos incumplidos no se arregla reintentando la revisión: se vuelve a la etapa de código.
5. **Salida no confiable.** Todo lo que produce el modelo se trata como entrada hostil: rutas validadas, escritura atómica, ejecución con timeout y entorno sin secretos.
6. **Prompts como archivos.** Las plantillas viven en `agentforge/prompts/*.md` y se pueden ajustar sin tocar código.
7. **Scaffolding determinista.** `pytest.ini` y `.gitignore` los crea el orquestador, no el modelo, para que los gates sean reproducibles y no dependan de la configuración de carpetas superiores (ruff corre con `--isolated`).

8. **Misma lógica, tres puertas.** CLI, API de Python y servidor MCP llaman a `agentforge/api.py`; el MCP añade solo validación de rutas (raíz acotada) y no ofrece ninguna herramienta que llame a un LLM.

Reglas completas en [business-rules.md](business-rules.md); contratos de las interfaces en [api.md](api.md); entidades y archivos en [data-model.md](data-model.md).
