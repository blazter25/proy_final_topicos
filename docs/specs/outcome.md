# AgentForge — Problema y Outcome

> Documento entregado en la tarea «Outcome + Arquitectura» (1 de diciembre) y vigente. Lo que cambió en la implementación final está en [architecture.md](architecture.md#qué-cambió-respecto-al-diseño-original).

## Problema
Desarrollar software con calidad toma mucho tiempo porque cada etapa del ciclo (requisitos, diseño, código, pruebas, revisión y entrega) se hace a mano y en secuencia. Usar IA generativa solo como un "chat que escribe código" acelera una etapa, pero traslada el riesgo: código sin pruebas, requisitos que no se cumplen y fallos de seguridad que se descubren tarde. El usuario queda atrapado entre **ir rápido** o **entregar con calidad**.

## Usuario
Desarrolladores y equipos pequeños de software (incluidos estudiantes) que necesitan convertir un requerimiento en un proyecto entregable sin sacrificar calidad.

## Outcome (resultado que queremos conseguir)
El usuario escribe un requerimiento en lenguaje natural y obtiene, con mínima intervención, un **proyecto listo para integrar**: historias de usuario con criterios de aceptación, diseño técnico, código, pruebas, revisión, documentación y CI/CD en GitHub Actions. Todo queda **verificado automáticamente** antes de entregarse, con aprobación humana opcional en cada etapa.

## Cómo sabremos que se logró (criterios de éxito)
- Cobertura de pruebas ≥ 80 % y todas las pruebas pasando.
- 0 violaciones de lint (ruff) y 0 hallazgos de seguridad medios o altos (bandit).
- Cada criterio de aceptación trazado a código y pruebas por el agente revisor.
- Los defectos que aparecen en el camino los detectan y corrigen los controles automáticos, no el usuario (se reporta cuántos).
- Tiempo de desarrollo medido contra una línea base manual del mismo requerimiento.

## Alcance
- **Incluye:** 6 agentes de IA (requisitos, diseño, código, pruebas, revisión y entrega), 8 controles de calidad automáticos, métricas e informe, y un caso de demostración: API REST de gestión de tareas (FastAPI).
- **Se añadió en la versión final:** servidor MCP para usar los gates desde clientes de IA, y archivos de contexto para agentes (`AGENTS.md`, skill).
- **No incluye:** despliegue a producción ni interfaz gráfica.
