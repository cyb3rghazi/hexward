"""Tests for prompt building and response parsing (no real LLM)."""
from __future__ import annotations

import json

from hexward.remediator import build_prompt, parse_response, remediate_finding


def test_build_prompt_includes_context():
    finding = {
        "test_id": "B602",
        "issue_text": "subprocess call with shell=True",
        "severity": "HIGH",
        "confidence": "HIGH",
        "file": "app.py",
        "line_number": 10,
        "ast_context": {
            "scope_type": "function",
            "scope_name": "run",
            "context_code": "subprocess.Popen(cmd, shell=True)",
        },
    }
    prompt = build_prompt(finding)
    assert "B602" in prompt
    assert "shell=True" in prompt
    assert "source_context" in prompt
    assert "untrusted finding payload" in prompt.lower()


def test_parse_response_accepts_plain_json():
    raw = json.dumps(
        {
            "explanation": "Because shell=True is dangerous.",
            "verdict": "true_positive",
            "verdict_reason": "User input reaches the shell.",
            "fix_summary": "Pass a list and shell=False.",
            "fixed_code": "subprocess.Popen(shlex.split(cmd))",
        }
    )
    result = parse_response(raw)
    assert result["verdict"] == "true_positive"
    assert "shell" in result["explanation"].lower() or "dangerous" in result["explanation"].lower()


def test_parse_response_accepts_fenced_json():
    raw = """Here is the analysis:
```json
{"explanation": "x", "verdict": "likely_false_positive", "verdict_reason": "y", "fix_summary": "z", "fixed_code": ""}
```
"""
    result = parse_response(raw)
    assert result["verdict"] == "likely_false_positive"


def test_parse_response_normalises_unknown_verdict():
    raw = json.dumps(
        {
            "explanation": "e",
            "verdict": "maybe",
            "verdict_reason": "r",
            "fix_summary": "f",
            "fixed_code": "",
        }
    )
    result = parse_response(raw)
    assert result["verdict"] == "needs_review"


def test_remediate_finding_with_fake_completer(fake_completer):
    finding = {
        "test_id": "B301",
        "issue_text": "pickle",
        "severity": "MEDIUM",
        "confidence": "HIGH",
        "file": "x.py",
        "line_number": 1,
        "ast_context": {"context_code": "pickle.loads(data)"},
    }
    out = remediate_finding(finding, fake_completer)
    assert "remediation" in out
    assert out["remediation"]["verdict"] == "true_positive"
    assert "remediation_error" not in out


def test_parse_response_rejects_missing_required_fields():
    import pytest
    with pytest.raises(ValueError, match="missing required fields"):
        parse_response('{"verdict":"needs_review"}')


def test_parse_response_rejects_non_string_fields():
    import pytest
    with pytest.raises(ValueError, match="must be a string"):
        parse_response(json.dumps({
            "explanation": [], "verdict": "needs_review", "verdict_reason": "r",
            "fix_summary": "f", "fixed_code": "",
        }))
