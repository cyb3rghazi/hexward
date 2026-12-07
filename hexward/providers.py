"""
LLM backends.

- local: Hugging Face transformers (CPU-friendly defaults + optional 4-bit)
- openai / openai_compatible: any OpenAI-style Chat Completions API
  (OpenAI, Groq, OpenRouter, Together, local Ollama/vLLM with OpenAI shim, etc.)
"""
from __future__ import annotations

import ipaddress
import os
import sys
from urllib.parse import urlparse
from typing import Any, Callable

from hexward.config import (
    DEFAULT_LOCAL_MODEL,
    DEFAULT_MAX_NEW_TOKENS,
    get_setting,
    resolve_model,
    resolve_provider,
    save_provider_choice,
)

Completer = Callable[[str, str], str]


# ---------------------------------------------------------------------------
# Local (transformers) backend
# ---------------------------------------------------------------------------

CURATED_LOCAL = [
    # (id, approx GB, note)
    ("Qwen/Qwen2.5-Coder-0.5B-Instruct", 1.0, "tiny: best chance on pure CPU / low RAM"),
    ("Qwen/Qwen2.5-Coder-1.5B-Instruct", 3.1, "recommended default for CPU / small GPU"),
    ("Qwen/Qwen2.5-Coder-3B-Instruct", 6.2, "better quality, still workable on many machines"),
    ("Qwen/Qwen2.5-Coder-7B-Instruct", 15.0, "high quality, needs GPU or lots of RAM"),
]


def is_local_dir(model: str) -> bool:
    from pathlib import Path
    return Path(model).is_dir()


def is_downloaded(model: str) -> bool:
    if is_local_dir(model):
        return True
    try:
        from huggingface_hub import try_to_load_from_cache
        return isinstance(try_to_load_from_cache(model, "config.json"), str)
    except Exception:
        return False


def make_local_completer(
    model: str | None = None,
    max_new_tokens: int | None = None,
    device_map: str | None = None,
    load_in_4bit: bool | None = None,
) -> Completer:
    """
    Load a Hugging Face chat model in-process.

    Defaults are tuned for small developers / CPU:
    - 1.5B class model
    - device_map="auto" (CPU if no GPU)
    - optional 4-bit quantization when bitsandbytes is installed
    """
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as err:
        raise RuntimeError(
            "Local models require the [local] extra:\n"
            "  pip install 'hexward[local]'\n"
            "Or use an API provider instead:\n"
            "  hexward scan . --provider openai --model gpt-4o-mini"
        ) from err

    model_id, source = resolve_model(model)
    max_new_tokens = max_new_tokens or int(get_setting("max_new_tokens", DEFAULT_MAX_NEW_TOKENS))
    device_map = device_map or str(get_setting("device_map", "auto"))
    if load_in_4bit is None:
        load_in_4bit = bool(get_setting("load_in_4bit", False))

    if not is_downloaded(model_id):
        size_note = next((f"~{gb:g} GB " for m, gb, _ in CURATED_LOCAL if m == model_id), "")
        print(
            f"hexward: first use of {model_id}: downloading {size_note}"
            f"(one-time, then cached). Chosen via {source}.",
            file=sys.stderr,
        )

    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)

    load_kwargs: dict[str, Any] = {
        "device_map": device_map,
        "trust_remote_code": False,
    }

    # Prefer lower memory when user asked for 4-bit and the library is present
    if load_in_4bit:
        try:
            from transformers import BitsAndBytesConfig
            load_kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True)
            load_kwargs["torch_dtype"] = torch.float16
        except Exception:
            print(
                "hexward: 4-bit requested but bitsandbytes unavailable; "
                "loading in default precision.",
                file=sys.stderr,
            )
            load_kwargs["torch_dtype"] = "auto"
    else:
        load_kwargs["torch_dtype"] = "auto"

    try:
        llm = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
    except OSError as err:
        raise RuntimeError(
            f"Could not load model {model_id!r}. "
            f"Check the name, network (first download), or disk space: {err}"
        ) from err

    llm.eval()

    def complete(system: str, user: str) -> str:
        chat = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        inputs = tokenizer.apply_chat_template(
            chat,
            add_generation_prompt=True,
            return_tensors="pt",
            return_dict=True,
        )
        # Move to the same device as the model
        try:
            device = next(llm.parameters()).device
            inputs = {k: v.to(device) for k, v in inputs.items()}
        except Exception:
            pass

        with torch.no_grad():
            output = llm.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
            )
        new_tokens = output[0][inputs["input_ids"].shape[1] :]
        return tokenizer.decode(new_tokens, skip_special_tokens=True)

    return complete


# ---------------------------------------------------------------------------
# OpenAI-compatible backend
# ---------------------------------------------------------------------------

def make_openai_completer(
    model: str | None = None,
    api_key: str | None = None,
    api_base: str | None = None,
    max_tokens: int | None = None,
) -> Completer:
    """
    Any OpenAI Chat Completions compatible endpoint.

    Works with:
      - OpenAI (api.openai.com)
      - Groq, OpenRouter, Together, Fireworks, DeepSeek, ...
      - Local servers: Ollama (`http://localhost:11434/v1`), vLLM, LM Studio, etc.
    """
    model_id = model or get_setting("api_model") or "gpt-4o-mini"
    api_key = api_key or get_setting("api_key") or os.environ.get("OPENAI_API_KEY")
    api_base = api_base or get_setting("api_base") or os.environ.get("OPENAI_BASE_URL")
    max_tokens = max_tokens or int(get_setting("max_new_tokens", DEFAULT_MAX_NEW_TOKENS))

    local_endpoint = False
    if api_base:
        try:
            host = (urlparse(api_base).hostname or "").lower()
            local_endpoint = host == "localhost" or host.endswith(".localhost")
            if not local_endpoint:
                local_endpoint = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local_endpoint = False
    if not api_key and not local_endpoint:
        raise RuntimeError(
            "No API key configured. Set HEXWARD_API_KEY or OPENAI_API_KEY, "
            "or provide an API key with --api-key. Local loopback endpoints may omit it."
        )
    api_key = api_key or "no-key-required"

    try:
        from openai import OpenAI
    except ImportError:
        # Fallback to raw httpx so the openai package is optional
        return _make_httpx_openai_completer(model_id, api_key, api_base, max_tokens)

    client_kwargs: dict[str, Any] = {"api_key": api_key or "no-key"}
    if api_base:
        client_kwargs["base_url"] = api_base

    client = OpenAI(**client_kwargs)

    def complete(system: str, user: str) -> str:
        resp = client.chat.completions.create(
            model=model_id,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0,
            max_tokens=max_tokens,
        )
        return (resp.choices[0].message.content or "").strip()

    return complete


def _make_httpx_openai_completer(
    model: str | None,
    api_key: str | None,
    api_base: str | None,
    max_tokens: int | None,
) -> Completer:
    """Minimal OpenAI-compatible client using only httpx (no openai package)."""
    import httpx

    model_id = model or get_setting("api_model") or "gpt-4o-mini"
    api_key = api_key or get_setting("api_key") or os.environ.get("OPENAI_API_KEY") or "no-key"
    base = (api_base or get_setting("api_base") or os.environ.get("OPENAI_BASE_URL")
            or "https://api.openai.com/v1").rstrip("/")
    max_tokens = max_tokens or int(get_setting("max_new_tokens", DEFAULT_MAX_NEW_TOKENS))

    def complete(system: str, user: str) -> str:
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=120.0) as client:
            r = client.post(f"{base}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
        return (data["choices"][0]["message"]["content"] or "").strip()

    return complete


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def make_completer(
    provider: str | None = None,
    model: str | None = None,
    **kwargs: Any,
) -> Completer:
    """
    Create a completer for the requested provider.

    provider: "local" | "openai" | "openai_compatible" (aliases: "api", "groq", ...)
    """
    prov = (provider or resolve_provider()).lower().strip()
    if prov in ("", "choose", "auto"):
        if not sys.stdin.isatty():
            raise RuntimeError(
                "No LLM provider has been selected yet. Run interactively to choose "
                "Local or API, or pass --provider local / --provider openai."
            )
        print("\nChoose Hexward's LLM provider:")
        print("  1) Local model (downloads a Hugging Face model; install hexward[local])")
        print("  2) OpenAI-compatible API (OpenAI, Groq, OpenRouter, Ollama, etc.)")
        while True:
            choice = input("Select [1/2]: ").strip()
            if choice in ("1", "2"):
                prov = "local" if choice == "1" else "openai"
                save_provider_choice(prov)
                print(f"Saved provider: {prov}")
                break
            print("Please enter 1 or 2.")

    if prov in ("local", "hf", "transformers", "huggingface"):
        return make_local_completer(model=model, **{
            k: kwargs[k] for k in ("max_new_tokens", "device_map", "load_in_4bit") if k in kwargs
        })

    if prov in ("openai", "openai_compatible", "api", "groq", "openrouter", "ollama", "vllm"):
        return make_openai_completer(
            model=model,
            api_key=kwargs.get("api_key"),
            api_base=kwargs.get("api_base"),
            max_tokens=kwargs.get("max_new_tokens") or kwargs.get("max_tokens"),
        )

    raise ValueError(
        f"Unknown provider {prov!r}. Use 'local' or 'openai' "
        "(OpenAI-compatible endpoints also work with --provider openai --api-base ...)."
    )
