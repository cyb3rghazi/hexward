"""
Bandit output formatter plugin.

Registered as:
  bandit -f hexward
  bandit -f aegis          (legacy alias)

Environment variables (Bandit passes no CLI args to formatters):
  HEXWARD_PROVIDER       local | openai
  HEXWARD_MODEL          model id
  HEXWARD_API_BASE       OpenAI-compatible base URL
  HEXWARD_API_KEY        API key
  HEXWARD_MIN_SEVERITY   LOW | MEDIUM | HIGH
  HEXWARD_LIMIT          only explain the first N findings
  HEXWARD_MAX_NEW_TOKENS generation limit
  HEXWARD_LOAD_IN_4BIT   true/false
  HEXWARD_DEVICE_MAP     auto | cpu | ...
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from hexward.ast_extractor import enrich_findings
from hexward.config import get_setting
from hexward.providers import make_completer
from hexward.remediator import SEVERITY_ORDER, remediate_finding

# Replaceable in tests
completer_factory = make_completer


def _format_text(finding: dict, index: int) -> str:
    out = [
        f"\n[{index}] >> [{finding.get('severity')}/{finding.get('confidence')}] "
        f"{finding.get('test_id')}: {finding.get('issue_text')}",
        f"    Location: {finding.get('file') or finding.get('filename')}:{finding.get('line_number')}"
        + (f"  (CWE-{finding['cwe']})" if finding.get("cwe") else ""),
    ]
    ctx = finding.get("ast_context") or {}
    if ctx:
        out.append(f"    Scope:    {ctx.get('scope_type')} {ctx.get('scope_name')}")
    rem = finding.get("remediation")
    if rem:
        out += [
            f"    Verdict:  {rem['verdict']} — {rem['verdict_reason']}",
            f"    Why:      {rem['explanation']}",
            f"    Fix:      {rem['fix_summary']}",
        ]
        if rem.get("fixed_code", "").strip():
            out.append("    Suggested code:")
            out += [f"        {line}" for line in rem["fixed_code"].splitlines()]
    elif finding.get("remediation_error"):
        out.append(f"    (no LLM suggestion: {finding['remediation_error']})")
    return "\n".join(out)


def report(manager, fileobj, sev_level, conf_level, lines=-1):
    """Bandit formatter entry point."""
    issues = manager.get_issue_list(sev_level, conf_level)
    raw = [issue.as_dict(with_code=True) for issue in issues]
    # Normalise keys
    for item in raw:
        item.setdefault("file", item.get("filename", ""))
    findings = enrich_findings(raw, Path.cwd())

    min_sev = str(get_setting("min_severity", "LOW")).upper()
    if min_sev not in SEVERITY_ORDER:
        raise ValueError(f"Invalid HEXWARD_MIN_SEVERITY {min_sev!r}; choose LOW, MEDIUM, or HIGH")
    threshold = SEVERITY_ORDER[min_sev]
    limit = get_setting("limit")
    todo = [
        f for f in findings
        if SEVERITY_ORDER.get(str(f.get("severity")).upper(), 0) >= threshold
    ]
    if limit is not None:
        limit = int(limit)
        if limit < 0:
            raise ValueError("HEXWARD_LIMIT must be zero or a positive integer")
        todo = todo[:limit]

    complete = None
    if todo:
        try:
            provider = get_setting("provider")
            complete = completer_factory(
                provider=provider,
                model=(get_setting("api_model") if provider in ("openai", "api", "openai_compatible", "choose", None) else get_setting("model")),
                max_new_tokens=get_setting("max_new_tokens"),
                device_map=get_setting("device_map"),
                load_in_4bit=get_setting("load_in_4bit"),
                api_base=get_setting("api_base"),
                api_key=get_setting("api_key"),
            )
        except Exception as error:
            print(
                f"hexward: LLM unavailable, showing findings only: {error}",
                file=sys.stderr,
            )

    for i, f in enumerate(todo, 1):
        if complete:
            f = remediate_finding(f, complete)
        fileobj.write(_format_text(f, i) + "\n")

    if not findings:
        fileobj.write("No issues identified.\n")
