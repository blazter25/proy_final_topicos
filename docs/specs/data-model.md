# Modelo de datos

AgentForge **no usa base de datos**: es una herramienta de línea de comandos y su estado es (a) objetos
en memoria durante la corrida y (b) archivos en disco (`metrics.json`, documentos y código del proyecto
generado). El modelo de datos son esas entidades y su serialización.

## Diagrama entidad-relación

```mermaid
erDiagram
    CONFIG ||--o{ PIPELINE : "parametriza"
    PIPELINE ||--|| PIPELINE_CONTEXT : "comparte"
    PIPELINE ||--|{ STAGE : "ejecuta en orden"
    STAGE ||--|| AGENT : "usa"
    STAGE ||--|{ GATE : "se verifica con"
    AGENT }o--|| LLM_CLIENT : "llama a"
    LLM_CLIENT ||--o{ LLM_RESPONSE : "devuelve"
    PIPELINE ||--|| RUN_METRICS : "registra"
    RUN_METRICS ||--|{ STAGE_RECORD : "contiene"
    STAGE_RECORD ||--|{ ATTEMPT_RECORD : "contiene"
    ATTEMPT_RECORD ||--o{ GATE_RESULT : "incluye"

    CONFIG {
        float min_coverage "80.0"
        int min_tests "5"
        int min_user_stories "3"
        int min_endpoints "3"
        int max_attempts "3"
        int max_rework_rounds "2"
        int gate_timeout_s "180"
        int max_tokens "12000"
        string model "AGENTFORGE_MODEL"
    }
    PIPELINE_CONTEXT {
        string requirement
        path workdir
        dict docs "requirements, design, review"
        dict gate_metrics "última evaluación aprobada por gate"
    }
    STAGE {
        string name "requirements..delivery"
        int max_attempts
        string on_rework "etapa a la que vuelve"
    }
    AGENT {
        string name
        string kind "files, markdown, json"
        tuple allowed "rutas que puede escribir"
    }
    LLM_RESPONSE {
        string text
        int input_tokens
        int output_tokens
        float latency_s
        string model
    }
    GATE_RESULT {
        string name
        bool passed
        string summary
        string details
        dict metrics
        float duration_s
        bool rework
    }
    RUN_METRICS {
        string run_id
        string started_at
        string provider "anthropic o replay"
        string model
        bool success
        string failed_stage
        string error
        float total_duration_s
        int reworks
    }
    STAGE_RECORD {
        string name
        int visit "mayor a 1 es retrabajo"
        string status "ok, failed, rework"
    }
    ATTEMPT_RECORD {
        int attempt
        float duration_s
        float llm_latency_s
        float approval_s
        int input_tokens
        int output_tokens
        bool passed
        string note
    }
```

## Entidades (código)

| Entidad | Definición | Vida |
|---|---|---|
| `Config` | `agentforge/context.py`, `@dataclass(frozen=True)` | inmutable durante la corrida |
| `PipelineContext` | `agentforge/context.py` | una por corrida; acumula los documentos de cada etapa |
| `LLMResponse`, `LLMClient` | `agentforge/llm.py`; `AnthropicClient` y `ReplayClient` implementan `complete(stage, system, prompt)` | una respuesta por llamada |
| `GateContext`, `GateResult` | `agentforge/gates.py` | una por evaluación de gate |
| `Stage`, `StageOutcome`, `ApprovalDecision` | `agentforge/orchestrator.py` | una `Stage` por etapa; las otras dos por decisión |
| `AttemptRecord`, `StageRecord`, `RunMetrics` | `agentforge/metrics.py` | se serializan a `metrics.json` |

## Persistencia en archivos

```
runs/<corrida>/
├── metrics.json        RunMetrics + resumen (esquema abajo)
├── REPORT.md           informe legible generado desde metrics.json
├── run.log             registro de la corrida
└── project/            proyecto generado
    ├── app/  tests/    código y pruebas (agentes de código y pruebas)
    ├── docs/           requirements.md, design.md, review.json
    └── README.md  requirements.txt  Dockerfile  .github/workflows/ci.yml
```

### `metrics.json`

```json
{
  "run_id": "demo_run", "started_at": "ISO-8601", "provider": "replay", "model": "…",
  "requirement": "…", "success": true, "failed_stage": "", "error": "",
  "total_duration_s": 0.0, "reworks": 1,
  "stages": [
    { "name": "requirements", "visit": 1, "status": "ok",
      "attempts": [ { "attempt": 1, "duration_s": 0.0, "llm_latency_s": 0.0, "approval_s": 0.0,
                      "input_tokens": 0, "output_tokens": 0, "passed": true, "note": "",
                      "gates": [ { "name": "requisitos", "passed": true, "summary": "…",
                                   "details": "", "metrics": {"issues": 0}, "duration_s": 0.0,
                                   "rework": false } ] } ] }
  ],
  "summary": { "llm_calls": 11, "gate_evaluations": 22, "gate_failures": 3, "defects_caught": 5,
               "first_try_pass_rate": 0.67, "by_gate": {}, "final": {} }
}
```

Los valores de esta muestra son los de la corrida de la demo (`examples/demo_run/metrics.json`); los
tiempos y tokens son `0.0`/`0` porque el proveedor `replay` no llama a ningún modelo (BR-41).

### `cassette.json` (proveedor replay)

```json
{ "sequence": { "requirements": ["requirements_1.txt"], "code": ["code_1.txt", "code_2.txt"] } }
```

Cada etapa lista, en orden, los archivos de respuesta que se entregan en cada llamada. Si una etapa
pide más respuestas de las que hay, `ReplayClient` lanza `LLMError`.

### `docs/review.json`

Contrato del revisor (ver [api.md](api.md) §4). Validado por `parse_review`: `verdict` ∈
{`approve`, `changes_requested`}; `findings[].severity` ∈ {`high`, `medium`, `low`}; `message` obligatorio.

## Reglas de integridad

- Una `StageRecord` con `visit` > 1 solo existe si hubo retrabajo (`RunMetrics.reworks` ≥ 1).
- `defects_caught` es el total de `metrics.issues` de las evaluaciones de gate **fallidas**.
- `success = true` implica `failed_stage = ""` y `error = ""`.
- Las rutas escritas por un agente siempre quedan dentro de su `allowed` (BR-02, BR-30).
