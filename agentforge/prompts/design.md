## Especificación de requisitos

{{requirements_doc}}

## Tarea

Diseña la solución técnica que cumple TODAS las historias de usuario. Produce un documento markdown en español con esta estructura:

```
# Diseño técnico

## Arquitectura
(descripción por capas y responsabilidades; stack: Python 3.11+, FastAPI, Pydantic v2, almacenamiento en memoria)

## Diagrama
(un bloque ```mermaid con un flowchart o diagrama de componentes)

## Modelo de datos
(campos, tipos, restricciones y valores por defecto de cada entidad)

## Endpoints
| Método | Ruta | HU | Descripción | Respuestas |
|---|---|---|---|---|
| POST | /tasks | HU-01 | ... | 201, 422 |
(una fila por endpoint; el método y la ruta van en celdas separadas)

## Decisiones de diseño
(3-5 decisiones con su justificación: validación, manejo de errores, concurrencia, etc.)

## Estructura de archivos
(árbol de app/ con la responsabilidad de cada archivo)

## Trazabilidad
| HU | Componentes que la implementan |
|---|---|
```

Reglas obligatorias:
- Referencia CADA historia (HU-xx) al menos en la tabla de trazabilidad.
- La tabla de endpoints debe tener una fila por operación, con método HTTP y ruta en columnas separadas.
- El código vivirá en `app/` (paquete `app`) y las pruebas en `tests/`.

Responde solo con el documento markdown.
