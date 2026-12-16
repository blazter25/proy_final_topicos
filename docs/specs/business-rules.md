# Reglas de negocio de AgentForge

Reglas que el pipeline hace cumplir. Cada regla tiene un identificador (`BR-xx`) que se cita
desde los criterios de aceptación ([acceptance-criteria.md](acceptance-criteria.md)) y desde las pruebas.
Los umbrales numéricos viven en `Config` (`agentforge/context.py`) y se pueden cambiar por CLI.

## Pipeline y orden

| ID | Regla |
|---|---|
| BR-01 | Las etapas corren siempre en este orden: requisitos → diseño → código → pruebas → revisión → entrega. Una etapa no empieza hasta que la anterior supera sus gates. |
| BR-02 | Cada etapa tiene un agente con un solo rol. Los agentes de código, pruebas y entrega solo pueden escribir en su área (`app/`, `tests/`, o la lista de archivos de entrega); los de requisitos, diseño y revisión escriben un único documento fijo. Una ruta fuera de esa área es una salida inválida. |
| BR-03 | El humano es el director: puede aprobar o rechazar con comentarios cada etapa (`--approve interactive`). El tiempo de espera humano **no** se cuenta como tiempo de máquina. |

## Quality gates (8 controles)

| ID | Gate | Etapa | Regla de aprobación |
|---|---|---|---|
| BR-10 | requisitos | requirements | ≥ 3 historias de usuario (`min_user_stories`) y ≥ 2 criterios de aceptación en cada una. |
| BR-11 | diseño | design | Tabla de endpoints con ≥ 3 filas válidas (`min_endpoints`), un diagrama Mermaid y todas las historias referenciadas. |
| BR-12 | sintaxis | code, tests | Todo archivo `.py` se parsea con `ast`. |
| BR-13 | lint | code, tests | `ruff` sin violaciones (en `app/`; en `app/` y `tests/` para la etapa de pruebas). Se ejecuta con `--isolated`: ninguna configuración de carpetas superiores influye. |
| BR-14 | seguridad | code | `bandit` sin hallazgos de severidad media o alta en `app/`. Los de severidad baja se permiten. |
| BR-15 | pruebas | tests | Todas las pruebas pasan, hay ≥ 5 (`min_tests`) y la cobertura de `app/` es ≥ 80 % (`min_coverage`). |
| BR-16 | revisión | review | El informe JSON es válido, el veredicto es `approve` y no hay hallazgos `high`. Un `high` bloquea aunque el veredicto diga `approve`. |
| BR-17 | entrega | delivery | Existen `README.md` (≥ 10 líneas), `requirements.txt` (declara cada dependencia importada) y `.github/workflows/ci.yml` (YAML válido, con `jobs` y `pytest`). |
| BR-18 | Orden | — | Dentro de una etapa los gates corren en orden y la ejecución se detiene en el primero que falla. |

## Corrección: tres mecanismos acotados

| ID | Regla |
|---|---|
| BR-20 | **Reintento por gate.** Si un gate falla, el agente recibe el diagnóstico concreto (archivo, línea, valor medido) y reintenta. Máximo `max_attempts` = 3 por visita a la etapa; al agotarse, la corrida termina como fallida. |
| BR-21 | **Retrabajo por revisión.** Si el revisor pide cambios (hallazgo `high` o veredicto `changes_requested`), el pipeline vuelve a la etapa de **código** con los hallazgos y vuelve a recorrer pruebas y revisión. Máximo `max_rework_rounds` = 2. |
| BR-22 | **Aprobación humana (opcional).** Un rechazo cuenta como intento fallido y el comentario del humano se usa como feedback. |
| BR-23 | Una salida mal formada (sin bloques `<file>`, ruta no permitida, JSON inválido) cuenta como intento fallido igual que un gate fallido. |

## Seguridad de la ejecución

| ID | Regla |
|---|---|
| BR-30 | **La salida del modelo es entrada no confiable.** Las rutas se validan (sin absolutas, sin `..`, sin enlaces simbólicos que escapen) y la escritura es atómica: si una ruta del lote es inválida no se escribe nada. |
| BR-31 | Los gates que ejecutan código generado corren con timeout (`gate_timeout_s` = 180 s) y con el entorno depurado: se eliminan las variables que contienen secretos (claves, tokens, contraseñas) y las de herramientas. |
| BR-32 | La clave de la API solo se lee de `ANTHROPIC_API_KEY`; nunca se escribe en código, logs ni CI. |
| BR-33 | El servidor MCP solo opera dentro de la carpeta raíz configurada (`AGENTFORGE_MCP_ROOT`) y no ofrece ninguna herramienta que llame a un LLM. |

## Medición honesta

| ID | Regla |
|---|---|
| BR-40 | Las métricas distinguen tiempo de LLM, tiempo de gates y espera de aprobación, y cuentan defectos detectados por cada gate. |
| BR-41 | Con el proveedor `replay` (respuestas pregrabadas) los tiempos y tokens **no son comparables** con una línea base manual; el informe lo advierte y no calcula aceleración. |
| BR-42 | La aceleración solo se informa con proveedor real y una línea base manual medida (`benchmarks/baseline_manual.json`); mientras esa línea base esté vacía, el informe pide completarla. |
