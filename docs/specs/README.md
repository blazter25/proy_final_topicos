# Especificaciones de AgentForge

| Documento | Responde a |
|---|---|
| [outcome.md](outcome.md) | ¿Qué problema resuelve y cómo sabremos que se logró? |
| [architecture.md](architecture.md) | ¿Cómo está construido? Diagrama original y final, componentes, decisiones |
| [business-rules.md](business-rules.md) | ¿Qué reglas hace cumplir el pipeline? (BR-xx) |
| [api.md](api.md) | ¿Qué interfaces expone? CLI, API de Python, servidor MCP, contratos de archivos |
| [acceptance-criteria.md](acceptance-criteria.md) | ¿Cuándo está bien hecho? Criterios (AC-xx) trazados a pruebas |
| [data-model.md](data-model.md) | ¿Qué datos maneja? Entidades, diagrama ER y esquemas de archivos |
| [agents-roles.md](agents-roles.md) | ¿Qué hace cada agente y qué hace el humano? |
| [ai-log.md](ai-log.md) | AI Development Log: cómo se construyó con IA, decisiones, errores y límites |

Trazabilidad: regla de negocio (BR) → criterio de aceptación (AC) → prueba automática (`pytest`) → job de CI.
