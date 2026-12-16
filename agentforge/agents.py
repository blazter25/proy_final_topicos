"""Los seis agentes del pipeline.

Cada agente: arma su prompt (plantilla + artefactos previos + feedback de los gates),
llama al LLM, valida el formato de la salida y la persiste en la carpeta del proyecto.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agentforge.context import Config, PipelineContext
from agentforge.files import (
    UnsafePathError,
    parse_file_blocks,
    read_tree,
    render_files,
    strip_outer_fence,
    validate_path,
    write_files,
)
from agentforge.llm import LLMClient, LLMResponse

PROMPTS_DIR = Path(__file__).parent / "prompts"


class AgentOutputError(ValueError):
    """La salida del modelo no respeta el formato pedido (sin archivos, ruta no permitida...)."""


@dataclass
class AgentResult:
    text: str
    files: dict[str, str]
    response: LLMResponse


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")


def render(template: str, **values: object) -> str:
    """Reemplaza ``{{variable}}``. Es deliberadamente simple (no interpreta llaves de JSON)."""
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", str(value))
    return template


class Agent:
    name = "agent"
    role = ""
    kind = "files"  # files | markdown | json
    allowed: tuple[str, ...] = ()

    def __init__(self, llm: LLMClient, config: Config) -> None:
        self.llm = llm
        self.config = config

    # -- a sobrescribir ---------------------------------------------------------------
    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        return {}

    # -- comunes ------------------------------------------------------------------------
    def system_prompt(self) -> str:
        return render(load_prompt("system"), role=self.role)

    def build_prompt(self, ctx: PipelineContext, feedback: str | None = None) -> str:
        prompt = render(load_prompt(self.name), **self.variables(ctx))
        if feedback:
            prompt += (
                "\n\n## Correcciones requeridas\n\n"
                "Tu salida anterior no superó los controles de calidad. Corrige TODO lo "
                "siguiente y responde con la salida completa en el formato pedido:\n\n"
                f"{feedback}\n"
            )
        return prompt

    def run(self, ctx: PipelineContext, feedback: str | None = None) -> AgentResult:
        response = self.llm.complete(
            stage=self.name,
            system=self.system_prompt(),
            prompt=self.build_prompt(ctx, feedback),
        )
        text = response.text
        files: dict[str, str] = {}
        if self.kind == "files":
            files = parse_file_blocks(text)
            if not files:
                raise AgentOutputError(
                    'No encontré ningún bloque <file path="..."> en tu respuesta. '
                    "Devuelve cada archivo en ese formato."
                )
            try:
                files = {validate_path(path, self.allowed): body for path, body in files.items()}
            except UnsafePathError as exc:
                raise AgentOutputError(str(exc)) from exc
        elif not text.strip():
            raise AgentOutputError("La respuesta está vacía.")
        elif self.kind == "markdown":
            text = strip_outer_fence(text)
        return AgentResult(text=text, files=files, response=response)

    def persist(self, ctx: PipelineContext, result: AgentResult) -> list[str]:
        """Guarda la salida en el proyecto y la registra en el contexto."""
        if self.kind == "files":
            return write_files(ctx.workdir, result.files, self.allowed)
        extension = "json" if self.kind == "json" else "md"
        target = ctx.workdir / "docs" / f"{self.name}.{extension}"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(result.text, encoding="utf-8")
        ctx.docs[self.name] = result.text
        return [f"docs/{self.name}.{extension}"]


def _code(ctx: PipelineContext) -> str:
    return render_files(read_tree(ctx.workdir, ("app",)))


def _tests(ctx: PipelineContext) -> str:
    return render_files(read_tree(ctx.workdir, ("tests",)))


class RequirementsAgent(Agent):
    name = "requirements"
    role = (
        "analista de requisitos: conviertes un requerimiento en historias de usuario "
        "y criterios de aceptación verificables."
    )
    kind = "markdown"

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        return {"requirement": ctx.requirement, "min_stories": self.config.min_user_stories}


class DesignAgent(Agent):
    name = "design"
    role = (
        "arquitecto de software: diseñas la solución técnica y garantizas "
        "trazabilidad con los requisitos."
    )
    kind = "markdown"

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        return {"requirements_doc": ctx.docs.get("requirements", "(no disponible)")}


class CodeAgent(Agent):
    name = "code"
    role = "desarrollador Python senior: implementas el diseño con código limpio, tipado y seguro."
    allowed = ("app/",)

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        existing = read_tree(ctx.workdir, ("app",))
        if existing:
            mode = (
                "Ya existe código. Corrige o completa lo que haga falta y devuelve SOLO los "
                "archivos que modifiques o crees, cada uno completo."
            )
        else:
            mode = "Implementa la aplicación completa: devuelve todos los archivos de `app/`."
        return {
            "requirements_doc": ctx.docs.get("requirements", "(no disponible)"),
            "design_doc": ctx.docs.get("design", "(no disponible)"),
            "existing_code": render_files(existing),
            "mode": mode,
        }


class TestAgent(Agent):
    __test__ = False  # evita que pytest lo tome como clase de pruebas
    name = "tests"
    role = (
        "ingeniero de QA: escribes pruebas automatizadas que verifican cada criterio de aceptación."
    )
    allowed = ("tests/",)

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        return {
            "requirements_doc": ctx.docs.get("requirements", "(no disponible)"),
            "code": _code(ctx),
            "existing_tests": _tests(ctx),
            "min_coverage": self.config.min_coverage,
        }


class ReviewAgent(Agent):
    name = "review"
    role = (
        "revisor de código: auditas que el código cumpla los requisitos y detectas "
        "defectos antes de la entrega."
    )
    kind = "json"

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        metrics = ctx.gate_metrics
        tests = metrics.get("pruebas", {})
        security = metrics.get("seguridad", {})
        report = [
            f"- Pruebas: {tests.get('tests_total', 'n/d')} (todas pasan), "
            f"cobertura {tests.get('coverage', 'n/d')} %",
            "- Lint (ruff): sin violaciones",
            f"- Seguridad (bandit): alto {security.get('high', 0)}, "
            f"medio {security.get('medium', 0)}, bajo {security.get('low', 0)}",
        ]
        return {
            "requirements_doc": ctx.docs.get("requirements", "(no disponible)"),
            "design_doc": ctx.docs.get("design", "(no disponible)"),
            "code": _code(ctx),
            "tests": _tests(ctx),
            "quality_report": "\n".join(report),
        }


class DeliveryAgent(Agent):
    name = "delivery"
    role = "ingeniero DevOps y redactor técnico: documentas el proyecto y automatizas su CI/CD."
    allowed = ("README.md", "requirements.txt", "Dockerfile", ".github/workflows/")

    def variables(self, ctx: PipelineContext) -> dict[str, object]:
        return {
            "design_doc": ctx.docs.get("design", "(no disponible)"),
            "code": _code(ctx),
            "tests": _tests(ctx),
            "min_coverage": int(self.config.min_coverage),
        }


AGENT_CLASSES = (
    RequirementsAgent,
    DesignAgent,
    CodeAgent,
    TestAgent,
    ReviewAgent,
    DeliveryAgent,
)
