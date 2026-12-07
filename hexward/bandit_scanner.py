"""Run Bandit and produce a normalised JSON list of findings."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any


def run_bandit(target: str | Path, output_path: Path | None = None) -> list[dict[str, Any]]:
    """
    Execute Bandit against a file or directory and return a list of finding dicts.
    Optionally write the raw Bandit JSON to output_path.
    """
    target_path = Path(target).resolve()
    if not target_path.exists():
        raise FileNotFoundError(f"Target does not exist: {target_path}")
    if not target_path.is_file() and not target_path.is_dir():
        raise ValueError("Target must be a file or directory.")

    command = [
        sys.executable, "-m", "bandit",
        str(target_path),
        "-f", "json",
        "-q",  # quieter
    ]
    if target_path.is_dir():
        command.insert(3, "-r")

    result = subprocess.run(command, capture_output=True, text=True)

    # Bandit returns 1 when issues are found; that is normal, but a missing
    # executable/module or other startup failure can also return 1 without JSON.
    if result.returncode not in (0, 1):
        raise RuntimeError(f"Bandit execution failed (exit {result.returncode}):\n{result.stderr}")
    if not result.stdout.strip():
        detail = result.stderr.strip() or "Bandit produced no output."
        raise RuntimeError(f"Bandit did not produce a JSON report (exit {result.returncode}):\n{detail}")

    try:
        report = json.loads(result.stdout)
    except json.JSONDecodeError as err:
        raise RuntimeError(
            f"Bandit did not return valid JSON:\n{result.stdout[:500]}\n"
            f"stderr: {result.stderr[:1000]}\n{err}"
        ) from err

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    findings = report.get("results") or []
    # Normalise a couple of field names for the rest of the pipeline
    normalised = []
    for f in findings:
        item = dict(f)
        item.setdefault("file", item.get("filename", ""))
        item.setdefault("line_number", item.get("line_number") or item.get("line_range", [1])[0])
        normalised.append(item)
    return normalised


def main(argv: list[str] | None = None) -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Run Bandit and save JSON findings")
    parser.add_argument("target", help="file or directory to scan")
    parser.add_argument("-o", "--output", default="hexward_output/bandit_report.json")
    args = parser.parse_args(argv)
    findings = run_bandit(args.target, Path(args.output))
    print(f"Found {len(findings)} issue(s). Report: {args.output}")


if __name__ == "__main__":
    main()
