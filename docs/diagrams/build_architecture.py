"""Genera el diagrama de arquitectura de alto nivel de AgentForge.

Una sola especificación produce tres salidas idénticas en contenido, para dos variantes:
  - original: la arquitectura entregada con el Outcome (1 de diciembre).
  - final:    la arquitectura del repositorio terminado (añade el servidor MCP, el contexto
              para agentes y el flujo de issues / ramas / PR).

Salidas por variante (nombre = architecture_<variante>.*):
  - .drawio  (editable en draw.io / diagrams.net)
  - .svg
  - .png     (requiere `rsvg-convert`; si no está, se omite)

Uso:  python docs/diagrams/build_architecture.py [original|final]   (sin argumento: ambas)
"""

from __future__ import annotations

import shutil
import subprocess  # nosec B404
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).parent
VARIANTS = ("original", "final")
W, H = 1500, 860
FONT = "DejaVu Sans, Arial, sans-serif"

PALETTE = {
    "user": ("#E3F2FD", "#1565C0"),
    "core": ("#F5F5F5", "#616161"),
    "orch": ("#FFF3E0", "#EF6C00"),
    "agent": ("#E8F5E9", "#2E7D32"),
    "gate": ("#FFEBEE", "#C62828"),
    "llm": ("#F3E5F5", "#6A1B9A"),
    "git": ("#ECEFF1", "#37474F"),
    "out": ("#FFFDE7", "#F9A825"),
    "mcp": ("#EDE7F6", "#4527A0"),
}
LINE = {"flow": "#263238", "feedback": "#2E7D32", "rework": "#EF6C00", "mcp": "#4527A0"}

# ---------------------------------------------------------------- especificación
boxes: list[dict] = []
edges: list[dict] = []
labels: list[dict] = []


def box(kind, x, y, w, h, lines, container=False):
    boxes.append(dict(kind=kind, x=x, y=y, w=w, h=h, lines=lines, container=container))


def edge(points, style="flow", heads="end", dashed=False):
    edges.append(dict(points=points, style=style, heads=heads, dashed=dashed))


def label(x, y, text, size=10, anchor="middle", bold=False, color="#37474F"):
    labels.append(dict(x=x, y=y, text=text, size=size, anchor=anchor, bold=bold, color=color))




def build(variant: str) -> None:
    """Llena las listas boxes/edges/labels con la especificación de la variante."""
    boxes.clear()
    edges.clear()
    labels.clear()
    final = variant == "final"
    title = "AgentForge — Arquitectura de alto nivel (integraciones y herramientas)"
    if final:
        title = "AgentForge — Arquitectura final (integraciones y herramientas)"
    label(30, 40, title, 22, "start", True, "#111")

    # Usuario
    box("user", 30, 110, 190, 150, [("Desarrollador / equipo", 13, True), ("Entrada:", 10.5, False),
        ("requerimiento en", 10.5, False), ("lenguaje natural", 10.5, False), ("Salida: proyecto", 10.5, False), ("verificado (código,", 10.5, False), ("pruebas, docs, CI)", 10.5, False)])

    # Contenedor AgentForge
    box("core", 300, 70, 760, 590, [("AgentForge (Python 3.11+) — pipeline de agentes con quality gates", 13, True)], container=True)
    box("orch", 330, 115, 700, 44, [("CLI:  agentforge run | demo | check | report", 12, True)])
    box("orch", 330, 175, 700, 66, [("Orquestador", 12.5, True),
        ("reintentos por gate · retrabajo por revisión · aprobación humana · métricas", 10.5, False)])

    AGENTS = [
        ("1. Requisitos", ["historias de", "usuario + criterios"]),
        ("2. Diseño", ["arquitectura +", "endpoints"]),
        ("3. Código", ["FastAPI (app/)", "Pydantic v2"]),
        ("4. Pruebas", ["pytest", "(tests/)"]),
        ("5. Revisión", ["trazabilidad", "requisitos → código"]),
        ("6. Entrega", ["README, Docker,", "CI/CD"]),
    ]
    GATES = [
        ["Gate requisitos", "≥ 3 historias", "≥ 2 criterios c/u"],
        ["Gate diseño", "tabla endpoints", "diagrama Mermaid", "trazabilidad HU"],
        ["Gates código", "sintaxis (ast)", "ruff (lint)", "bandit (seguridad)"],
        ["Gates pruebas", "ruff", "pytest + coverage", "≥ 80 %"],
        ["Gate revisión", "JSON del revisor", "0 hallazgos HIGH"],
        ["Gate entrega", "README +", "requirements.txt", "CI YAML válido"],
    ]
    AX = [330 + i * 119 for i in range(6)]
    for i, (title, sub) in enumerate(AGENTS):
        box("agent", AX[i], 300, 105, 70, [(title, 12, True)] + [(s, 10, False) for s in sub])
        box("gate", AX[i], 440, 105, 150, [(GATES[i][0], 11, True)] + [(s, 10, False) for s in GATES[i][1:]])
        cx = AX[i] + 52
        edge([(cx - 18, 370), (cx - 18, 440)], "flow")
        edge([(cx + 18, 440), (cx + 18, 370)], "feedback", dashed=True)
        if i < 5:
            edge([(AX[i] + 105, 335), (AX[i + 1], 335)], "flow")
    # retrabajo: Revisión -> Código
    edge([(AX[4] + 52, 300), (AX[4] + 52, 272), (AX[2] + 52, 272), (AX[2] + 52, 300)], "rework", dashed=True)
    label((AX[2] + AX[4] + 104) / 2, 264, "retrabajo: la revisión pide cambios → vuelve a Código", 10, color="#BF5B00")
    label(AX[0] + 52 - 22, 412, "verifica ↓", 9.5, "end", color=LINE["flow"])
    label(AX[0] + 52 + 22, 412, "↑ feedback", 9.5, "start", color=LINE["feedback"])

    # leyenda
    edge([(335, 625), (375, 625)], "flow")
    label(383, 629, "flujo", 10, "start")
    edge([(440, 625), (480, 625)], "feedback", dashed=True)
    label(488, 629, "feedback del gate al agente (máx. 3 intentos)", 10, "start")
    edge([(755, 625), (795, 625)], "rework", dashed=True)
    label(803, 629, "retrabajo por revisión (máx. 2)", 10, "start")

    # Proveedor LLM
    box("llm", 1140, 210, 330, 200, [("Proveedor de LLM (intercambiable)", 12, True)], container=True)
    box("llm", 1160, 250, 290, 70, [("Claude API (SDK de Anthropic)", 11.5, True), ("modelo configurable (AGENTFORGE_MODEL)", 10, False),
        ("clave en ANTHROPIC_API_KEY", 10, False)])
    box("llm", 1160, 330, 290, 60, [("Replay (cassettes)", 11.5, True), ("respuestas pregrabadas: demo y CI sin red", 10, False)])
    edge([(1035, 335), (1140, 335)], "flow", heads="both")
    label(1088, 322, "prompt", 10)
    label(1088, 354, "respuesta", 10)

    # GitHub
    box("git", 1140, 470, 330, 190, [("GitHub", 12, True)], container=True)
    if final:
        box("git", 1160, 505, 290, 52, [("Repositorio: ramas · issues · PR", 11, True),
            ("commits identificados [agent:rol] / humano", 10, False), ("código + specs + AI Development Log", 10, False)])
        box("git", 1160, 563, 290, 85, [("GitHub Actions — CI/CD", 11.5, True), ("ruff · bandit · pytest --cov-fail-under=80", 10, False),
            ("matriz Python 3.11 / 3.12", 10, False), ("corrida demo (replay) en cada push", 10, False)])
    else:
        box("git", 1160, 505, 290, 40, [("Repositorio (código + docs)", 11, True)])
        box("git", 1160, 555, 290, 90, [("GitHub Actions — CI/CD", 11.5, True), ("ruff · bandit · pytest --cov-fail-under=80", 10, False),
            ("matriz Python 3.11 / 3.12", 10, False), ("corrida demo (replay) en cada push", 10, False)])

    # Salidas
    box("out", 300, 700, 420, 100, [("Proyecto generado", 12.5, True), ("app/ (FastAPI) · tests/ · docs/ · README", 10.5, False),
        ("Dockerfile · .github/workflows/ci.yml", 10.5, False)])
    box("out", 760, 700, 300, 100, [("Métricas e informe", 12.5, True), ("metrics.json · REPORT.md", 10.5, False),
        ("tiempo, tokens, defectos detectados", 10.5, False)])
    edge([(510, 660), (510, 700)], "flow")
    label(520, 685, "genera", 10, "start")
    edge([(910, 660), (910, 700)], "flow")
    label(920, 685, "registra", 10, "start")

    # Usuario <-> AgentForge
    edge([(220, 137), (330, 137)], "flow")
    label(260, 127, "requerimiento", 10)
    edge([(220, 208), (330, 208)], "feedback", heads="both", dashed=True)
    label(260, 224, "aprobación", 10)
    label(260, 236, "humana", 10)
    label(260, 248, "(opcional)", 10)
    edge([(300, 750), (140, 750), (140, 260)], "flow")
    label(150, 520, "proyecto verificado", 10, "start")
    label(150, 534, "+ informe de calidad", 10, "start")

    # Proyecto -> GitHub
    if final:
        edge([(510, 800), (510, 828), (1100, 828), (1100, 530), (1140, 530)], "flow")
        label(800, 820, "git push → PR → integración continua", 10)
    else:
        edge([(510, 800), (510, 828), (1305, 828), (1305, 660)], "flow")
        label(900, 820, "git push → dispara la integración continua", 10)

    if final:
        # Cambios de la arquitectura final: servidor MCP y contexto para agentes
        box("mcp", 1140, 12, 330, 40, [("Clientes MCP (nuevo)", 11.5, True),
            ("Claude Desktop · Claude Code · otros agentes", 10, False)])
        box("mcp", 1140, 100, 330, 92, [("Servidor MCP · agentforge-mcp (nuevo)", 11.5, True),
            ("transporte stdio · SDK oficial de MCP", 10, False),
            ("list_gates · check_project · run_demo · get_report", 10, False),
            ("raíz acotada: AGENTFORGE_MCP_ROOT", 10, False)])
        edge([(1305, 52), (1305, 100)], "mcp", heads="both")
        label(1315, 80, "stdio", 10, "start", color=LINE["mcp"])
        edge([(1140, 137), (1030, 137)], "mcp")
        label(1100, 129, "agentforge.api", 9, color=LINE["mcp"])
        box("mcp", 1160, 700, 290, 100, [("Contexto para agentes (nuevo)", 11.5, True),
            ("AGENTS.md · CLAUDE.md", 10, False), ("skills/agentforge-check/SKILL.md", 10, False),
            ("prompts/*.md de los 6 agentes", 10, False)])




# ------------------------------------------------------------------------- SVG
def svg() -> str:
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
           f'<rect width="{W}" height="{H}" fill="white"/>', "<defs>"]
    for name, color in LINE.items():
        out.append(f'<marker id="a-{name}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
                   f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>')
    out.append("</defs>")
    for b in sorted(boxes, key=lambda b: not b["container"]):
        fill, stroke = PALETTE[b["kind"]]
        dash = ' stroke-dasharray="6 4"' if b["container"] else ""
        out.append(f'<rect x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" rx="10" '
                   f'fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash}/>')
        if b["container"]:
            text, size, bold = b["lines"][0]
            out.append(f'<text x="{b["x"] + 16}" y="{b["y"] + 24}" font-size="{size}" font-weight="bold" fill="{stroke}">{escape(text)}</text>')
            continue
        n = len(b["lines"])
        gap = 15
        y0 = b["y"] + b["h"] / 2 - (n - 1) * gap / 2 + 4
        for k, (text, size, bold) in enumerate(b["lines"]):
            weight = ' font-weight="bold"' if bold else ""
            out.append(f'<text x="{b["x"] + b["w"] / 2}" y="{y0 + k * gap:.1f}" text-anchor="middle" font-size="{size}"{weight} '
                       f'fill="#1B1B1B">{escape(text)}</text>')
    for e in edges:
        color = LINE[e["style"]]
        pts = " ".join(f"{x},{y}" for x, y in e["points"])
        start = f' marker-start="url(#a-{e["style"]})"' if e["heads"] == "both" else ""
        dash = ' stroke-dasharray="6 4"' if e["dashed"] else ""
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.8"{dash} '
                   f'marker-end="url(#a-{e["style"]})"{start}/>')
    for t in labels:
        weight = ' font-weight="bold"' if t["bold"] else ""
        out.append(f'<text x="{t["x"]}" y="{t["y"]}" text-anchor="{t["anchor"]}" font-size="{t["size"]}"{weight} '
                   f'fill="{t["color"]}">{escape(t["text"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


# --------------------------------------------------------------------- draw.io
def attr(text: str) -> str:
    """Escapa texto para usarlo dentro de un atributo XML entre comillas dobles."""
    return escape(text, {'"': "&quot;"})


def drawio() -> str:
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    n = 2

    def html(lines):
        parts = []
        for text, size, bold in lines:
            t = escape(text)
            t = f"<b>{t}</b>" if bold else t
            parts.append(f'<font style="font-size:{size}px">{t}</font>')
        return attr("<br>".join(parts))

    for b in sorted(boxes, key=lambda b: not b["container"]):
        fill, stroke = PALETTE[b["kind"]]
        if b["container"]:
            style = (f"rounded=1;arcSize=3;whiteSpace=wrap;html=1;dashed=1;fillColor={fill};strokeColor={stroke};"
                     "verticalAlign=top;align=left;spacingLeft=14;spacingTop=4;")
            value = html([(b["lines"][0][0], b["lines"][0][1], True)])
        else:
            style = f"rounded=1;arcSize=8;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};align=center;verticalAlign=middle;"
            value = html(b["lines"])
        cells.append(f'<mxCell id="n{n}" value="{value}" style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{b["x"]}" y="{b["y"]}" width="{b["w"]}" height="{b["h"]}" as="geometry"/></mxCell>')
        n += 1
    for e in edges:
        color = LINE[e["style"]]
        style = (f"endArrow=classic;startArrow={'classic' if e['heads'] == 'both' else 'none'};html=1;rounded=0;"
                 f"strokeColor={color};strokeWidth=1.8;{'dashed=1;' if e['dashed'] else ''}")
        (sx, sy), (tx, ty) = e["points"][0], e["points"][-1]
        mids = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in e["points"][1:-1])
        arr = f'<Array as="points">{mids}</Array>' if mids else ""
        cells.append(f'<mxCell id="e{n}" style="{style}" edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
                     f'<mxPoint x="{sx}" y="{sy}" as="sourcePoint"/><mxPoint x="{tx}" y="{ty}" as="targetPoint"/>{arr}'
                     f"</mxGeometry></mxCell>")
        n += 1
    for t in labels:
        width = max(60, int(len(t["text"]) * t["size"] * 0.62))
        x = t["x"] - width / 2 if t["anchor"] == "middle" else t["x"]
        style = (f"text;html=1;strokeColor=none;fillColor=none;align={'center' if t['anchor'] == 'middle' else 'left'};"
                 f"verticalAlign=middle;fontSize={t['size']};fontColor={t['color']};{'fontStyle=1;' if t['bold'] else ''}")
        cells.append(f'<mxCell id="t{n}" value="{attr(t["text"])}" style="{style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x:.0f}" y="{t["y"] - t["size"] - 2:.0f}" width="{width}" height="{t["size"] + 8}" as="geometry"/></mxCell>')
        n += 1
    body = "\n        ".join(cells)
    return (f'<mxfile host="app.diagrams.net"><diagram id="agentforge-arch" name="Arquitectura AgentForge">'
            f'<mxGraphModel dx="1500" dy="860" grid="1" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
            f'fold="1" page="1" pageScale="1" pageWidth="{W}" pageHeight="{H}" math="0" shadow="0"><root>\n        {body}\n'
            f"      </root></mxGraphModel></diagram></mxfile>\n")


def write_variant(variant: str) -> None:
    build(variant)
    stem = f"architecture_{variant}"
    (OUT / f"{stem}.svg").write_text(svg(), encoding="utf-8")
    (OUT / f"{stem}.drawio").write_text(drawio(), encoding="utf-8")
    converter = shutil.which("rsvg-convert")
    if converter:
        subprocess.run(  # nosec B603
            [converter, "-w", str(W * 2), "-b", "white", "-o", str(OUT / f"{stem}.png"), str(OUT / f"{stem}.svg")],
            check=True,
        )
        print(f"Generados: {stem}.svg, {stem}.drawio, {stem}.png")
    else:
        print(f"Generados: {stem}.svg, {stem}.drawio (sin PNG: falta rsvg-convert)")


def main() -> None:
    requested = sys.argv[1:] or list(VARIANTS)
    unknown = [v for v in requested if v not in VARIANTS]
    if unknown:
        sys.exit(f"Variante desconocida: {', '.join(unknown)} (opciones: {', '.join(VARIANTS)})")
    for variant in requested:
        write_variant(variant)


if __name__ == "__main__":
    main()
