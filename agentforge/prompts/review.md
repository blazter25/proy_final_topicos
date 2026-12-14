## Especificación de requisitos

{{requirements_doc}}

## Diseño técnico

{{design_doc}}

## Código (app/)

{{code}}

## Pruebas (tests/)

{{tests}}

## Resultado de los controles automáticos

{{quality_report}}

## Tarea

Eres el revisor de código. Verifica, criterio por criterio, que el código implementa TODAS las historias de usuario (trazabilidad requisitos → código → pruebas) y busca defectos de corrección, validación, manejo de errores, seguridad y mantenibilidad.

Severidades:
- `high`: un criterio de aceptación no está implementado, o hay un defecto de corrección o seguridad. Bloquea la entrega y el código vuelve a la etapa de código.
- `medium`: riesgo real pero no bloqueante.
- `low`: mejora menor o sugerencia.

Sé concreto: cada hallazgo indica archivo, requisito afectado y una sugerencia accionable. No reportes hallazgos `high` que no puedas señalar en el código. Si todo se cumple, aprueba.

## Formato de salida (obligatorio)

Responde SOLO con un bloque JSON válido:

```json
{
  "verdict": "approve | changes_requested",
  "summary": "resumen en una o dos frases",
  "findings": [
    {
      "severity": "high | medium | low",
      "file": "app/archivo.py",
      "line": null,
      "requirement": "HU-01",
      "message": "qué está mal",
      "suggestion": "cómo corregirlo"
    }
  ],
  "traceability": {"HU-01": "ok | partial | missing"}
}
```

`verdict` debe ser `changes_requested` si existe al menos un hallazgo `high`.
