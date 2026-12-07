"""Configuration resolution: env vars, config file, and sensible defaults."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

# Default local model: small enough for many CPUs / modest GPUs
DEFAULT_LOCAL_MODEL = "Qwen/Qwen2.5-Coder-1.5B-Instruct"
DEFAULT_PROVIDER = "choose"  # prompt on first use: local or OpenAI-compatible API
DEFAULT_MAX_NEW_TOKENS = 1024
DEFAULT_MIN_SEVERITY = "LOW"

# Config file locations (XDG-ish)
_CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hexward"
_CONFIG_FILE = _CONFIG_DIR / "config.toml"
# Backward-compatible location from earlier prototypes
_LEGACY_CONFIG = Path.home() / ".aegisai" / "config.json"


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        if sys.version_info >= (3, 11):
            import tomllib
        else:
            import tomli as tomllib  # type: ignore
        with path.open("rb") as f:
            return tomllib.load(f) or {}
    except Exception:
        return {}


def _load_legacy_json() -> dict[str, Any]:
    if not _LEGACY_CONFIG.is_file():
        return {}
    try:
        import json
        return json.loads(_LEGACY_CONFIG.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def load_config() -> dict[str, Any]:
    """Merge config file + environment. Environment always wins."""
    data = _load_toml(_CONFIG_FILE)
    # Soft migration from earlier config location
    legacy = _load_legacy_json()
    if legacy.get("model") and "model" not in data:
        data["model"] = legacy["model"]
    return data


def get_setting(key: str, default: Any = None) -> Any:
    """Resolve a single setting: env → config file → default."""
    env_map = {
        "provider": "HEXWARD_PROVIDER",
        "model": "HEXWARD_MODEL",
        "api_model": "HEXWARD_API_MODEL",
        "api_base": "HEXWARD_API_BASE",
        "api_key": "HEXWARD_API_KEY",
        "max_new_tokens": "HEXWARD_MAX_NEW_TOKENS",
        "min_severity": "HEXWARD_MIN_SEVERITY",
        "limit": "HEXWARD_LIMIT",
        "device_map": "HEXWARD_DEVICE_MAP",
        "load_in_4bit": "HEXWARD_LOAD_IN_4BIT",
    }
    # Also accept the old AEGIS_* names for a smoother transition
    legacy_env = {
        "model": "AEGIS_MODEL",
        "max_new_tokens": "AEGIS_MAX_NEW_TOKENS",
        "min_severity": "AEGIS_MIN_SEVERITY",
        "limit": "AEGIS_LIMIT",
    }

    env_key = env_map.get(key)
    if env_key and os.environ.get(env_key) is not None:
        val = os.environ[env_key]
        if key in ("max_new_tokens", "limit"):
            try:
                return int(val)
            except ValueError:
                return default
        if key == "load_in_4bit":
            return val.lower() in ("1", "true", "yes", "on")
        return val

    leg = legacy_env.get(key)
    if leg and os.environ.get(leg) is not None:
        val = os.environ[leg]
        if key in ("max_new_tokens", "limit"):
            try:
                return int(val)
            except ValueError:
                return default
        return val

    cfg = load_config()
    if key in cfg:
        return cfg[key]
    return default


def resolve_provider() -> str:
    return str(get_setting("provider", DEFAULT_PROVIDER)).lower().strip()


def resolve_model(explicit: str | None = None) -> tuple[str, str]:
    """
    Return (model_id, source_description).
    Priority: explicit arg → env/config → default.
    """
    if explicit:
        return explicit, "command-line --model"
    model = get_setting("model")
    if model:
        return str(model), "config / environment"
    return DEFAULT_LOCAL_MODEL, "built-in default"


def save_settings(**settings: Any) -> Path:
    """Persist settings as valid TOML-compatible scalar values."""
    import json

    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    existing = _load_toml(_CONFIG_FILE)
    existing.update(settings)
    lines = ["# hexward configuration", ""]
    for key, value in sorted(existing.items()):
        if not isinstance(key, str) or not key.replace("_", "").isalnum():
            raise ValueError(f"Invalid configuration key: {key!r}")
        if isinstance(value, bool):
            rendered = str(value).lower()
        elif isinstance(value, (int, float)):
            rendered = str(value)
        elif isinstance(value, str):
            rendered = json.dumps(value, ensure_ascii=False)
        else:
            continue
        lines.append(f"{key} = {rendered}")
    _CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(_CONFIG_FILE, 0o600)
    except OSError:
        pass  # Best effort on platforms without POSIX permission semantics.
    return _CONFIG_FILE


def save_model_choice(model: str) -> Path:
    """Persist the selected local model."""
    return save_settings(model=model)


def save_provider_choice(provider: str) -> Path:
    """Persist the provider selected during first-run setup."""
    if provider not in {"local", "openai"}:
        raise ValueError("provider must be 'local' or 'openai'")
    return save_settings(provider=provider)


def config_path() -> Path:
    return _CONFIG_FILE
