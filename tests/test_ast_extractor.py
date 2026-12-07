"""AST context extraction."""
from __future__ import annotations

from pathlib import Path

from hexward.ast_extractor import enrich_findings


def test_enrich_vuln_sample(vuln_sample: Path):
    raw = [
        {
            "filename": str(vuln_sample),
            "line_number": 8,  # subprocess line inside execute_user_input
            "test_id": "B602",
            "issue_text": "subprocess with shell=True",
            "severity": "HIGH",
            "confidence": "HIGH",
            "code": "subprocess.Popen(cmd, shell=True)",
        }
    ]
    enriched = enrich_findings(raw, vuln_sample.parent)
    assert len(enriched) == 1
    ctx = enriched[0].get("ast_context") or {}
    assert ctx.get("scope_type") in ("function", "module")
    assert "context_code" in ctx
    assert "Popen" in ctx["context_code"] or "subprocess" in ctx["context_code"]
