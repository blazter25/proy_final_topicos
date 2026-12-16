---
name: agentforge-check
description: Verifica un proyecto Python con los quality gates de AgentForge (ruff, bandit, pytest con cobertura) y explica qué falló. Úsala cuando pidan revisar la calidad de un proyecto con app/ y tests/, o comparar código generado contra una versión manual.
---

# Verificar un proyecto con AgentForge

## Cuándo usarla
- El usuario quiere saber si un proyecto Python (carpetas `app/` y `tests/`) cumple lint, seguridad y cobertura.
- Hay que comparar la calidad de código generado por IA contra una versión hecha a mano.
- Se quiere ver cómo funciona el pipeline sin gastar tokens (demo offline).

## Pasos
1. **Confía en el proyecto antes de ejecutarlo.** El gate de pruebas corre `pytest` sobre el código: es ejecución de código. Si no es de confianza, hazlo en un contenedor.
2. Verificar:
   - Con el servidor MCP `agentforge` conectado: herramienta `check_project` con `project_path` (relativo a la raíz configurada en `AGENTFORGE_MCP_ROOT`) y, si hace falta, `min_coverage`.
   - Sin MCP: `agentforge check <ruta> --min-coverage 80` (imprime JSON y sale con código 1 si algo falla).
3. Interpretar el resultado: `coverage` (objetivo ≥ 80), `tests_total` (≥ 5), `lint_issues` y `security_issues` (objetivo 0). El detalle por gate está en `gates`.
4. Para ver el pipeline completo sin red: `run_demo` (MCP) o `agentforge demo --out <carpeta>`, y luego `get_report` o `REPORT.md`.

## Qué decir (y qué no)
- Informa los números medidos tal cual; no los redondees a favor.
- La demo usa respuestas **pregrabadas**: sus tiempos y tokens son 0 y no demuestran velocidad. No afirmes aceleración sin una línea base manual medida (`docs/medicion_linea_base.md`).
- `check_project` no corrige nada: solo mide. Para corregir, edita el código y vuelve a verificar.
