"""Clientes de LLM: Anthropic (real) y Replay (respuestas pregrabadas, sin red).

Ambos cumplen la misma interfaz, así que el pipeline no sabe cuál usa. Replay permite
correr toda la demo y la integración continua de forma determinista, gratis y offline.
"""

from __future__ import annotations

import json
import os
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from agentforge.context import DEFAULT_MODEL


class LLMError(RuntimeError):
    """Falla al obtener una respuesta del modelo (configuración, red o cassette)."""


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0
    model: str = ""


class LLMClient(Protocol):
    model: str

    def complete(self, *, stage: str, system: str, prompt: str) -> LLMResponse: ...


class AnthropicClient:
    """Cliente real sobre la API de Anthropic (Claude)."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        max_tokens: int = 12000,
        client: Any = None,
    ) -> None:
        self.model = model or os.environ.get("AGENTFORGE_MODEL", DEFAULT_MODEL)
        self.max_tokens = max_tokens
        if client is None:
            key = api_key or os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise LLMError(
                    "Falta ANTHROPIC_API_KEY. Defínela en el entorno o usa --provider replay."
                )
            import anthropic  # import perezoso: replay no necesita el SDK

            client = anthropic.Anthropic(api_key=key)
        self._client = client

    def complete(self, *, stage: str, system: str, prompt: str) -> LLMResponse:
        started = time.perf_counter()
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:  # el SDK lanza varios tipos; se unifican en LLMError
            raise LLMError(f"Error llamando a la API en la etapa '{stage}': {exc}") from exc
        latency = time.perf_counter() - started
        text = "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
        if not text.strip():
            raise LLMError(f"La API devolvió una respuesta vacía en la etapa '{stage}'.")
        usage = getattr(response, "usage", None)
        return LLMResponse(
            text=text,
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,
            latency_s=round(latency, 3),
            model=self.model,
        )


class ReplayClient:
    """Devuelve respuestas pregrabadas, en orden, según la etapa que las pide.

    Un cassette es una carpeta con ``cassette.json`` (``{"sequence": {"etapa": ["a.md",...]}}``)
    y los archivos de respuesta. La n-ésima llamada de una etapa recibe su n-ésimo archivo.
    """

    model = "replay"

    def __init__(self, cassette_dir: Path) -> None:
        self.dir = Path(cassette_dir).resolve()
        index = self.dir / "cassette.json"
        if not index.is_file():
            raise LLMError(f"No existe {index}")
        try:
            self.sequence: dict[str, list[str]] = json.loads(index.read_text("utf-8"))["sequence"]
        except (KeyError, json.JSONDecodeError) as exc:
            raise LLMError(f"cassette.json inválido: {exc}") from exc
        self._calls: dict[str, int] = defaultdict(int)

    def complete(self, *, stage: str, system: str, prompt: str) -> LLMResponse:
        position = self._calls[stage]
        responses = self.sequence.get(stage, [])
        if position >= len(responses):
            raise LLMError(
                f"El cassette no tiene la respuesta #{position + 1} para la etapa '{stage}'."
            )
        path = (self.dir / responses[position]).resolve()
        if not path.is_relative_to(self.dir) or not path.is_file():
            raise LLMError(f"Archivo de cassette inválido: {responses[position]!r}")
        self._calls[stage] += 1
        return LLMResponse(text=path.read_text(encoding="utf-8"), model=self.model)
