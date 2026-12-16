# Agentes: roles, entradas, salidas y límites

AgentForge usa **seis agentes con un rol único** y un séptimo actor, el **humano director**. Todos los
agentes comparten el prompt de sistema `agentforge/prompts/system.md` y se diferencian por su plantilla
(`agentforge/prompts/<agente>.md`), que son archivos Markdown editables sin tocar el código.

| # | Agente | Rol | Recibe | Produce | Solo puede escribir | Gates que lo verifican |
|---|---|---|---|---|---|---|
| 1 | `requirements` | Analista: convierte el requerimiento en historias de usuario con criterios de aceptación | requerimiento | `docs/requirements.md` | un único documento fijo | requisitos |
| 2 | `design` | Arquitecto: diseño técnico, tabla de endpoints y diagrama Mermaid | requisitos | `docs/design.md` | un único documento fijo | diseño |
| 3 | `code` | Desarrollador: implementa la aplicación (FastAPI + Pydantic v2) | requisitos + diseño (+ hallazgos si hay retrabajo) | `app/**` | `app/` | sintaxis · lint · seguridad |
| 4 | `tests` | QA: pruebas unitarias y de API con cobertura | código + requisitos | `tests/**` | `tests/` | sintaxis · lint · pruebas |
| 5 | `review` | Revisor: traza cada criterio de aceptación a código y pruebas y emite hallazgos | todo lo anterior + informe de calidad medido | `docs/review.json` | un único documento fijo | revisión |
| 6 | `delivery` | DevOps: README, dependencias, Docker y CI/CD | proyecto completo | `README.md`, `requirements.txt`, `Dockerfile`, `.github/workflows/` | solo esos archivos (lista permitida) | entrega |
| — | **Humano (director)** | Define el requerimiento, fija umbrales, aprueba o rechaza etapas, decide el merge | resúmenes por etapa | decisiones y comentarios | — | `--approve interactive` |

## Protocolo entre agentes

1. **Un agente no habla con otro**: se comunican por artefactos en disco (los documentos y el código)
   y por el contexto compartido (`PipelineContext.docs`). Esto hace la corrida reproducible y auditable.
2. **Formato estricto de salida**: los agentes de archivos responden solo con bloques
   `<file path="…">…</file>`; el de requisitos y el de diseño con Markdown; el de revisión con JSON.
3. **Feedback**: si un gate falla, el siguiente intento del mismo agente recibe la sección
   «Correcciones requeridas» con el diagnóstico (archivo, línea, valor medido).
4. **Retrabajo**: el gate de revisión no se reintenta; devuelve el control al agente de código
   (`Stage.on_rework = "code"`), con los hallazgos como feedback (BR-21).
5. **Intercambiabilidad del modelo**: los agentes dependen de la interfaz `LLMClient`; el proveedor se
   elige con `--provider` (`anthropic` o `replay`) sin cambiar los agentes.

## Skills y archivos de contexto para agentes

| Archivo | Para quién | Qué contiene |
|---|---|---|
| `AGENTS.md` / `CLAUDE.md` (raíz) | Agentes de programación que trabajen **en este repositorio** | Comandos, convenciones, qué no tocar, cómo comprobar los cambios |
| `skills/agentforge-check/SKILL.md` | Cualquier agente compatible con skills | Cuándo y cómo usar `agentforge check` / el servidor MCP para verificar un proyecto |
| `agentforge/prompts/*.md` | Los 6 agentes del pipeline | Plantillas de prompt, versionadas con el código |
