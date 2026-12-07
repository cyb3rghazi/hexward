"""Config resolution tests."""
from __future__ import annotations

import os

from hexward.config import DEFAULT_LOCAL_MODEL, resolve_model, resolve_provider


def test_default_provider(monkeypatch):
    monkeypatch.delenv("HEXWARD_PROVIDER", raising=False)
    # May still read a config file; just ensure it returns a string
    assert isinstance(resolve_provider(), str)


def test_resolve_model_explicit():
    model, source = resolve_model("my/custom-model")
    assert model == "my/custom-model"
    assert "command-line" in source


def test_resolve_model_env(monkeypatch):
    monkeypatch.setenv("HEXWARD_MODEL", "env-model")
    model, source = resolve_model(None)
    assert model == "env-model"


def test_save_settings_escapes_toml_and_restricts_permissions(tmp_path, monkeypatch):
    import stat
    import hexward.config as config
    monkeypatch.setattr(config, "_CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "_CONFIG_FILE", tmp_path / "config.toml")
    path = config.save_settings(provider="openai", api_key='secret "quoted"\nvalue')
    loaded = config._load_toml(path)
    assert loaded["api_key"] == 'secret "quoted"\nvalue'
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
