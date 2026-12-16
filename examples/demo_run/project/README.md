# Task Manager API

API REST para gestionar tareas personales, construida con FastAPI y Pydantic v2. Los datos viven en memoria (se pierden al reiniciar).

## Requisitos

- Python 3.11 o superior

## Instalación

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Ejecutar el servidor

```bash
uvicorn app.main:app --reload
```

La documentación interactiva queda en `http://localhost:8000/docs`.

## Endpoints

| Método | Ruta | Descripción | Respuestas |
|---|---|---|---|
| GET | `/health` | Verificación de salud | 200 |
| POST | `/tasks` | Crear tarea | 201, 422 |
| GET | `/tasks?status=&priority=` | Listar con filtros opcionales | 200, 422 |
| GET | `/tasks/{id}` | Consultar una tarea | 200, 404 |
| PATCH | `/tasks/{id}` | Actualizar campos enviados | 200, 404, 422 |
| DELETE | `/tasks/{id}` | Eliminar una tarea | 204, 404 |

Reglas: `title` de 1 a 100 caracteres; `status` en `todo`, `in_progress`, `done`; `priority` de 1 a 5 (por defecto 3); `due_date` no puede estar en el pasado.

## Ejemplos

```bash
curl -X POST localhost:8000/tasks -H "Content-Type: application/json" \
  -d '{"title": "Preparar informe", "priority": 4, "due_date": "2999-12-31"}'
curl "localhost:8000/tasks?status=todo&priority=4"
curl -X PATCH localhost:8000/tasks/1 -H "Content-Type: application/json" -d '{"status": "done"}'
curl -X DELETE localhost:8000/tasks/1
```

## Calidad

```bash
ruff check app tests --select E,F,W,I,B,UP --line-length 100
bandit -r app -ll
pytest --cov=app --cov-fail-under=80
```

## Docker

```bash
docker build -t task-api .
docker run -p 8000:8000 task-api
```

La integración continua en `.github/workflows/ci.yml` ejecuta estos mismos controles en cada push y pull request.
