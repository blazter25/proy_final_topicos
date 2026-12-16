## Diseño técnico

{{design_doc}}

## Código (app/)

{{code}}

## Pruebas (tests/)

{{tests}}

## Tarea

Prepara la entrega del proyecto: documentación y automatización de CI/CD. Genera estos archivos:

1. `README.md` (en español): descripción, requisitos, instalación, cómo ejecutar el servidor (uvicorn), tabla de endpoints con ejemplos `curl`, cómo correr pruebas, lint y análisis de seguridad. Mínimo 10 líneas.
2. `requirements.txt`: TODAS las dependencias de terceros que importan `app/` y `tests/` (incluye `pydantic`, `fastapi`, `uvicorn`, `httpx`, `pytest`, `pytest-cov`, `ruff` y `bandit`).
3. `.github/workflows/ci.yml`: workflow de GitHub Actions que, en cada push y pull request, instala dependencias y ejecuta `ruff check`, `bandit -r app` (falla con severidad media/alta) y `pytest --cov=app --cov-fail-under={{min_coverage}}`. Debe ser YAML válido con la clave `jobs`.
4. `Dockerfile`: imagen `python:3.12-slim` que instala las dependencias y arranca la API con uvicorn en el puerto 8000.

## Formato de salida (obligatorio)

Solo estas rutas: `README.md`, `requirements.txt`, `Dockerfile` y `.github/workflows/ci.yml`. Cada archivo en un bloque sin cercas de markdown dentro:

<file path="README.md">
contenido completo
</file>
