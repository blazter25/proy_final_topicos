import json
import sys
from dataclasses import replace

import pytest

from agentforge.context import Config
from agentforge.gates import (
    DeliveryGate,
    DesignGate,
    LintGate,
    RequirementsGate,
    ReviewFormatError,
    ReviewGate,
    SecurityGate,
    SyntaxGate,
    TestsGate,
    _ranges,
    clean_env,
    gates_for,
    parse_review,
    parse_user_stories,
    run_cmd,
)
from tests.helpers import GOOD_TESTS, make_gate_ctx, make_project

# ------------------------------------------------------------------ utilidades


def test_clean_env_drops_secrets_and_tooling_variables():
    env = clean_env(
        {
            "PATH": "/bin",
            "ANTHROPIC_API_KEY": "x",
            "GITHUB_TOKEN": "y",
            "DB_PASSWORD": "z",
            "COV_CORE_SOURCE": "a",
            "COVERAGE_FILE": "b",
            "PYTEST_CURRENT_TEST": "c",
        }
    )
    assert env["PATH"] == "/bin"
    assert env["PYTHONDONTWRITEBYTECODE"] == "1"
    assert set(env) == {"PATH", "PYTHONDONTWRITEBYTECODE"}


def test_run_cmd_returns_output_and_enforces_timeout(tmp_path):
    code, out, _ = run_cmd([sys.executable, "-c", "print('hola')"], tmp_path, 30)
    assert (code, out.strip()) == (0, "hola")
    code, _, err = run_cmd([sys.executable, "-c", "import time; time.sleep(5)"], tmp_path, 1)
    assert code == 124
    assert "Tiempo excedido" in err


def test_ranges_compacts_consecutive_numbers():
    assert _ranges([1, 2, 3, 7, 9, 10]) == "1-3, 7, 9-10"
    assert _ranges([]) == ""


# ---------------------------------------------------------- requisitos y diseño

GOOD_REQUIREMENTS = """# Especificación

### HU-01 — Crear
Como usuario quiero crear.

**Criterios de aceptación**
- Dado A cuando B entonces C.
- Dado D cuando E entonces F.

### HU-02 — Listar
**Criterios de aceptación**
1. Dado A cuando B entonces C.
2. Dado D cuando E entonces F.

### HU-03 — Borrar
#### Criterios de aceptación
- Dado A cuando B entonces C.
- Dado D cuando E entonces F.

## Requisitos no funcionales
- Cobertura mínima.
"""


def test_parse_user_stories_counts_criteria_per_story():
    stories = parse_user_stories(GOOD_REQUIREMENTS)
    assert {hu: len(c) for hu, c in stories.items()} == {"HU-01": 2, "HU-02": 2, "HU-03": 2}


def test_requirements_gate_accepts_complete_spec(tmp_path):
    result = RequirementsGate().run(make_gate_ctx(tmp_path, GOOD_REQUIREMENTS))
    assert result.passed
    assert result.metrics["user_stories"] == 3
    assert result.metrics["criteria"] == 6


def test_requirements_gate_reports_missing_stories_and_criteria(tmp_path):
    thin = "### HU-01 — Única\n**Criterios de aceptación**\n- Solo uno.\n"
    result = RequirementsGate().run(make_gate_ctx(tmp_path, thin))
    assert not result.passed
    assert "1 historias" in result.details
    assert "HU-01 tiene 1 criterios" in result.details
    assert result.metrics["issues"] == 2


GOOD_DESIGN = """# Diseño
```mermaid
flowchart LR
  A --> B
```
| Método | Ruta | HU |
|---|---|---|
| GET | /items | HU-01 |
| POST | `/items` | HU-02 |
| `DELETE` | /items/{id} | HU-03 |
"""


def test_design_gate_accepts_complete_design(tmp_path):
    docs = {"requirements": GOOD_REQUIREMENTS}
    result = DesignGate().run(make_gate_ctx(tmp_path, GOOD_DESIGN, docs=docs))
    assert result.passed
    assert result.metrics["endpoints"] == 3
    assert result.metrics["traced_stories"] == 3


def test_design_gate_flags_missing_diagram_endpoints_and_traceability(tmp_path):
    docs = {"requirements": GOOD_REQUIREMENTS}
    bare = "# Diseño\nSolo menciona HU-01.\n"
    result = DesignGate().run(make_gate_ctx(tmp_path, bare, docs=docs))
    assert not result.passed
    assert "0 filas válidas" in result.details
    assert "Mermaid" in result.details
    assert "HU-02, HU-03" in result.details
    assert result.metrics["issues"] == 3


# ---------------------------------------------------------------- sintaxis y lint


def test_syntax_gate_detects_errors_only_in_python_files(tmp_path):
    files = {"app/bad.py": "def broken(:\n    pass\n", "README.md": "def nada(:"}
    result = SyntaxGate().run(make_gate_ctx(tmp_path, files=files))
    assert not result.passed
    assert "app/bad.py:1" in result.details
    assert "README" not in result.details
    assert SyntaxGate().run(make_gate_ctx(tmp_path, files={"app/ok.py": "X = 1\n"})).passed


def test_lint_gate_passes_clean_code_and_reports_violations(tmp_path):
    make_project(tmp_path)
    assert LintGate(("app", "tests")).run(make_gate_ctx(tmp_path)).passed
    (tmp_path / "app" / "dirty.py").write_text("import os\n\nX = 1\n")
    result = LintGate(("app",)).run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert "app/dirty.py:1 F401" in result.details
    assert result.metrics["issues"] == 1


def test_lint_gate_ignores_parent_ruff_configuration(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.ruff]\nline-length = 300\n")
    project = tmp_path / "proj"
    make_project(project, app='"""Doc."""\n\nX = "' + "a" * 120 + '"\n')
    result = LintGate(("app",)).run(make_gate_ctx(project))
    assert not result.passed
    assert "E501" in result.details


def test_lint_and_security_gates_fail_without_code(tmp_path):
    assert not LintGate(("app",)).run(make_gate_ctx(tmp_path)).passed
    assert not SecurityGate(("app",)).run(make_gate_ctx(tmp_path)).passed


# ---------------------------------------------------------------------- seguridad

RISKY_APP = '''"""Risky."""

import subprocess


def run(cmd: str) -> None:
    """Execute a shell command."""
    subprocess.run(cmd, shell=True)


def calc(expr: str) -> object:
    """Evaluate an expression."""
    return eval(expr)
'''


def test_security_gate_blocks_high_and_medium_findings(tmp_path):
    make_project(tmp_path, app=RISKY_APP, tests=None)
    result = SecurityGate(("app",)).run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert result.metrics["high"] >= 1
    assert result.metrics["medium"] >= 1
    assert "B602" in result.details and "B307" in result.details


def test_security_gate_allows_low_severity_only(tmp_path):
    low_only = '"""Low."""\n\nimport subprocess  # noqa: S404\n\nX = subprocess.PIPE\n'
    make_project(tmp_path, app=low_only, tests=None)
    result = SecurityGate(("app",)).run(make_gate_ctx(tmp_path))
    assert result.passed
    assert result.metrics["low"] >= 1
    make_project(tmp_path / "clean")
    assert SecurityGate(("app",)).run(make_gate_ctx(tmp_path / "clean")).passed


# ------------------------------------------------------------------------ pruebas


def test_tests_gate_passes_with_enough_tests_and_coverage(tmp_path):
    make_project(tmp_path)
    result = TestsGate().run(make_gate_ctx(tmp_path))
    assert result.passed, result.details
    assert result.metrics["tests_total"] == 5
    assert result.metrics["coverage"] == 100.0
    assert (tmp_path / "pytest.ini").exists()


def test_tests_gate_reports_uncovered_lines(tmp_path):
    only_add = "from app.core import add\n\n\n" + "\n\n".join(
        f"def test_add_{n}():\n    assert add({n}, 1) == {n + 1}\n" for n in range(5)
    )
    make_project(tmp_path, tests=only_add)
    result = TestsGate().run(make_gate_ctx(tmp_path, config=Config(min_coverage=95.0)))
    assert not result.passed
    assert "Cobertura" in result.details and "< mínimo 95.0%" in result.details
    assert "app/core.py: líneas sin cubrir" in result.details


def test_tests_gate_reports_failing_tests(tmp_path):
    failing = GOOD_TESTS + "\n\ndef test_broken():\n    assert 1 == 2\n"
    make_project(tmp_path, tests=failing)
    result = TestsGate().run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert "Pruebas fallidas (1)" in result.details
    assert "assert 1 == 2" in result.details
    assert result.metrics["tests_total"] == 6


def test_tests_gate_requires_minimum_number_of_tests(tmp_path):
    two = "from app.core import add, sub\n\n\ndef test_a():\n    assert add(1, 1) == 2\n\n\n"
    two += "def test_b():\n    assert sub(1, 1) == 0\n"
    make_project(tmp_path, tests=two)
    result = TestsGate().run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert "al menos 5" in result.details


def test_tests_gate_fails_without_tests_directory(tmp_path):
    make_project(tmp_path, tests=None)
    result = TestsGate().run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert "tests/" in result.summary


def test_tests_gate_enforces_timeout_and_collection_errors(tmp_path):
    slow = "import time\n\n\ndef test_slow():\n    time.sleep(10)\n"
    make_project(tmp_path / "slow", tests=slow)
    config = replace(Config(), gate_timeout_s=2)
    result = TestsGate().run(make_gate_ctx(tmp_path / "slow", config=config))
    assert not result.passed
    assert "Tiempo excedido" in result.details
    make_project(tmp_path / "broken", tests="import modulo_que_no_existe\n")
    result = TestsGate().run(make_gate_ctx(tmp_path / "broken"))
    assert not result.passed
    assert result.metrics["coverage"] == 0.0 or result.metrics["tests_total"] == 0


def test_tests_gate_does_not_leak_secrets_to_generated_tests(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTFORGE_FAKE_API_KEY", "super-secreto")
    leaky = (
        "import os\n\n\ndef test_no_secret():\n"
        "    assert 'AGENTFORGE_FAKE_API_KEY' not in os.environ\n"
    )
    tests = GOOD_TESTS + "\n\n" + leaky
    make_project(tmp_path, tests=tests)
    result = TestsGate().run(make_gate_ctx(tmp_path))
    assert result.passed, result.details


# ---------------------------------------------------------------------- revisión


def review_json(verdict, findings):
    return (
        "```json\n"
        + json.dumps({"verdict": verdict, "summary": "s", "findings": findings})
        + "\n```"
    )


HIGH = {
    "severity": "high",
    "file": "app/a.py",
    "line": 3,
    "message": "falta X",
    "requirement": "HU-01",
    "suggestion": "hazlo",
}
LOW = {"severity": "low", "message": "mejora menor"}


def test_review_gate_approves_with_only_low_findings(tmp_path):
    result = ReviewGate().run(make_gate_ctx(tmp_path, review_json("approve", [LOW])))
    assert result.passed
    assert result.metrics["findings_low"] == 1


def test_review_gate_requests_rework_on_high_finding(tmp_path):
    text = review_json("changes_requested", [HIGH, LOW])
    result = ReviewGate().run(make_gate_ctx(tmp_path, text))
    assert not result.passed and result.rework
    assert "[HIGH] app/a.py:3 (HU-01): falta X Sugerencia: hazlo" in result.details
    assert "mejora menor" not in result.details


def test_review_gate_treats_high_finding_as_blocking_even_if_verdict_is_approve(tmp_path):
    result = ReviewGate().run(make_gate_ctx(tmp_path, review_json("approve", [HIGH])))
    assert not result.passed and result.rework


def test_review_gate_uses_summary_when_changes_requested_without_findings(tmp_path):
    result = ReviewGate().run(make_gate_ctx(tmp_path, review_json("changes_requested", [])))
    assert not result.passed and result.rework
    assert result.details == "s"


@pytest.mark.parametrize(
    "text",
    [
        "no es json",
        '{"verdict": "quizás", "findings": []}',
        '{"verdict": "approve", "findings": "no-lista"}',
        '{"verdict": "approve", "findings": [{"severity": "grave", "message": "x"}]}',
        '{"verdict": "approve", "findings": [{"severity": "low"}]}',
        '{"verdict": "approve", "findings": ["texto"]}',
    ],
)
def test_review_gate_rejects_malformed_reports_without_rework(tmp_path, text):
    result = ReviewGate().run(make_gate_ctx(tmp_path, text))
    assert not result.passed and not result.rework
    with pytest.raises(ReviewFormatError):
        parse_review(text)


def test_parse_review_accepts_raw_json_without_fence():
    data = parse_review('texto previo {"verdict": "approve", "findings": []} texto posterior')
    assert data["verdict"] == "approve"


# ------------------------------------------------------------------------ entrega

CI_YML = (
    "name: CI\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
    "    steps:\n      - run: pytest\n"
)
README = "\n".join(f"línea {n}" for n in range(12))


def make_delivery(root, requirements="pytest\n", ci=CI_YML, readme=README):
    make_project(root, tests="import pytest\n\nfrom app.core import add\n")
    (root / "README.md").write_text(readme)
    (root / "requirements.txt").write_text(requirements)
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text(ci)
    return root


def test_delivery_gate_accepts_complete_delivery(tmp_path):
    make_delivery(tmp_path)
    result = DeliveryGate().run(make_gate_ctx(tmp_path))
    assert result.passed, result.details


def test_delivery_gate_flags_missing_files(tmp_path):
    make_project(tmp_path)
    result = DeliveryGate().run(make_gate_ctx(tmp_path))
    assert not result.passed
    for name in ("README.md", "requirements.txt", "ci.yml"):
        assert name in result.details


def test_delivery_gate_flags_undeclared_dependencies_and_bad_ci(tmp_path):
    make_delivery(tmp_path, requirements="# vacío\nrequests>=2\n", ci="name: CI\nsteps: []\n")
    result = DeliveryGate().run(make_gate_ctx(tmp_path))
    assert not result.passed
    assert "requirements.txt no declara: pytest" in result.details
    assert "no define 'jobs'" in result.details
    assert "no ejecuta pytest" in result.details


def test_delivery_gate_flags_invalid_yaml_and_short_readme(tmp_path):
    make_delivery(tmp_path, ci="jobs: [\n  - roto: : :\n", readme="corto")
    result = DeliveryGate().run(make_gate_ctx(tmp_path))
    assert "no es YAML válido" in result.details
    assert "demasiado corto" in result.details


def test_delivery_gate_understands_import_to_distribution_aliases(tmp_path):
    make_delivery(tmp_path, requirements="pytest\nPyYAML>=6\n")
    (tmp_path / "app" / "core.py").write_text("import yaml\n\nDATA = yaml.safe_load('a: 1')\n")
    assert DeliveryGate().run(make_gate_ctx(tmp_path)).passed


# ---------------------------------------------------------------------- registro


def test_gates_for_every_stage_has_expected_gates():
    names = {stage: [g.name for g in gates_for(stage)] for stage in (
        "requirements", "design", "code", "tests", "review", "delivery")}  # fmt: skip
    assert names == {
        "requirements": ["requisitos"],
        "design": ["diseño"],
        "code": ["sintaxis", "lint", "seguridad"],
        "tests": ["sintaxis", "lint", "pruebas"],
        "review": ["revisión"],
        "delivery": ["entrega"],
    }
