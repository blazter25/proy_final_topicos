## Requerimiento del cliente

{{requirement}}

## Tarea

Convierte el requerimiento en una especificación verificable. Produce un documento markdown en español con EXACTAMENTE esta estructura:

```
# Especificación de requisitos

## Alcance
(2-4 líneas: qué incluye y qué NO incluye)

## Historias de usuario

### HU-01 — Título corto
Como <rol> quiero <acción> para <beneficio>.

**Criterios de aceptación**
- Dado ... cuando ... entonces ... (incluye códigos HTTP y mensajes esperados)
- ...

### HU-02 — ...
(continúa)

## Requisitos no funcionales
- ...
```

Reglas obligatorias:
- Numera las historias con el formato `HU-01`, `HU-02`, ... en encabezados `###`.
- Mínimo {{min_stories}} historias; cada una con al menos 2 criterios de aceptación medibles (no ambiguos, con valores concretos: rangos, longitudes, códigos de respuesta).
- Cubre el caso feliz, las validaciones y los errores (por ejemplo, recurso inexistente).
- Los requisitos no funcionales deben incluir la tecnología (Python 3.11+, FastAPI, almacenamiento en memoria) y la calidad exigida (cobertura de pruebas mínima, lint y seguridad sin hallazgos).
- Si el requerimiento es ambiguo, toma una decisión razonable y regístrala en «Alcance».

Responde solo con el documento markdown.
