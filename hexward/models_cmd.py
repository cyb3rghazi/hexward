"""`hexward models` subcommands."""
from __future__ import annotations

import sys
from pathlib import Path

from hexward.config import DEFAULT_LOCAL_MODEL, resolve_model, save_model_choice
from hexward.providers import CURATED_LOCAL, is_downloaded, is_local_dir


def models_main(args) -> int:
    action = args.action
    model = args.model

    if action == "list":
        current, source = resolve_model(None)
        print("Curated local models (any Hugging Face id or local folder also works):\n")
        for mid, gb, note in CURATED_LOCAL:
            flags = []
            if mid == current:
                flags.append("in use")
            if is_downloaded(mid):
                flags.append("downloaded")
            flag_str = f"  [{', '.join(flags)}]" if flags else ""
            print(f"  {mid}")
            print(f"      ~{gb:g} GB — {note}{flag_str}")
        print(f"\nCurrently selected: {current}  (via {source})")
        print("Change with:  hexward models use <model-id>")
        return 0

    if action == "current":
        current, source = resolve_model(None)
        print(f"{current}")
        print(f"(chosen via {source})")
        return 0

    if action == "reset":
        path = save_model_choice(DEFAULT_LOCAL_MODEL)
        print(f"Reset to default: {DEFAULT_LOCAL_MODEL}")
        print(f"Saved in {path}")
        return 0

    if action in ("pull", "use"):
        if not model:
            print("Please pass a model id or local folder path.", file=sys.stderr)
            return 2
        if action == "pull" or not is_downloaded(model):
            if is_local_dir(model):
                print(f"Local folder: {model}")
            else:
                print(f"Downloading {model} (one-time, cached by Hugging Face)...")
                try:
                    from huggingface_hub import snapshot_download
                    snapshot_download(model)
                    print("Done.")
                except Exception as err:
                    print(f"Download failed: {err}", file=sys.stderr)
                    return 1
        if action == "use":
            path = save_model_choice(model)
            print(f"Now using: {model}")
            print(f"Saved in {path}")
        return 0

    return 1
