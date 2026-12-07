"""Provider factory smoke tests (no real model download)."""
from __future__ import annotations

import pytest

from hexward.providers import make_completer


def test_unknown_provider_raises():
    with pytest.raises(ValueError, match="Unknown provider"):
        make_completer(provider="not-a-real-backend")


def test_openai_completer_builds_without_key_for_localhost():
    # Should not raise on construction; actual call would need a server
    completer = make_completer(
        provider="openai",
        model="dummy",
        api_base="http://localhost:11434/v1",
        api_key=None,
    )
    assert callable(completer)


def test_choose_provider_requires_interactive_terminal(monkeypatch):
    import sys
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(RuntimeError, match="No LLM provider has been selected"):
        make_completer(provider="choose")


def test_api_provider_does_not_reuse_local_model(monkeypatch):
    import hexward.providers as providers
    monkeypatch.setattr(providers, "get_setting", lambda key, default=None: {
        "model": "org/local-coder",
        "api_model": "gpt-test",
        "api_base": "http://localhost:11434/v1",
        "api_key": None,
        "max_new_tokens": 128,
    }.get(key, default))
    captured = {}
    class FakeClient:
        def __init__(self, **kwargs):
            pass
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    captured.update(kwargs)
                    class Response:
                        class Choice:
                            class Message:
                                content = "ok"
                            message = Message()
                        choices = [Choice()]
                    return Response()
    import sys
    monkeypatch.setitem(sys.modules, "openai", type("OpenAIModule", (), {"OpenAI": FakeClient}))
    completer = providers.make_openai_completer()
    assert completer("system", "user") == "ok"
    assert captured["model"] == "gpt-test"


def test_remote_api_requires_key(monkeypatch):
    import hexward.providers as providers
    monkeypatch.setattr(providers, "get_setting", lambda key, default=None: {
        "api_model": "gpt-test", "api_base": "https://api.example.test/v1",
        "api_key": None, "max_new_tokens": 128,
    }.get(key, default))
    with pytest.raises(RuntimeError, match="No API key configured"):
        providers.make_openai_completer()
