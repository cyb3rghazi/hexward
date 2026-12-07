"""Shared fixtures."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

SAMPLES = Path(__file__).parent / "samples"


@pytest.fixture
def vuln_sample() -> Path:
    return SAMPLES / "vuln_sample.py"


@pytest.fixture
def fake_completer():
    """Deterministic completer that returns valid remediation JSON."""

    def complete(system: str, user: str) -> str:
        return json.dumps(
            {
                "explanation": "This is a test explanation of the finding.",
                "verdict": "true_positive",
                "verdict_reason": "The flagged pattern is present and reachable.",
                "fix_summary": "Replace the unsafe call with a safe alternative.",
                "fixed_code": "# fixed\npass\n",
            }
        )

    return complete
