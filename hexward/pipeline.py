"""High-level scan pipeline used by the CLI."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from hexward.ast_extractor import enrich_findings
from hexward.bandit_scanner import run_bandit
from hexward.config import DEFAULT_MIN_SEVERITY, get_setting
from hexward.providers import make_completer
from hexward.remediator import SEVERITY_ORDER, remediate_finding


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def add_scan_arguments(parser) -> None:
    parser.add_argument("target", help="file or directory to scan")
    parser.add_argument(
        "--provider",
        choices=["choose", "local", "openai"],
        default=None,
        help="LLM backend: local (Hugging Face) or openai (OpenAI-compatible API)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model id (HF hub id / local folder, or API model name)",
    )
    parser.add_argument(
        "--api-base",
        default=None,
        help="Base URL for OpenAI-compatible APIs (e.g. http://localhost:11434/v1 for Ollama)",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key (or set HEXWARD_API_KEY / OPENAI_API_KEY)",
    )
    parser.add_argument(
        "--min-severity",
        choices=["LOW", "MEDIUM", "HIGH"],
        default=None,
        help="Only remediate findings at or above this severity",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only process the first N findings",
    )
    parser.add_argument(
        "--skip-llm",
        action="store_true",
        help="Stop after AST enrichment; do not call any LLM",
    )
    parser.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="Load local model in 4-bit (requires bitsandbytes, reduces VRAM/RAM)",
    )
    parser.add_argument(
        "--device-map",
        default=None,
        help='transformers device_map (default "auto"; use "cpu" to force CPU)',
    )
    parser.add_argument(
        "-o", "--output-dir",
        default="hexward_output",
        help="Directory for JSON reports",
    )
    parser.add_argument(
        "--max-new-tokens",
        type=_positive_int,
        default=None,
        help="Generation length limit (must be greater than zero)",
    )


def scan_main(args) -> int:
    target = Path(args.target)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    min_sev = (args.min_severity or get_setting("min_severity") or DEFAULT_MIN_SEVERITY).upper()
    limit = args.limit if args.limit is not None else get_setting("limit")

    print(f"hexward: scanning {target} ...", file=sys.stderr)
    raw = run_bandit(target, out_dir / "bandit_report.json")
    print(f"hexward: Bandit reported {len(raw)} finding(s)", file=sys.stderr)

    enriched = enrich_findings(raw, Path.cwd())
    (out_dir / "enriched_report.json").write_text(
        json.dumps(enriched, indent=2), encoding="utf-8"
    )

    if min_sev not in SEVERITY_ORDER:
        raise ValueError(f"Invalid minimum severity {min_sev!r}; choose LOW, MEDIUM, or HIGH")
    if limit is not None:
        limit = int(limit)
        if limit < 0:
            raise ValueError("--limit must be zero or a positive integer")
    threshold = SEVERITY_ORDER[min_sev]
    selected = [
        f for f in enriched
        if SEVERITY_ORDER.get(str(f.get("severity")).upper(), 0) >= threshold
    ]
    if limit is not None:
        selected = selected[:limit]

    if args.skip_llm or not selected:
        _print_findings(selected if selected else enriched, llm=False)
        print(f"\nReports written under {out_dir}/", file=sys.stderr)
        return 0

    try:
        complete = make_completer(
            provider=args.provider,
            model=args.model,
            api_base=args.api_base,
            api_key=args.api_key,
            max_new_tokens=args.max_new_tokens,
            device_map=args.device_map,
            load_in_4bit=args.load_in_4bit,
        )
    except Exception as err:
        print(f"hexward: LLM unavailable ({err}); showing findings only", file=sys.stderr)
        _print_findings(selected, llm=False)
        return 1

    print(f"hexward: asking LLM about {len(selected)} finding(s) ...", file=sys.stderr)
    results: list[dict[str, Any]] = []
    for i, f in enumerate(selected, 1):
        print(f"  [{i}/{len(selected)}] {f.get('test_id')} @ {f.get('file')}:{f.get('line_number')}", file=sys.stderr)
        results.append(remediate_finding(f, complete))

    (out_dir / "remediation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    _print_findings(results, llm=True)
    print(f"\nReports written under {out_dir}/", file=sys.stderr)
    return 0


def _print_findings(findings: list[dict], llm: bool) -> None:
    try:
        from rich.console import Console
        from rich.panel import Panel
        from rich.syntax import Syntax
        from rich.table import Table
        console = Console()
        use_rich = True
    except ImportError:
        use_rich = False
        console = None

    if not findings:
        print("No findings.")
        return

    for i, f in enumerate(findings, 1):
        header = (
            f"[{i}] {f.get('severity')}/{f.get('confidence')}  "
            f"{f.get('test_id')}: {f.get('issue_text')}"
        )
        loc = f"{f.get('file') or f.get('filename')}:{f.get('line_number')}"
        if use_rich and console:
            table = Table.grid(padding=(0, 1))
            table.add_column(style="bold")
            table.add_column()
            table.add_row("Location", loc)
            ctx = f.get("ast_context") or {}
            if ctx.get("scope_name"):
                table.add_row("Scope", f"{ctx.get('scope_type')} {ctx.get('scope_name')}")
            rem = f.get("remediation")
            if rem:
                table.add_row("Verdict", f"{rem['verdict']} — {rem['verdict_reason']}")
                table.add_row("Why", rem["explanation"])
                table.add_row("Fix", rem["fix_summary"])
            elif f.get("remediation_error"):
                table.add_row("LLM", f"[red]{f['remediation_error']}[/red]")
            console.print(Panel(table, title=header, border_style="cyan"))
            if rem and rem.get("fixed_code", "").strip():
                console.print(Syntax(rem["fixed_code"], "python", theme="monokai", line_numbers=False))
        else:
            print(f"\n{header}")
            print(f"    Location: {loc}")
            ctx = f.get("ast_context") or {}
            if ctx.get("scope_name"):
                print(f"    Scope:    {ctx.get('scope_type')} {ctx.get('scope_name')}")
            rem = f.get("remediation")
            if rem:
                print(f"    Verdict:  {rem['verdict']} — {rem['verdict_reason']}")
                print(f"    Why:      {rem['explanation']}")
                print(f"    Fix:      {rem['fix_summary']}")
                if rem.get("fixed_code", "").strip():
                    print("    Suggested code:")
                    for line in rem["fixed_code"].splitlines():
                        print(f"        {line}")
            elif f.get("remediation_error"):
                print(f"    (no LLM suggestion: {f['remediation_error']})")
