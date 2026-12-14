"""Configuración y contexto compartido entre agentes, gates y orquestador."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODEL = "claude-sonnet-5-5"


@dataclass(frozen=True)
class Config:
    """Parámetros de calidad y de ejecución del pipeline."""

    min_coverage: float = 80.0
    min_tests: int = 5
    min_user_stories: int = 3
    min_endpoints: int = 3
    max_attempts: int = 3
    max_rework_rounds: int = 2
    gate_timeout_s: int = 180
    max_tokens: int = 12000
    model: str = field(default_factory=lambda: os.environ.get("AGENTFORGE_MODEL", DEFAULT_MODEL))


@dataclass
class PipelineContext:
    """Estado mutable de una corrida: requerimiento, carpeta de trabajo y artefactos."""

    requirement: str
    workdir: Path
    docs: dict[str, str] = field(default_factory=dict)
    gate_metrics: dict[str, dict] = field(default_factory=dict)
