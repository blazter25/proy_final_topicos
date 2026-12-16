# Especificación de requisitos

## Alcance

API REST para gestionar tareas personales de un único usuario, sin autenticación. Incluye crear, listar (con filtros), consultar, actualizar parcialmente y eliminar tareas, validación de datos y una ruta de salud. Los datos viven en memoria: no hay persistencia entre reinicios. Decisiones de alcance: los estados son `todo`, `in_progress` y `done`; "hoy" cuenta como fecha límite válida; no hay paginación ni ordenamiento configurable (el listado se ordena por id).

## Historias de usuario

### HU-01 — Crear una tarea
Como usuario quiero crear una tarea con título, descripción, estado, prioridad y fecha límite para registrar lo que tengo pendiente.

**Criterios de aceptación**
- Dado un título válido (1 a 100 caracteres, sin contar espacios en los extremos), cuando envío `POST /tasks`, entonces se crea la tarea con estado `todo`, prioridad 3 si no indiqué otra, y la API responde `201` con el `id` asignado.
- Dado un título vacío, compuesto solo de espacios o de más de 100 caracteres, cuando envío `POST /tasks`, entonces la API responde `422`.
- Dada una prioridad fuera del rango 1 a 5 o un estado distinto de `todo`, `in_progress` o `done`, cuando envío `POST /tasks`, entonces la API responde `422`.
- Dada una fecha límite anterior a la fecha de hoy, cuando envío `POST /tasks`, entonces la API responde `422` con un mensaje que indica que la fecha no puede estar en el pasado.

### HU-02 — Listar y filtrar tareas
Como usuario quiero ver mis tareas y filtrarlas por estado y por prioridad para enfocarme en lo importante.

**Criterios de aceptación**
- Dado que existen tareas, cuando envío `GET /tasks`, entonces la API responde `200` con todas las tareas ordenadas por `id` ascendente (lista vacía si no hay ninguna).
- Dado el parámetro `status`, cuando envío `GET /tasks?status=done`, entonces solo se devuelven las tareas con ese estado.
- Dado el parámetro `priority`, cuando envío `GET /tasks?priority=5`, entonces solo se devuelven las tareas con esa prioridad; ambos filtros pueden combinarse.
- Dado un valor inválido en un filtro (estado desconocido o prioridad fuera de 1 a 5), cuando envío `GET /tasks`, entonces la API responde `422`.

### HU-03 — Consultar una tarea
Como usuario quiero consultar una tarea por su id para ver su detalle.

**Criterios de aceptación**
- Dado el id de una tarea existente, cuando envío `GET /tasks/{id}`, entonces la API responde `200` con todos los campos de la tarea, incluidos `created_at` y `updated_at`.
- Dado el id de una tarea inexistente, cuando envío `GET /tasks/{id}`, entonces la API responde `404` con un mensaje claro.

### HU-04 — Actualizar parcialmente una tarea
Como usuario quiero modificar solo algunos campos de una tarea para mantenerla al día sin reenviarla completa.

**Criterios de aceptación**
- Dado el id de una tarea existente y un subconjunto de campos válidos, cuando envío `PATCH /tasks/{id}`, entonces solo esos campos cambian, `updated_at` se actualiza y la API responde `200` con la tarea resultante.
- Dado un valor inválido (título vacío o nulo, prioridad fuera de rango, estado desconocido, campos no reconocidos o una fecha límite en el pasado), cuando envío `PATCH /tasks/{id}`, entonces la API responde `422` y la tarea no cambia.
- Dada una descripción o fecha límite con valor `null`, cuando envío `PATCH /tasks/{id}`, entonces ese campo opcional se borra.
- Dado el id de una tarea inexistente, cuando envío `PATCH /tasks/{id}`, entonces la API responde `404`.

### HU-05 — Eliminar una tarea
Como usuario quiero eliminar una tarea que ya no necesito para mantener limpia mi lista.

**Criterios de aceptación**
- Dado el id de una tarea existente, cuando envío `DELETE /tasks/{id}`, entonces la API responde `204` sin cuerpo y la tarea deja de aparecer en el listado y en `GET /tasks/{id}`.
- Dado el id de una tarea inexistente, cuando envío `DELETE /tasks/{id}`, entonces la API responde `404`.

### HU-06 — Verificar el estado del servicio
Como operador quiero una ruta de salud para saber que el servicio está arriba.

**Criterios de aceptación**
- Dado que el servicio está en ejecución, cuando envío `GET /health`, entonces la API responde `200` con el cuerpo `{"status": "ok"}`.
- Dado que se consulta la ruta de salud, cuando no existen tareas ni autenticación, entonces la respuesta no depende del estado de los datos.

## Requisitos no funcionales

- Tecnología: Python 3.11 o superior, FastAPI y Pydantic v2, con almacenamiento en memoria seguro para uso concurrente básico.
- Calidad: cobertura de pruebas de al menos 80 %, `ruff` sin violaciones y `bandit` sin hallazgos de severidad media o alta.
- Contrato: todas las respuestas son JSON salvo el `204`; los errores de validación usan el formato estándar de FastAPI (`422`) y los de recurso inexistente devuelven `{"detail": "..."}`.
- Entrega: documentación de uso, `requirements.txt`, `Dockerfile` y un pipeline de integración continua en GitHub Actions.
