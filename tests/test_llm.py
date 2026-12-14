import json
from types import SimpleNamespace

import pytest

from agentforge.llm import AnthropicClient, LLMError, ReplayClient


def make_cassette(tmp_path, sequence, files):
    (tmp_path / "cassette.json").write_text(json.dumps({"sequence": sequence}))
    for name, content in files.items():
        (tmp_path / name).write_text(content, encoding="utf-8")
    return tmp_path


def test_replay_returns_responses_in_order_per_stage(tmp_path):
    cassette = make_cassette(
        tmp_path,
        {"code": ["c1.txt", "c2.txt"], "tests": ["t1.txt"]},
        {"c1.txt": "primero", "c2.txt": "segundo", "t1.txt": "pruebas"},
    )
    client = ReplayClient(cassette)
    assert client.complete(stage="code", system="", prompt="").text == "primero"
    assert client.complete(stage="tests", system="", prompt="").text == "pruebas"
    assert client.complete(stage="code", system="", prompt="").text == "segundo"


def test_replay_raises_when_stage_runs_out_of_responses(tmp_path):
    client = ReplayClient(make_cassette(tmp_path, {"code": ["c1.txt"]}, {"c1.txt": "x"}))
    client.complete(stage="code", system="", prompt="")
    with pytest.raises(LLMError, match="#2"):
        client.complete(stage="code", system="", prompt="")
    with pytest.raises(LLMError):
        client.complete(stage="desconocida", system="", prompt="")


def test_replay_rejects_missing_or_invalid_cassette(tmp_path):
    with pytest.raises(LLMError, match="No existe"):
        ReplayClient(tmp_path)
    (tmp_path / "cassette.json").write_text("{no es json")
    with pytest.raises(LLMError, match="inválido"):
        ReplayClient(tmp_path)
    (tmp_path / "cassette.json").write_text(json.dumps({"otra_cosa": 1}))
    with pytest.raises(LLMError, match="inválido"):
        ReplayClient(tmp_path)


def test_replay_rejects_response_files_outside_the_cassette(tmp_path):
    cassette = tmp_path / "cassette"
    cassette.mkdir()
    (tmp_path / "secreto.txt").write_text("secreto")
    make_cassette(cassette, {"code": ["../secreto.txt", "falta.txt"]}, {})
    client = ReplayClient(cassette)
    with pytest.raises(LLMError, match="inválido"):
        client.complete(stage="code", system="", prompt="")


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.response


def fake_anthropic(response=None, error=None):
    messages = FakeMessages(response, error)
    return SimpleNamespace(messages=messages), messages


def test_anthropic_client_sends_request_and_reads_usage():
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="hola "),
            SimpleNamespace(type="text", text="mundo"),
        ],
        usage=SimpleNamespace(input_tokens=11, output_tokens=7),
    )
    sdk, messages = fake_anthropic(response)
    client = AnthropicClient(model="modelo-x", max_tokens=500, client=sdk)
    result = client.complete(stage="code", system="SYS", prompt="PROMPT")
    assert result.text == "hola mundo"
    assert (result.input_tokens, result.output_tokens) == (11, 7)
    assert result.model == "modelo-x"
    assert messages.kwargs["system"] == "SYS"
    assert messages.kwargs["messages"] == [{"role": "user", "content": "PROMPT"}]
    assert messages.kwargs["max_tokens"] == 500


def test_anthropic_client_wraps_api_errors_and_rejects_empty_text():
    sdk, _ = fake_anthropic(error=RuntimeError("503"))
    with pytest.raises(LLMError, match="503"):
        AnthropicClient(client=sdk).complete(stage="code", system="", prompt="")
    empty = SimpleNamespace(content=[SimpleNamespace(type="text", text="  ")], usage=None)
    sdk, _ = fake_anthropic(empty)
    with pytest.raises(LLMError, match="vacía"):
        AnthropicClient(client=sdk).complete(stage="code", system="", prompt="")


def test_anthropic_client_requires_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(LLMError, match="ANTHROPIC_API_KEY"):
        AnthropicClient()


def test_anthropic_client_builds_sdk_client_when_key_is_present(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-no-real")
    client = AnthropicClient(model="m")
    assert client.model == "m"
