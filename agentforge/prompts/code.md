## Especificación de requisitos

{{requirements_doc}}

## Diseño técnico

{{design_doc}}

## Código existente en app/

{{existing_code}}

## Tarea

{{mode}}

## Formato de salida (obligatorio)

Devuelve cada archivo en un bloque como este, sin cercas de markdown dentro del bloque:

<file path="app/ejemplo.py">
contenido completo del archivo
</file>

Restricciones técnicas que se verificarán automáticamente:
- Solo rutas dentro de `app/` (incluye `app/__init__.py`). El paquete se importa como `app` (por ejemplo, `from app.models import Task`).
- Python 3.11+, FastAPI y Pydantic v2. Anotaciones de tipos en todas las funciones, docstrings breves.
- Líneas de máximo 100 caracteres. Imports ordenados (isort) y sin imports ni variables sin usar. Usa `datetime.UTC` en vez de `timezone.utc`.
- Sin hallazgos de seguridad de bandit nivel medio o alto (nada de `eval`, `exec`, `shell=True`, secretos en el código, etc.).
- No uses `Query(...)` ni `Depends(...)` como valor por defecto; usa `Annotated[...]`.
- Implementa todos los criterios de aceptación de las historias de usuario, no solo el caso feliz.
