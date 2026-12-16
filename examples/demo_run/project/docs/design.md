# Diseño técnico

## Arquitectura

Aplicación en tres capas, todas dentro del paquete `app`:

- **API (`app/main.py`)**: rutas FastAPI, traducción de resultados a códigos HTTP (`201`, `204`, `404`) y manejo de errores.
- **Modelos (`app/models.py`)**: esquemas Pydantic v2 que validan la entrada (`TaskCreate`, `TaskUpdate`) y describen la salida (`Task`), más el enum `Status`.
- **Repositorio (`app/repository.py`)**: almacenamiento en memoria con un `dict` protegido por un `Lock`; no conoce HTTP.

Stack: Python 3.11+, FastAPI, Pydantic v2, pytest. No hay base de datos ni autenticación.

## Diagrama

```mermaid
flowchart LR
    Client([Cliente HTTP]) --> API["app/main.py<br/>rutas FastAPI"]
    API -->|valida| Models["app/models.py<br/>TaskCreate · TaskUpdate · Task"]
    API -->|CRUD| Repo["app/repository.py<br/>TaskRepository (memoria + Lock)"]
    Repo --> Store[("dict[int, Task]")]
```

## Modelo de datos

| Campo | Tipo | Restricciones | Por defecto |
|---|---|---|---|
| `id` | int | asignado por el repositorio, autoincremental desde 1 | — |
| `title` | str | 1 a 100 caracteres tras quitar espacios en los extremos | obligatorio |
| `description` | str \| null | máximo 500 caracteres | `null` |
| `status` | enum | `todo`, `in_progress`, `done` | `todo` |
| `priority` | int | 1 a 5 | `3` |
| `due_date` | date \| null | no puede ser anterior a hoy | `null` |
| `created_at` | datetime (UTC) | asignado al crear | — |
| `updated_at` | datetime (UTC) | se actualiza en cada `PATCH` | — |

## Endpoints

| Método | Ruta | HU | Descripción | Respuestas |
|---|---|---|---|---|
| GET | /health | HU-06 | Verificación de salud | 200 |
| POST | /tasks | HU-01 | Crear tarea | 201, 422 |
| GET | /tasks | HU-02 | Listar tareas con filtros `status` y `priority` | 200, 422 |
| GET | /tasks/{task_id} | HU-03 | Consultar una tarea | 200, 404, 422 |
| PATCH | /tasks/{task_id} | HU-04 | Actualización parcial | 200, 404, 422 |
| DELETE | /tasks/{task_id} | HU-05 | Eliminar una tarea | 204, 404, 422 |

## Decisiones de diseño

1. **Validación en los modelos, no en las rutas.** Pydantic rechaza título vacío, prioridad fuera de rango, estados desconocidos y fechas en el pasado, y FastAPI traduce el fallo a `422` de forma uniforme.
2. **`PATCH` con `exclude_unset`.** Solo se aplican los campos enviados; `null` explícito borra `description` y `due_date`, y se rechaza para `title`, `status` y `priority`, que no admiten nulos.
3. **Campos desconocidos prohibidos** (`extra="forbid"`) en `TaskUpdate` para detectar errores de tipeo del cliente.
4. **Repositorio separado y con `Lock`.** Aísla el almacenamiento para poder sustituirlo por una base de datos y evita condiciones de carrera en el contador de ids.
5. **Errores `404` con `detail` explícito** mediante `HTTPException`, un único punto (`_get_or_404`) para no duplicar lógica.

## Estructura de archivos

```
app/
├── __init__.py      # marca el paquete
├── models.py        # esquemas Pydantic y enum Status
├── repository.py    # TaskRepository en memoria
└── main.py          # aplicación FastAPI y rutas
tests/
├── conftest.py      # fixtures: cliente y limpieza del repositorio
└── test_*.py        # pruebas por historia de usuario
```

## Trazabilidad

| HU | Componentes que la implementan |
|---|---|
| HU-01 | `TaskCreate` (validaciones), `POST /tasks`, `TaskRepository.create` |
| HU-02 | `GET /tasks`, `TaskRepository.list_all` |
| HU-03 | `GET /tasks/{task_id}`, `_get_or_404` |
| HU-04 | `TaskUpdate`, `PATCH /tasks/{task_id}`, `TaskRepository.update` |
| HU-05 | `DELETE /tasks/{task_id}`, `TaskRepository.delete` |
| HU-06 | `GET /health` |
