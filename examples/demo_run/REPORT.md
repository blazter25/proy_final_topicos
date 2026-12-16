# Informe de corrida AgentForge — `demo_run`

- **Resultado:** ✅ exitosa
- **Proveedor / modelo:** replay / replay
- **Duración total:** 4.054 s (máquina: 4.054 s, espera de aprobación humana: 0.0 s)
- **Llamadas al LLM:** 11 — tokens entrada/salida: 0 / 0
- **Retrabajos por revisión:** 1
- **Etapas aprobadas al primer intento:** 67 %

## Etapas

| Etapa | Visita | Intentos | Tiempo (s) | Resultado |
|---|---|---|---|---|
| Requisitos | 1 | 1 | 0.0 | ok |
| Diseño | 1 | 1 | 0.0 | ok |
| Código | 1 | 2 | 0.27 | ok |
| Pruebas | 1 | 2 | 2.32 | ok |
| Revisión | 1 | 1 | 0.0 | rework |
| Código | 2 | 1 | 0.23 | ok |
| Pruebas | 2 | 1 | 1.23 | ok |
| Revisión | 2 | 1 | 0.0 | ok |
| Entrega | 1 | 1 | 0.01 | ok |

## Defectos detectados automáticamente por los quality gates

**5 defectos** detectados en 3 evaluaciones fallidas (de 22) y corregidos antes de la entrega.

| Gate | Evaluaciones | Fallidas | Defectos |
|---|---|---|---|
| requisitos | 1 | 0 | 0 |
| diseño | 1 | 0 | 0 |
| sintaxis | 6 | 0 | 0 |
| lint | 6 | 1 | 2 |
| seguridad | 2 | 0 | 0 |
| pruebas | 3 | 1 | 1 |
| revisión | 2 | 1 | 2 |
| entrega | 1 | 0 | 0 |

## Calidad del producto final

- Pruebas: 42 (todas pasan) — cobertura 100.0 %
- Lint (ruff): 0 violaciones
- Seguridad (bandit): alto 0, medio 0, bajo 0
- Revisión final: alto 0, medio 0, bajo 2
- Historias de usuario: 6 — endpoints diseñados: 6
