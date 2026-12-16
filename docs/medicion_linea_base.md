# Cómo medir AgentForge contra el desarrollo manual

El objetivo del proyecto es acelerar el ciclo de desarrollo **sin sacrificar calidad**. Eso se demuestra con dos comparaciones sobre el **mismo requerimiento** (`agentforge/demo/requirement.txt`, la Task API):

| Dimensión | Cómo se mide en AgentForge | Cómo se mide en la línea base manual |
|---|---|---|
| Tiempo | `metrics.json` → `summary.machine_time_s` (excluye la espera de aprobación humana) y tiempo por etapa | Cronómetro por fase, en minutos |
| Calidad del producto | Cobertura, nº de pruebas, violaciones de lint, hallazgos de seguridad (gates) | `agentforge check manual/` aplica **exactamente los mismos** controles |
| Defectos atrapados antes de entregar | `summary.defects_caught` (lint + pruebas + revisión) | (opcional) Anota cuántos defectos encontraste al correr `agentforge check` sobre tu primera versión |

> Importante: los tiempos de una corrida `--provider replay` **no son comparables**, porque no hay latencia real del modelo. La comparación válida usa `--provider anthropic`.

## Procedimiento

1. **Corridas con Claude** (repite 3 veces y usa la mediana, porque el modelo no es determinista):

   ```bash
   export ANTHROPIC_API_KEY=...
   for i in 1 2 3; do
     agentforge run --provider anthropic \
       --requirement agentforge/demo/requirement.txt --out runs/live-$i
   done
   ```

2. **Línea base manual.** Desarrolla tú mismo la Task API a partir del mismo requerimiento, en una carpeta `manual/` con `app/` y `tests/` (misma estructura que el proyecto generado). Cronometra cada fase en minutos: requisitos, diseño, código, pruebas, revisión (tu propia revisión del código) y entrega (README, `requirements.txt`, CI). Si usas un asistente de IA en el proceso manual, anótalo: cambia lo que se está comparando.

3. **Calidad de la versión manual**, con los mismos gates:

   ```bash
   agentforge check manual/
   ```

   Imprime `coverage`, `tests_total`, `lint_issues` y `security_issues` (los mismos nombres que usa la plantilla).

4. **Completa** `benchmarks/baseline_manual.json` con los minutos y los valores de calidad.

5. **Genera la comparación:**

   ```bash
   agentforge report runs/live-2 --baseline benchmarks/baseline_manual.json --output runs/live-2/COMPARACION.md
   ```

   (`live-2` es la corrida mediana en tiempo.) El informe calcula la aceleración solo si la línea base está completa y la corrida no fue `replay`.

## Reglas para que la comparación sea válida

- Mismo requerimiento, mismos umbrales (cobertura ≥ 80 %, ruff y bandit con la misma configuración) y mismas herramientas de verificación en ambos lados.
- El tiempo humano de revisión/aprobación se excluye del tiempo de máquina (`approval_wait_s`) y se reporta aparte; si usas `--approve interactive`, súmalo explícitamente al tiempo de AgentForge.
- Reporta el rango de las 3 corridas, no solo la mejor.
- Reporta también el costo en tokens (`summary.input_tokens` / `output_tokens`): acelerar no es gratis.
- Una sola tarea (la Task API) es una muestra pequeña: no extrapoles el resultado a otros tipos de proyecto sin repetir la medición.
