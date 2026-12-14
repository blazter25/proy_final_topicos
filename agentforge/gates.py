"""Quality gates: controles automáticos que la salida de cada agente debe superar.

Cada gate devuelve un ``GateResult``. Si falla, ``details`` es el feedback concreto que
se le entrega al agente para que corrija; ``metrics["issues"]`` cuenta los defectos
detectados (insumo de las métricas del proyecto).
"""

from __future__ import annotations

import ast
import json
import os
import re

# Se ejecutan herramientas fijas (ruff, bandit, pytest) con lista de argumentos y sin shell.
import subprocess  # nosec B404
import sys
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from agentforge.context import Config, PipelineContext
from agentforge.files import read_tree

_SECRET_HINTS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "CREDENTIAL")
# Variables del pytest/coverage que ejecuta AgentForge: no deben filtrarse al proyecto evaluado.
_TOOLING_PREFIXES = ("COV_CORE", "COVERAGE_", "PYTEST_")
_OUTPUT_LIMIT = 4000


# --------------------------------------------------------------------------- utilidades


def clean_env(base: dict[str, str] | None = None) -> dict[str, str]:
    """Entorno para ejecutar código generado: sin secretos ni variables de pytest/coverage."""
    source = os.environ if base is None else base
    env = {
        k: v
        for k, v in source.items()
        if not any(h in k.upper() for h in _SECRET_HINTS) and not k.startswith(_TOOLING_PREFIXES)
    }
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_cmd(
    args: list[str], cwd: Path, timeout: int, env: dict[str, str] | None = None
) -> tuple[int, str, str]:
    """Ejecuta un comando sin shell y con timeout. Devuelve (código, stdout, stderr)."""
    try:
        proc = subprocess.run(  # nosec B603
            args,
            cwd=cwd,
            env=clean_env() if env is None else env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return 124, "", f"Tiempo excedido ({timeout}s) ejecutando: {' '.join(args[:4])}"
    return proc.returncode, proc.stdout, proc.stderr


def _tail(text: str, limit: int = _OUTPUT_LIMIT) -> str:
    text = text.strip()
    return text if len(text) <= limit else "...\n" + text[-limit:]


def _ranges(numbers: list[int]) -> str:
    """[1,2,3,7,9,10] -> '1-3, 7, 9-10'."""
    parts: list[str] = []
    start = prev = None
    for n in sorted(numbers):
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            parts.append(f"{start}-{prev}" if start != prev else f"{start}")
            start = prev = n
    if start is not None:
        parts.append(f"{start}-{prev}" if start != prev else f"{start}")
    return ", ".join(parts)


@dataclass
class GateResult:
    name: str
    passed: bool
    summary: str
    details: str = ""
    metrics: dict = field(default_factory=dict)
    duration_s: float = 0.0
    rework: bool = False  # True: el problema está en una etapa anterior (p. ej. el código)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GateContext:
    pipeline: PipelineContext
    text: str
    files: dict[str, str]
    config: Config

    @property
    def workdir(self) -> Path:
        return self.pipeline.workdir


class Gate(ABC):
    name = "gate"

    def run(self, gctx: GateContext) -> GateResult:
        started = time.perf_counter()
        result = self.check(gctx)
        result.duration_s = round(time.perf_counter() - started, 3)
        return result

    @abstractmethod
    def check(self, gctx: GateContext) -> GateResult: ...

    def fail(self, summary: str, details: str, issues: int = 1, **metrics: object) -> GateResult:
        return GateResult(self.name, False, summary, details, {"issues": issues, **metrics})

    def ok(self, summary: str, **metrics: object) -> GateResult:
        return GateResult(self.name, True, summary, "", {"issues": 0, **metrics})


# --------------------------------------------------------------------- requisitos y diseño

HU_HEADING = re.compile(r"^#{2,4}\s*(HU-\d+)\b.*$")
CRITERIA_LINE = re.compile(r"criterios\s+de\s+aceptaci[oó]n", re.IGNORECASE)
BULLET = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+\S")
ENDPOINT_ROW = re.compile(r"\|\s*`?(GET|POST|PUT|PATCH|DELETE)`?\s*\|\s*`?(/[^\s|`]*)`?\s*\|")


def parse_user_stories(text: str) -> dict[str, list[str]]:
    """Devuelve ``{id_HU: [criterios]}`` a partir del documento de requisitos."""
    stories: dict[str, list[str]] = {}
    current: str | None = None
    in_criteria = False
    for line in text.splitlines():
        heading = HU_HEADING.match(line)
        if heading:
            current = heading.group(1)
            stories.setdefault(current, [])
            in_criteria = False
            continue
        if current is None:
            continue
        if CRITERIA_LINE.search(line):
            in_criteria = True
            continue
        if line.lstrip().startswith("#"):
            current, in_criteria = None, False
            continue
        if in_criteria and BULLET.match(line):
            stories[current].append(line.strip())
    return stories


class RequirementsGate(Gate):
    name = "requisitos"

    def check(self, gctx: GateContext) -> GateResult:
        stories = parse_user_stories(gctx.text)
        problems: list[str] = []
        minimum = gctx.config.min_user_stories
        if len(stories) < minimum:
            problems.append(
                f"Hay {len(stories)} historias de usuario; se requieren al menos {minimum}."
            )
        for story, criteria in stories.items():
            if len(criteria) < 2:
                problems.append(f"{story} tiene {len(criteria)} criterios de aceptación; mínimo 2.")
        if problems:
            return self.fail(
                f"{len(problems)} problema(s) en los requisitos",
                "\n".join(f"- {p}" for p in problems),
                issues=len(problems),
                user_stories=len(stories),
            )
        total = sum(len(c) for c in stories.values())
        return self.ok(
            f"{len(stories)} historias, {total} criterios de aceptación",
            user_stories=len(stories),
            criteria=total,
        )


class DesignGate(Gate):
    name = "diseño"

    def check(self, gctx: GateContext) -> GateResult:
        text = gctx.text
        problems: list[str] = []
        endpoints = {(m, p) for m, p in ENDPOINT_ROW.findall(text)}
        if len(endpoints) < gctx.config.min_endpoints:
            problems.append(
                f"La tabla de endpoints tiene {len(endpoints)} filas válidas "
                f"(| MÉTODO | /ruta | ...); se requieren al menos {gctx.config.min_endpoints}."
            )
        if "```mermaid" not in text:
            problems.append("Falta un diagrama Mermaid (bloque ```mermaid).")
        stories = parse_user_stories(gctx.pipeline.docs.get("requirements", ""))
        missing = [hu for hu in stories if hu not in text]
        if missing:
            problems.append(f"El diseño no referencia estas historias: {', '.join(missing)}.")
        if problems:
            return self.fail(
                f"{len(problems)} problema(s) en el diseño",
                "\n".join(f"- {p}" for p in problems),
                issues=len(problems),
            )
        return self.ok(
            f"{len(endpoints)} endpoints, diagrama presente, {len(stories)} HU trazadas",
            endpoints=len(endpoints),
            traced_stories=len(stories),
        )


# ---------------------------------------------------------------------------- código


class SyntaxGate(Gate):
    name = "sintaxis"

    def check(self, gctx: GateContext) -> GateResult:
        errors: list[str] = []
        for path, content in gctx.files.items():
            if not path.endswith(".py"):
                continue
            try:
                ast.parse(content, filename=path)
            except SyntaxError as exc:
                errors.append(f"{path}:{exc.lineno}: {exc.msg}")
        if errors:
            return self.fail(f"{len(errors)} error(es) de sintaxis", "\n".join(errors), len(errors))
        return self.ok("Todos los archivos .py compilan")


def _existing(workdir: Path, roots: tuple[str, ...]) -> list[str]:
    return [r for r in roots if (workdir / r).is_dir()]


class LintGate(Gate):
    name = "lint"

    def __init__(self, roots: tuple[str, ...] = ("app",)) -> None:
        self.roots = roots

    def check(self, gctx: GateContext) -> GateResult:
        roots = _existing(gctx.workdir, self.roots)
        if not roots:
            return self.fail("No hay código para analizar", f"No existen: {', '.join(self.roots)}")
        args = [
            sys.executable, "-m", "ruff", "check", *roots,
            "--isolated", "--no-cache",
            "--select", "E,F,W,I,B,UP",
            "--line-length", "100",
            "--target-version", "py311",
            "--output-format", "json",
        ]  # fmt: skip
        code, out, err = run_cmd(args, gctx.workdir, gctx.config.gate_timeout_s)
        if code not in (0, 1):
            return self.fail("ruff no pudo ejecutarse", _tail(err or out))
        try:
            findings = json.loads(out or "[]")
        except json.JSONDecodeError:
            return self.fail("Salida de ruff ilegible", _tail(out or err))
        if findings:
            lines = []
            for item in findings:
                filename = item.get("filename", "?")
                try:
                    filename = (
                        Path(filename).resolve().relative_to(gctx.workdir.resolve()).as_posix()
                    )
                except ValueError:
                    pass
                row = item.get("location", {}).get("row", "?")
                lines.append(f"{filename}:{row} {item.get('code')} {item.get('message')}")
            return self.fail(
                f"{len(findings)} violación(es) de lint", "\n".join(lines), len(findings)
            )
        return self.ok("ruff sin violaciones")


class SecurityGate(Gate):
    name = "seguridad"

    def __init__(self, roots: tuple[str, ...] = ("app",)) -> None:
        self.roots = roots

    def check(self, gctx: GateContext) -> GateResult:
        roots = _existing(gctx.workdir, self.roots)
        if not roots:
            return self.fail("No hay código para analizar", f"No existen: {', '.join(self.roots)}")
        args = [sys.executable, "-m", "bandit", "-r", *roots, "-f", "json", "-q"]
        code, out, err = run_cmd(args, gctx.workdir, gctx.config.gate_timeout_s)
        start = out.find("{")
        if code not in (0, 1) or start < 0:
            return self.fail("bandit no pudo ejecutarse", _tail(err or out))
        try:
            results = json.loads(out[start:]).get("results", [])
        except json.JSONDecodeError:
            return self.fail("Salida de bandit ilegible", _tail(out))
        counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        blocking = []
        for item in results:
            severity = item.get("issue_severity", "LOW").upper()
            counts[severity] = counts.get(severity, 0) + 1
            if severity in ("HIGH", "MEDIUM"):
                blocking.append(
                    f"{item.get('filename')}:{item.get('line_number')} "
                    f"[{severity}] {item.get('test_id')}: {item.get('issue_text')}"
                )
        metrics = {"high": counts["HIGH"], "medium": counts["MEDIUM"], "low": counts["LOW"]}
        if blocking:
            return self.fail(
                f"{len(blocking)} hallazgo(s) de seguridad alto/medio", "\n".join(blocking),
                len(blocking), **metrics,
            )  # fmt: skip
        return self.ok(f"bandit: 0 alto/medio ({counts['LOW']} bajo)", **metrics)


_COUNT = re.compile(r"(\d+)\s+(passed|failed|errors?|skipped)")


class TestsGate(Gate):
    """Ejecuta pytest con cobertura; exige que pasen y que la cobertura llegue al mínimo."""

    __test__ = False  # evita que pytest lo tome como clase de pruebas
    name = "pruebas"

    def check(self, gctx: GateContext) -> GateResult:
        workdir = gctx.workdir
        if not (workdir / "tests").is_dir():
            return self.fail("No existe la carpeta tests/", "El proyecto no tiene pruebas.")
        ini = workdir / "pytest.ini"
        if not ini.exists():
            ini.write_text("[pytest]\ntestpaths = tests\n", encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            cov_json = Path(tmp) / "coverage.json"
            env = clean_env()
            env["COVERAGE_FILE"] = str(Path(tmp) / ".coverage")
            args = [
                sys.executable, "-m", "pytest", "-c", "pytest.ini", "--rootdir", ".",
                "-p", "no:cacheprovider", "-q", "--tb=short",
                "--cov=app", f"--cov-report=json:{cov_json}",
            ]  # fmt: skip
            code, out, err = run_cmd(args, workdir, gctx.config.gate_timeout_s, env)
            coverage = None
            missing: dict[str, list[int]] = {}
            if cov_json.is_file():
                data = json.loads(cov_json.read_text(encoding="utf-8"))
                coverage = round(float(data["totals"]["percent_covered"]), 1)
                missing = {
                    f: v["missing_lines"] for f, v in data["files"].items() if v["missing_lines"]
                }
        output = out + ("\n" + err if err.strip() else "")
        counts = {"passed": 0, "failed": 0, "error": 0, "skipped": 0}
        last_line = next((ln for ln in reversed(out.splitlines()) if _COUNT.search(ln)), "")
        for number, kind in _COUNT.findall(last_line):
            counts[kind.rstrip("s") if kind.startswith("error") else kind] += int(number)
        total = counts["passed"] + counts["failed"] + counts["error"]
        metrics = {
            "tests_total": total,
            "tests_passed": counts["passed"],
            "coverage": coverage if coverage is not None else 0.0,
        }
        problems: list[str] = []
        issues = 0
        if code != 0 or counts["failed"] or counts["error"]:
            bad = counts["failed"] + counts["error"] or 1
            issues += bad
            problems.append(f"Pruebas fallidas ({bad}):\n{_tail(output)}")
        if total < gctx.config.min_tests:
            issues += 1
            problems.append(f"Hay {total} pruebas; se requieren al menos {gctx.config.min_tests}.")
        if coverage is None or coverage < gctx.config.min_coverage:
            issues += 1
            shown = "n/d" if coverage is None else f"{coverage}%"
            lines = [f"Cobertura {shown} < mínimo {gctx.config.min_coverage}%."]
            for path, numbers in sorted(missing.items()):
                lines.append(f"  {path}: líneas sin cubrir {_ranges(numbers)}")
            problems.append("\n".join(lines))
        if problems:
            return self.fail(
                f"{total} pruebas, cobertura {metrics['coverage']}% (no cumple)",
                "\n\n".join(problems), issues, **metrics,
            )  # fmt: skip
        return self.ok(f"{total} pruebas OK, cobertura {coverage}%", **metrics)


# ------------------------------------------------------------------------------ revisión

SEVERITIES = ("high", "medium", "low")


class ReviewFormatError(ValueError):
    pass


def parse_review(text: str) -> dict:
    """Extrae y valida el JSON del revisor."""
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    raw = fenced.group(1) if fenced else text[text.find("{") : text.rfind("}") + 1]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ReviewFormatError(f"El informe de revisión no es JSON válido: {exc}") from exc
    if data.get("verdict") not in ("approve", "changes_requested"):
        raise ReviewFormatError('"verdict" debe ser "approve" o "changes_requested".')
    findings = data.get("findings")
    if not isinstance(findings, list):
        raise ReviewFormatError('"findings" debe ser una lista.')
    for item in findings:
        if not isinstance(item, dict) or item.get("severity") not in SEVERITIES:
            raise ReviewFormatError('Cada hallazgo requiere "severity" en high|medium|low.')
        if not item.get("message"):
            raise ReviewFormatError('Cada hallazgo requiere "message".')
    return data


class ReviewGate(Gate):
    name = "revisión"

    def check(self, gctx: GateContext) -> GateResult:
        try:
            review = parse_review(gctx.text)
        except ReviewFormatError as exc:
            return self.fail("Informe de revisión inválido", str(exc))
        findings = review["findings"]
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES}
        metrics = {f"findings_{s}": n for s, n in counts.items()}
        blocking = counts["high"] > 0 or review["verdict"] == "changes_requested"
        if blocking:
            lines = []
            for item in findings:
                if item["severity"] == "low":
                    continue
                where = item.get("file") or ""
                if item.get("line"):
                    where += f":{item['line']}"
                requirement = f" ({item['requirement']})" if item.get("requirement") else ""
                suggestion = f" Sugerencia: {item['suggestion']}" if item.get("suggestion") else ""
                severity = item["severity"].upper()
                lines.append(f"- [{severity}] {where}{requirement}: {item['message']}{suggestion}")
            issues = counts["high"] + counts["medium"]
            return GateResult(
                self.name, False,
                f"Cambios solicitados: {counts['high']} alto, {counts['medium']} medio",
                "\n".join(lines) or review.get("summary", "El revisor pidió cambios."),
                {"issues": max(issues, 1), **metrics}, rework=True,
            )  # fmt: skip
        return self.ok(f"Aprobado ({counts['medium']} medio, {counts['low']} bajo)", **metrics)


# ------------------------------------------------------------------------------- entrega

_IMPORT_TO_DIST = {"yaml": "pyyaml", "pil": "pillow", "jose": "python-jose", "jwt": "pyjwt"}


def _third_party_imports(files: dict[str, str]) -> set[str]:
    modules: set[str] = set()
    for path, content in files.items():
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(content)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules.add(node.module.split(".")[0])
    local = {"app", "tests", "__future__"}
    return {m for m in modules if m not in sys.stdlib_module_names and m not in local}


def _requirement_names(text: str) -> set[str]:
    names = set()
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-"):
            names.add(re.split(r"[<>=!~\[;\s]", line)[0].lower().replace("_", "-"))
    return names


class DeliveryGate(Gate):
    name = "entrega"

    def check(self, gctx: GateContext) -> GateResult:
        workdir = gctx.workdir
        problems: list[str] = []
        readme = workdir / "README.md"
        reqs = workdir / "requirements.txt"
        ci = workdir / ".github" / "workflows" / "ci.yml"
        for path in (readme, reqs, ci):
            if not path.is_file():
                problems.append(f"Falta {path.relative_to(workdir).as_posix()}.")
        if readme.is_file() and len(readme.read_text("utf-8").strip().splitlines()) < 10:
            problems.append("README.md es demasiado corto (mínimo 10 líneas).")
        if ci.is_file():
            ci_text = ci.read_text("utf-8")
            try:
                workflow = yaml.safe_load(ci_text)
                if not isinstance(workflow, dict) or "jobs" not in workflow:
                    problems.append("ci.yml no define 'jobs'.")
            except yaml.YAMLError as exc:
                problems.append(f"ci.yml no es YAML válido: {exc}")
            if "pytest" not in ci_text:
                problems.append("ci.yml no ejecuta pytest.")
        if reqs.is_file():
            declared = _requirement_names(reqs.read_text("utf-8"))
            used = _third_party_imports(read_tree(workdir, ("app", "tests")))
            undeclared = sorted(
                m
                for m in used
                if _IMPORT_TO_DIST.get(m.lower(), m.lower().replace("_", "-")) not in declared
            )
            if undeclared:
                problems.append(f"requirements.txt no declara: {', '.join(undeclared)}.")
        if problems:
            return self.fail(
                f"{len(problems)} problema(s) en la entrega",
                "\n".join(f"- {p}" for p in problems),
                issues=len(problems),
            )
        return self.ok("README, requirements.txt y CI (GitHub Actions) válidos")


def gates_for(stage: str) -> list[Gate]:
    """Gates por etapa, en el orden en que se ejecutan (se detiene en el primero que falla)."""
    table: dict[str, list[Gate]] = {
        "requirements": [RequirementsGate()],
        "design": [DesignGate()],
        "code": [SyntaxGate(), LintGate(("app",)), SecurityGate(("app",))],
        "tests": [SyntaxGate(), LintGate(("app", "tests")), TestsGate()],
        "review": [ReviewGate()],
        "delivery": [DeliveryGate()],
    }
    return table[stage]
