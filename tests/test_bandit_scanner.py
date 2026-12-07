from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from hexward.bandit_scanner import run_bandit


def test_bandit_startup_failure_has_actionable_error(tmp_path, monkeypatch):
    source = tmp_path / "app.py"
    source.write_text("print('hello')\n", encoding="utf-8")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 1, stdout="", stderr="No module named bandit"
        ),
    )
    with pytest.raises(RuntimeError, match="No module named bandit"):
        run_bandit(source)
