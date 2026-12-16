# AI Development Log — AgentForge

Registro de cómo se desarrolló este proyecto con IA: quién hizo qué, qué se decidió, qué errores cometió el agente y cómo se detectaron, y qué **no** está probado. Se escribió con el criterio de decir lo que se sabe y marcar lo que no.

## 1. Resumen

- **Proyecto individual** de Angel Martínez (UTP, DSaIA-241, Tópicos Especiales II). Tema: AgentForge, aceptado por el profesor.
- **Quién escribió qué:** en las sesiones registradas aquí, todo el código, las pruebas, la documentación y los diagramas los escribió un agente de IA (**Claude**, de Anthropic) bajo la dirección de Angel. Angel eligió y aceptó el tema, fijó qué entregar y cuándo, y pidió los entregables; **no escribió código** en esas sesiones.
- **Qué falta de la parte humana:** la revisión y fusión de los pull requests y las notas propias del director ([`director-notes.md`](../director-notes.md)). Hasta que eso ocurra, el repositorio **no** afirma que una persona haya revisado el contenido.
- **Modelo:** las sesiones de esta etapa final (14 de diciembre) usaron **Claude Sonnet 5.5** (consta en los trailers de los commits). El modelo de las sesiones del 25 de noviembre al 8 de diciembre no quedó registrado.

## 2. Herramientas

| Herramienta | Para qué |
|---|---|
| Claude (chat y entorno de ejecución con shell) | Redactar y ejecutar el código, las pruebas, las specs y los diagramas |
| ruff, bandit, pytest + cobertura | Verificación objetiva del código del agente (no se confía en lo que el agente dice de su propio código) |
| draw.io (`.drawio`) y `rsvg-convert` | Diagramas de arquitectura, generados desde un script |
| SDK oficial de MCP (`mcp`) | Servidor MCP del proyecto |
| GitHub (API REST) y GitHub Actions | Issues, ramas, PR y CI |
| Slides de Claude | Presentación de la defensa |

## 3. Cronología

Fechas de la conversación (zona horaria de Panamá), salvo la marca de tiempo de archivos, que viene del reloj del entorno.

| Fecha | Quién | Qué pasó |
|---|---|---|
| 25 nov | Angel | Compartió capturas del anuncio del profesor y pidió un nombre y un proyecto que pudiera proponerle para su aprobación. |
| 25 nov | Agente | Propuso AgentForge (pipeline de 6 agentes con quality gates) como tema para presentar al profesor, quien lo aceptó. |
| 1 dic | Angel | «Listo, lo acepto, terminémoslo; haz un loop hasta que termines.» |
| 1 dic (archivos con marcas de 15:55 a 16:11) | Agente | Construyó AgentForge completo iterando contra ruff, bandit y pytest: 114 pruebas, demo offline, documentación y CI. |
| 1 dic, 16:03 | Angel | Pidió además el Outcome y el diagrama de arquitectura para entregarlos ese mismo día. |
| 1 dic | Agente | Escribió `outcome.md` y generó el diagrama (`.drawio`/`.png`) desde un script. |
| 1 dic, 16:15 | Angel | Preguntó si entregaba la imagen y el outcome; se le confirmó que sí. |
| 8 dic | Angel | Pidió el `.zip` del proyecto para descargarlo. |
| 14 dic, 17:49 | Angel | Pidió una presentación de máximo 4 minutos. El agente hizo una de 8 láminas. |
| 14 dic, 18:14 | Angel | Compartió la guía del proyecto final y este repositorio, y pidió hacer todos los entregables. |
| 14 dic | Agente | Servidor MCP, especificaciones, diagrama final, contexto para agentes, historial de issues y PR, este log y una presentación rehecha a 5 láminas (la guía limita a 5). |

## 4. Decisiones: quién decidió qué

| Decisión | Quién | Nota |
|---|---|---|
| Elegir y aceptar el tema AgentForge | **Angel** (y el profesor lo aprobó) | El agente propuso el tema |
| Iterar «hasta terminar» | **Angel** | Pidió el bucle sin pasos intermedios de aprobación |
| Qué entregar y cuándo (Outcome + diagrama el 1 dic; zip; presentación; guía final) | **Angel** | |
| Arquitectura (6 agentes, 8 gates, 3 mecanismos de corrección), umbrales (80 % de cobertura, 3 intentos, 2 retrabajos), stack de la demo (FastAPI) | Agente | Angel no las revisó una por una; su revisión humana sigue pendiente (ver `docs/director-notes.md`) |
| Servidor MCP, skill y `AGENTS.md` | Agente | Para cumplir «MCP si se integra IA generativa» y «skills/markdowns» de la guía |
| Demo con respuestas pregrabadas y no con la API real | Agente | Para que sea reproducible y gratuita; **tiene un costo de honestidad**, ver §6 |
| Fusionar los PR #14 a #23 | Agente, **por orden expresa de Angel** | El 14 de diciembre el agente intentó fusionar con la cuenta de Angel y el modo automático del entorno lo bloqueó, así que los dejó abiertos. El 16 de diciembre Angel pidió «hazlo todo, déjalo listo» y el agente los fusionó en orden con el token de Angel, con la CI en verde. Son fusiones del agente, **no una revisión humana** |

## 5. Errores del agente y cómo se detectaron

Lo importante de esta lista: **las herramientas encontraron los errores, no la confianza en el agente**.

| Error | Cómo se detectó | Corrección |
|---|---|---|
| XML de draw.io inválido por comillas sin escapar en las etiquetas | Al validar el XML del archivo | Función `attr()` que escapa los atributos |
| Líneas de más de 100 caracteres (E501) en código propio | ruff | Se reformateó |
| Un `import` sin usar involuntario en una respuesta guionada de la demo | ruff al correr la demo | Se quitó; la demo ya incluye a propósito un F401 y un E501 |
| La respuesta guionada de pruebas daba 79,5 % de cobertura, tan cerca del umbral que el fallo de la demo no era claro | Revisión de las métricas de la corrida | Se ajustó el guion hasta 74,1 %: es una **escena escrita a propósito**, no un hallazgo |
| Comentario `# nosec` mal ubicado: bandit seguía reportando | bandit | Se movió a la línea correcta |
| Etiquetas del diagrama que se solapaban | Revisión visual de la imagen | Se recolocaron |
| «100 %» partido en dos líneas en una lámina; notas del orador a ~192 palabras por minuto | Revisión visual y cálculo del ritmo | Espacio sin corte; notas recortadas a ~122 ppm |
| Prueba circular (comparaba un resultado contra sí mismo) en `test_api.py` | Relectura del código al ver que no podía fallar | Se reemplazó por una prueba que sí puede fallar |
| Línea de 101 caracteres tras refactorizar la CLI | ruff | Se partió |
| La tabla de la CLI en `api.md` no coincidía con las banderas reales | Se comparó con el parser (`build_parser`) | Se corrigió |
| `business-rules.md` decía que todos los agentes escriben en su carpeta; tres escriben un documento fijo | Se leyó `agents.py` | Se corrigió en dos documentos |

Límites del entorno que condicionaron el trabajo: el token de `gh` no sirve para GraphQL (se usó la API REST) y el modo automático bloqueó fusionar PR con la cuenta de Angel hasta que él lo pidió de forma expresa (16 de diciembre).

## 6. Qué está medido y qué no

| Medido (y reproducible) | No medido |
|---|---|
| 134 pruebas, 98,37 % de cobertura, ruff y bandit en 0 (CI en cada PR) | Latencia y tokens **reales** con Claude: la demo usa respuestas pregrabadas |
| La demo reproduce 11 llamadas, 22 evaluaciones de gates, 3 fallos y 5 defectos | Tiempo de desarrollo **manual** de la misma API (la línea base está vacía) |
| El proyecto generado tiene 42 pruebas y 100 % de cobertura | Cualquier **aceleración**: el repositorio no afirma ninguna |

Las respuestas del cassette fueron **escritas por el agente** para ejercitar los gates; no son salida de la API. Lo que la demo prueba es que **los gates y los tres mecanismos de corrección funcionan** ante defectos reales (lint, cobertura, requisito sin implementar), no que un modelo real los genere o los corrija. Seguimiento en el issue #11.

## 7. Cómo se armó el historial de este repositorio

- **El código existía antes del repositorio.** Se escribió el 1 de diciembre y se entregó como `.zip`; el 14 de diciembre se organizó en pull requests por capas (núcleo → gates → agentes → orquestador → CLI → MCP → specs). Las fechas de los commits son las **reales de la subida** (14 de diciembre), no el orden en que se escribió el código. Solo el servidor MCP, las specs y el contexto para agentes se escribieron en ese orden ese día. No se alteró ninguna fecha.
- **Identificación de commits:** los del agente llevan el prefijo `[agent:<rol>]`, autor `Claude` y los trailers `Co-Authored-By` y `Claude-Session`. Los de una persona llevan `[human]`. **Hasta ahora no hay ningún commit de una persona en el historial**: el primero será el de las notas del director (issue #13). Las fusiones #14 a #23 las hizo el agente con el token de Angel y su mensaje lo dice.
- **Issues y PR:** los redactó el agente, pero se publican con la cuenta de Angel (es la que autoriza el acceso). Cada cuerpo lo dice en su primera línea.
- **Fusión:** los PR estaban **apilados** (cada rama parte de la anterior) y se fusionaron **en orden**, #14 → #23, el 16 de diciembre. Los fusionó el agente con el token de Angel y por orden expresa suya, con la CI en verde en cada uno. **No son revisión humana**: la revisión de Angel quedará registrada, cuando la haga, en `docs/director-notes.md`.

### Mapa de issues, PR y commits

| Issue | PR | Rama | Commits |
|---|---|---|---|
| #1 Núcleo | #14 | `feat/nucleo` | 4 |
| #2 Quality gates | #15 | `feat/gates` | 2 |
| #3 Agentes | #16 | `feat/agentes` | 2 |
| #4 Orquestador y métricas | #17 | `feat/orquestador-metricas` | 2 |
| #5 CLI y demo | #18 | `feat/cli-demo` | 5 |
| #6 Workflow de corrida real | #19 | `ci/corrida-real` | 1 |
| #7 Servidor MCP | #20 | `feat/servidor-mcp` | 2 |
| #8 Specs y diagramas | #21 | `docs/specs-diagramas` | 5 |
| #9 Contexto para agentes | #22 | `docs/contexto-agentes` | 2 |
| #10 AI log y README | #23 | `docs/ai-log-readme` | 2 |
| #11 Medición real (pendiente) | — | — | — |
| #12 Aislamiento en contenedor (pendiente) | — | — | — |
| #13 Notas del director (para Angel) | — | — | — |

## 8. Conceptos de IA aplicados en el proyecto

| Concepto | Dónde se aplica |
|---|---|
| Sistema multiagente con roles definidos y humano como director | 6 agentes + aprobación humana opcional ([agents-roles.md](agents-roles.md)) |
| Abstracción de LLM intercambiable | `LLMClient` con Claude (API) y Replay |
| Ingeniería de prompts con plantillas en Markdown | `agentforge/prompts/*.md` |
| Salida estructurada y validación | Bloques `<file>`, JSON del revisor, rutas validadas |
| Uso de herramientas y retroalimentación | ruff, bandit y pytest como gates; su salida vuelve al agente |
| Evaluación y métricas | Métricas por intento, defectos por gate, informe |
| **MCP** | Servidor `agentforge-mcp` con 4 herramientas |
| **Skills / Markdowns** | `skills/agentforge-check/SKILL.md`, `AGENTS.md`, `CLAUDE.md` |
| Seguridad frente a salida no confiable | Escritura atómica, entorno sin secretos, raíz acotada en MCP |
| CI/CD | GitHub Actions: calidad, demo y corrida real manual |

**Pendiente (Angel):** relacionar estos conceptos con los 16 laboratorios del semestre. El agente no tiene el listado de los laboratorios y no lo inventó.
