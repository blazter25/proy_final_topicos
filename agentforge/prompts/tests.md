## Especificación de requisitos

{{requirements_doc}}

## Código a probar (app/)

{{code}}

## Pruebas existentes (tests/)

{{existing_tests}}

## Tarea

Escribe (o completa) la suite de pruebas con pytest y `fastapi.testclient.TestClient` para verificar CADA criterio de aceptación de las historias de usuario: caso feliz, validaciones y errores.

Exigencias verificables automáticamente:
- Cobertura de líneas de `app/` de al menos {{min_coverage}} %.
- Todas las pruebas deben pasar contra el código tal como está; no modifiques `app/`.
- Usa fixtures en `tests/conftest.py` (por ejemplo, un `client` y limpieza del estado entre pruebas) y `pytest.mark.parametrize` para las validaciones.
- Para fechas usa valores relativos a `date.today()` (nunca fechas fijas que caduquen).
- Líneas de máximo 100 caracteres, imports ordenados (isort), sin imports sin usar.
- Si ya existen pruebas, conserva las que sirven y devuelve solo los archivos nuevos o modificados (completos).

## Formato de salida (obligatorio)

Solo rutas dentro de `tests/`. Cada archivo en un bloque sin cercas de markdown dentro:

<file path="tests/ejemplo.py">
contenido completo del archivo
</file>
