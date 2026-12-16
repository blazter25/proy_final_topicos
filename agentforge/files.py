"""Lectura y escritura segura de los archivos que producen los agentes.

Los agentes devuelven archivos en bloques ``<file path="ruta">contenido</file>``.
Como esa salida viene de un modelo (no es confiable), toda ruta se valida antes de
escribir: nada de rutas absolutas, ``..`` ni escapes de la carpeta de trabajo, y solo
dentro de los prefijos que cada agente tiene permitidos.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

FILE_BLOCK = re.compile(
    r'<file\s+path="(?P<path>[^"]+)"\s*>\r?\n?(?P<body>.*?)\r?\n?</file>',
    re.DOTALL,
)
_FENCE_OPEN = re.compile(r"^```[\w+-]*\s*$")
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:")


class UnsafePathError(ValueError):
    """El agente intentó escribir una ruta inválida o fuera de lo permitido."""


def _strip_fences(body: str) -> str:
    """Quita una cerca de markdown (```python ... ```) que envuelva todo el archivo."""
    lines = body.strip("\n").split("\n")
    if len(lines) >= 2 and _FENCE_OPEN.match(lines[0].strip()) and lines[-1].strip() == "```":
        lines = lines[1:-1]
    return "\n".join(lines)


def parse_file_blocks(text: str) -> dict[str, str]:
    """Extrae ``{ruta: contenido}`` de los bloques ``<file path=...>`` de una respuesta."""
    files: dict[str, str] = {}
    for match in FILE_BLOCK.finditer(text):
        path = match.group("path").strip()
        content = _strip_fences(match.group("body")).rstrip()
        files[path] = content + "\n" if content else ""
    return files


def strip_outer_fence(text: str) -> str:
    """Si todo el texto viene envuelto en una cerca de código, la quita."""
    stripped = text.strip()
    lines = stripped.split("\n")
    if len(lines) >= 2 and _FENCE_OPEN.match(lines[0].strip()) and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip() + "\n"
    return stripped + "\n"


def validate_path(path: str, allowed: tuple[str, ...]) -> str:
    """Valida y normaliza una ruta relativa. Lanza ``UnsafePathError`` si no es aceptable.

    ``allowed`` contiene directorios (terminan en ``/``) o rutas exactas de archivo.
    """
    if not path or "\x00" in path or "\\" in path or _WINDOWS_DRIVE.match(path):
        raise UnsafePathError(f"Ruta inválida: {path!r}")
    posix = PurePosixPath(path)
    if posix.is_absolute() or ".." in posix.parts or not posix.parts:
        raise UnsafePathError(f"Ruta fuera de la carpeta del proyecto: {path!r}")
    normalized = posix.as_posix()
    for rule in allowed:
        if normalized == rule or (rule.endswith("/") and normalized.startswith(rule)):
            return normalized
    raise UnsafePathError(
        f"Ruta no permitida para este agente: {path!r} (permitidas: {', '.join(allowed)})"
    )


def write_files(base: Path, files: dict[str, str], allowed: tuple[str, ...]) -> list[str]:
    """Escribe los archivos bajo ``base``. Valida todo primero: o se escribe todo o nada."""
    root = base.resolve()
    planned: dict[str, tuple[Path, str]] = {}
    for raw_path, content in files.items():
        rel = validate_path(raw_path, allowed)
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            raise UnsafePathError(f"Ruta fuera de la carpeta del proyecto: {raw_path!r}")
        planned[rel] = (target, content)
    for target, content in planned.values():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return sorted(planned)


def read_tree(base: Path, roots: tuple[str, ...], suffixes: tuple[str, ...] = (".py",)) -> dict:
    """Lee los archivos de ``roots`` (relativos a ``base``) con las extensiones dadas."""
    found: dict[str, str] = {}
    for root in roots:
        directory = base / root
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix in suffixes and "__pycache__" not in path.parts:
                found[path.relative_to(base).as_posix()] = path.read_text(encoding="utf-8")
    return found


def render_files(files: dict[str, str]) -> str:
    """Serializa archivos al mismo formato ``<file>`` para incluirlos en un prompt."""
    if not files:
        return "(ninguno)"
    blocks = [
        f'<file path="{path}">\n{content.rstrip()}\n</file>' for path, content in files.items()
    ]
    return "\n\n".join(blocks)
