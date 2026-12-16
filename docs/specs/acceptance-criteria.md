# Criterios de aceptación de AgentForge

Formato *Dado / Cuando / Entonces*. Cada criterio apunta a la regla de negocio que lo sustenta
([business-rules.md](business-rules.md)) y a la prueba automática que lo verifica. Se ejecutan todas con
`pytest` (la CI falla si algo se rompe).

## Épicas

| Épica | Historia |
|---|---|
| E1 | Como desarrollador quiero convertir un requerimiento en un proyecto verificado, para entregar con calidad sin hacerlo todo a mano. |
| E2 | Como director quiero controlar el pipeline (aprobar, rechazar, limitar), para no perder la decisión humana. |
| E3 | Como usuario quiero poder verificar cualquier proyecto con los mismos gates, para comparar contra mi versión manual. |
| E4 | Como usuario de un cliente MCP quiero usar los gates como herramientas, para integrarlos en mi flujo con IA. |
| E5 | Como responsable de calidad quiero métricas honestas, para no atribuir al sistema lo que no se midió. |

## E1 — Pipeline con quality gates

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-01 | Dado un cassette válido, cuando corro `agentforge demo`, entonces el pipeline termina con éxito pasando las 6 etapas. | BR-01 | `test_demo_end_to_end_in_replay_mode` |
| AC-02 | Dado un requerimiento con < 3 historias o una historia con < 2 criterios, cuando se evalúa el gate de requisitos, entonces falla y lista cada problema. | BR-10 | `test_requirements_gate_reports_missing_stories_and_criteria` |
| AC-03 | Dado un diseño sin diagrama, sin endpoints suficientes o sin trazar una historia, cuando se evalúa el gate de diseño, entonces falla. | BR-11 | `test_design_gate_flags_missing_diagram_endpoints_and_traceability` |
| AC-04 | Dado código con violaciones de ruff, cuando se evalúa el gate de lint, entonces falla con archivo, línea y regla; con código limpio, pasa. | BR-13 | `test_lint_gate_passes_clean_code_and_reports_violations` |
| AC-05 | Dado código con hallazgos bandit medios o altos, cuando se evalúa el gate de seguridad, entonces falla; con solo hallazgos bajos, pasa. | BR-14 | `test_security_gate_blocks_high_and_medium_findings`, `test_security_gate_allows_low_severity_only` |
| AC-06 | Dado un proyecto con menos de 5 pruebas, cobertura < 80 % o pruebas que fallan, cuando se evalúa el gate de pruebas, entonces falla con el valor medido. | BR-15 | `test_tests_gate_requires_minimum_number_of_tests`, `test_tests_gate_reports_uncovered_lines`, `test_tests_gate_reports_failing_tests` |
| AC-07 | Dado un informe de revisión con un hallazgo `high`, cuando se evalúa el gate de revisión, entonces falla y pide retrabajo aunque el veredicto diga `approve`. | BR-16 | `test_review_gate_treats_high_finding_as_blocking_even_if_verdict_is_approve` |
| AC-08 | Dada una entrega sin README, sin CI válida o con dependencias no declaradas, cuando se evalúa el gate de entrega, entonces falla. | BR-17 | `test_delivery_gate_flags_missing_files`, `test_delivery_gate_flags_undeclared_dependencies_and_bad_ci` |
| AC-09 | Dada una etapa con varios gates, cuando uno falla, entonces los siguientes no se ejecutan. | BR-18 | `test_gates_stop_at_the_first_failure` |

## E1 — Corrección acotada

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-10 | Dado un gate que falla, cuando el agente reintenta, entonces su prompt incluye el diagnóstico concreto del gate. | BR-20 | `test_failed_gate_sends_concrete_feedback_to_the_next_attempt` |
| AC-11 | Dado que se agotan los intentos, cuando el último falla, entonces la corrida termina como fallida en esa etapa (con `--max-attempts 1` falla en lint). | BR-20 | `test_run_fails_after_exhausting_attempts`, `test_demo_with_one_attempt_fails_at_the_lint_gate_and_report_shows_baseline` |
| AC-12 | Dado que el revisor pide cambios, cuando el pipeline reacciona, entonces vuelve a código con los hallazgos y luego continúa. | BR-21 | `test_review_rework_returns_to_code_with_findings_then_continues` |
| AC-13 | Dado un revisor que sigue pidiendo cambios, cuando se superan las vueltas permitidas, entonces la corrida se detiene. | BR-21 | `test_rework_is_bounded_by_max_rework_rounds` |
| AC-14 | Dada una salida del modelo sin bloques `<file>` o con ruta no permitida, entonces cuenta como intento fallido y se reintenta. | BR-23 | `test_malformed_agent_output_counts_as_failed_attempt_and_retries`, `test_files_agent_rejects_paths_outside_its_allowed_area` |

## E2 — Control humano

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-15 | Dado `--approve interactive`, cuando el humano rechaza con un comentario, entonces el agente reintenta con ese comentario y la espera no cuenta como tiempo de máquina. | BR-03, BR-22 | `test_human_rejection_retries_with_comment_and_excludes_wait_from_machine_time` |
| AC-16 | Dado un error del LLM, cuando ocurre, entonces la corrida se aborta con el mensaje y se guarda el estado. | — | `test_llm_error_aborts_run_with_error_message_and_saved_state` |

## E3 — Verificar proyectos ajenos

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-17 | Dado un proyecto con `app/` y `tests/`, cuando corro `agentforge check`, entonces imprime cobertura, pruebas, hallazgos de lint y de seguridad, y el código de salida refleja el veredicto. | BR-13..15 | `test_check_command_runs_gates_on_an_existing_project`, `test_check_command_returns_failure_for_poor_projects_and_missing_directory`, `test_check_project_reports_metrics_and_verdict` |

## E4 — Servidor MCP

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-18 | Dado un cliente MCP conectado, cuando lista herramientas, entonces ve `list_gates`, `check_project`, `run_demo` y `get_report`. | — | `test_server_exposes_the_four_tools` |
| AC-19 | Dada una ruta que sale de la carpeta raíz (`..`, absoluta, enlace simbólico), cuando una herramienta la recibe, entonces devuelve error y no toca nada. | BR-33 | `test_resolve_inside_rejects_paths_that_escape_the_root`, `test_resolve_inside_rejects_symlinks_that_point_outside`, `test_path_escape_is_returned_as_a_tool_error` |
| AC-20 | Dado `run_demo` sobre una carpeta nueva y luego `get_report` y `check_project`, entonces la demo termina con éxito, el informe se lee y el proyecto generado pasa los gates. | — | `test_demo_then_report_over_the_protocol` |

## E5 — Seguridad y medición honesta

| ID | Dado / Cuando / Entonces | Regla | Prueba |
|---|---|---|---|
| AC-21 | Dado un lote de archivos con una ruta peligrosa, cuando se escribe, entonces no se escribe ninguno. | BR-30 | `test_write_files_is_atomic_when_one_path_is_invalid`, `test_validate_path_rejects_dangerous_paths`, `test_write_files_blocks_symlink_escape` |
| AC-22 | Dado un entorno con claves y tokens, cuando corren los gates, entonces el código generado no los ve. | BR-31 | `test_clean_env_drops_secrets_and_tooling_variables`, `test_tests_gate_does_not_leak_secrets_to_generated_tests` |
| AC-23 | Dada una prueba que no termina, cuando excede el tiempo límite, entonces el gate falla en lugar de colgar la corrida. | BR-31 | `test_tests_gate_enforces_timeout_and_collection_errors` |
| AC-24 | Dado el proveedor real sin `ANTHROPIC_API_KEY`, cuando corro `run`, entonces termina con error de configuración y sin llamar a la red. | BR-32 | `test_run_with_anthropic_provider_and_no_key_exits_with_config_error`, `test_anthropic_client_requires_api_key` |
| AC-25 | Dada una corrida con proveedor `replay` y una línea base, cuando se genera el informe, entonces advierte que los tiempos no son comparables y no calcula aceleración. | BR-41 | `test_baseline_with_replay_warns_that_times_are_not_comparable` |
| AC-26 | Dada una línea base sin minutos, cuando se genera el informe, entonces pide completarla en lugar de inventar una comparación. | BR-42 | `test_baseline_with_missing_minutes_asks_to_complete_them_and_shows_quality` |

## Criterios de calidad del propio repositorio

| ID | Criterio | Cómo se verifica |
|---|---|---|
| QC-01 | Cobertura de AgentForge ≥ 80 % | `pytest --cov=agentforge --cov-fail-under=80` en CI |
| QC-02 | `ruff check` sin violaciones | CI, job `quality` |
| QC-03 | `bandit -ll` sin hallazgos medios o altos | CI, job `quality` |
| QC-04 | La demo reproduce 11 llamadas, 22 evaluaciones de gates, 3 fallos y 5 defectos | `test_run_demo_catches_five_defects_with_one_rework` y job `demo` de CI |
