# AgentForge — Informe del proyecto final

**Curso:** DSaIA-241 · Universidad Tecnológica de Panamá  
**Tema:** uso de IA generativa y agentes de IA para acelerar el ciclo completo de desarrollo de software sin sacrificar calidad  
**Autor:** Angel Martínez (proyecto individual)

## 1. Resumen

AgentForge es un pipeline de seis agentes de IA —requisitos, diseño, código, pruebas, revisión y entrega— que transforma un requerimiento en lenguaje natural en un proyecto de software listo para integrar. Su aporte central es que **cada etapa debe superar controles de calidad automáticos antes de avanzar**, y que los fallos se corrigen solos mediante bucles de retroalimentación: si un gate falla, el agente recibe un diagnóstico concreto y reintenta; si la revisión encuentra un criterio de aceptación sin implementar, el pipeline vuelve a la etapa de código. Como caso de estudio se generó una API REST de gestión de tareas (FastAPI) que terminó con 42 pruebas, 100 % de cobertura, cero violaciones de lint y cero hallazgos de seguridad medios o altos.

## 2. Problema y outcome

**Problema.** Desarrollar software con calidad toma mucho tiempo porque cada etapa del ciclo se hace a mano y en secuencia. Usar IA generativa como un "chat que escribe código" acelera una etapa pero traslada el riesgo: código sin pruebas, requisitos incumplidos y fallos de seguridad que se descubren tarde.

**Outcome.** El usuario escribe un requerimiento y obtiene, con mínima intervención, un proyecto verificado automáticamente (historias de usuario, diseño, código, pruebas, revisión, documentación y CI/CD), con aprobación humana opcional en cada etapa. Detalle y criterios de éxito en [`specs/outcome.md`](specs/outcome.md).

## 3. Solución

### 3.1 Arquitectura

Ver [`specs/architecture.md`](specs/architecture.md) y los diagramas de alto nivel original y final (`diagrams/architecture_original.png`, `diagrams/architecture_final.png`). La versión final añade un servidor MCP, la API compartida y archivos de contexto para agentes. En resumen: una CLI invoca un orquestador que recorre seis agentes; cada agente se comunica con un proveedor de LLM intercambiable (Claude vía API de Anthropic, o *Replay* con respuestas pregrabadas) y su salida pasa por gates que ejecutan herramientas reales (ruff, bandit, pytest con cobertura). El resultado es un proyecto generado, métricas por corrida y un workflow de GitHub Actions.

### 3.2 Quality gates

| Gate | Qué exige | Herramienta |
|---|---|---|
| Requisitos | ≥ 3 historias de usuario, ≥ 2 criterios de aceptación cada una | análisis del documento |
| Diseño | tabla de endpoints, diagrama Mermaid, todas las HU trazadas | análisis del documento |
| Sintaxis | todos los `.py` compilan | `ast` |
| Lint | 0 violaciones (reglas E, F, W, I, B, UP; línea ≤ 100) | ruff |
| Seguridad | 0 hallazgos de severidad media o alta | bandit |
| Pruebas | todas pasan, ≥ 5 pruebas, cobertura ≥ 80 % | pytest + pytest-cov |
| Revisión | sin hallazgos `high`; veredicto `approve` | agente revisor (JSON validado) |
| Entrega | README, `requirements.txt` con todas las dependencias importadas, CI en YAML válido que ejecuta pytest | pyyaml + análisis de imports |

### 3.3 Mecanismos de corrección

1. **Reintento por gate** (máx. 3 intentos por etapa): el siguiente prompt incluye la salida exacta del gate que falló (por ejemplo, las líneas sin cubrir).
2. **Retrabajo por revisión** (máx. 2 vueltas): un hallazgo `high` devuelve el pipeline a *Código*, y luego se regeneran pruebas y revisión.
3. **Aprobación humana opcional**: aceptar o rechazar con comentarios, que alimentan el siguiente intento. El tiempo de espera humana se registra aparte para no contaminar el tiempo de máquina.

### 3.4 Seguridad de ejecución

La salida del modelo se trata como no confiable: rutas validadas (sin absolutas, `..` ni escapes por enlaces simbólicos) y permitidas solo en el área de cada agente; escritura atómica; herramientas ejecutadas sin shell, con timeout y con un entorno sin variables que parezcan secretos. **Limitación declarada:** los gates ejecutan el código generado sin aislamiento de sistema de archivos ni de red; para uso real se recomienda un contenedor o CI.

## 4. Caso de estudio: Task API

**Requerimiento** (`agentforge/demo/requirement.txt`): API REST para tareas personales con título, descripción, estado, prioridad (1–5) y fecha límite que no puede estar en el pasado; crear, listar con filtros, consultar, actualizar parcialmente y eliminar; validación, errores claros y ruta de salud.

### 4.1 Qué es real y qué es guionado

La corrida de referencia (`examples/demo_run/`) usa **respuestas pregrabadas** (*cassettes*) redactadas para la demo; **no son la salida de una corrida contra la API de Claude**. Se diseñaron para ejercitar a propósito los tres mecanismos de corrección (un fallo de lint, una cobertura insuficiente y un criterio sin implementar). Lo que sí es real es la verificación: ruff, bandit y pytest se ejecutaron de verdad sobre ese código, y el proyecto resultante se levantó con uvicorn y se probó con peticiones HTTP reales.

### 4.2 Resultados de la corrida de referencia

| Indicador | Valor |
|---|---|
| Llamadas al LLM (pregrabadas) | 11 |
| Evaluaciones de gates / fallidas | 22 / 3 |
| **Defectos detectados automáticamente** | **5** |
| Retrabajos por revisión | 1 |
| Etapas aprobadas al primer intento | 67 % (6 de 9 visitas) |
| Historias de usuario / criterios de aceptación | 6 / 18 |
| Endpoints diseñados | 6 |
| Pruebas / cobertura final | 42 / 100 % |
| Lint (ruff) / seguridad (bandit medio-alto) | 0 / 0 |

Los 5 defectos detectados antes de la entrega:

| # | Etapa | Gate | Defecto | Resolución |
|---|---|---|---|---|
| 1–2 | Código | Lint | `E501` línea de 136 caracteres en `app/main.py`; `F401` import sin usar en `app/repository.py` | Reintento con el diagnóstico de ruff |
| 3 | Pruebas | Pruebas | Cobertura 74.1 % < 80 %; líneas sin cubrir indicadas por archivo | Reintento: suite completa (36 pruebas, 100 %) |
| 4 | Revisión | Revisión (HIGH) | `due_date` en el pasado aceptado en `POST` y `PATCH`, contra HU-01 y HU-04 | Retrabajo: validador en `TaskCreate` y `TaskUpdate` |
| 5 | Revisión | Revisión (MEDIUM) | Ninguna prueba verificaba el criterio de fecha límite | Nuevas pruebas (`test_due_date.py`) |

El tiempo de máquina de la corrida (≈ 4 s) corresponde solo a la ejecución de los gates; **no representa la latencia real de un modelo** y por eso no se usa para comparar con el desarrollo manual.

## 5. Evaluación contra el desarrollo manual

Falta medir, y está especificado en [`medicion_linea_base.md`](medicion_linea_base.md):

- **Corridas con Claude** (`--provider anthropic`, tres repeticiones): tiempo por etapa, tokens, intentos y defectos detectados reales.
- **Línea base manual**: tiempo por fase y calidad (cobertura, lint, seguridad) del mismo proyecto hecho a mano, medida con `agentforge check`.

Hasta entonces, **este informe no afirma ninguna aceleración**: lo que está demostrado es que los gates detectan y corrigen defectos de forma automática y que el producto final cumple los umbrales de calidad.

## 6. Limitaciones y trabajo futuro

- La revisión de trazabilidad depende de un LLM (posible sesgo: el modelo revisa lo que otro agente, quizá el mismo modelo, escribió). Mitigación: gates con herramientas reales y revisión humana opcional.
- Los gates ejecutan código generado sin sandbox (ver 3.4).
- Los prompts y gates están afinados para proyectos Python + FastAPI; otros stacks requieren nuevas plantillas y gates.
- Un solo caso de estudio: faltan más requerimientos y repeticiones para generalizar.
- Posibles mejoras: ejecución en contenedor, paralelizar agentes independientes, gates de rendimiento y de análisis estático adicional, y registro del costo en dólares.

## 7. Cómo reproducir

```bash
pip install -e ".[dev]"
agentforge demo --out runs/demo         # demo offline
pytest --cov=agentforge                 # pruebas del propio AgentForge
agentforge check runs/demo/project      # gates sobre el proyecto generado
```

El CI de GitHub Actions (`.github/workflows/ci.yml`) ejecuta lint, bandit, pytest con umbral del 80 % y la demo completa en cada push.
