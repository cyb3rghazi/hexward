"""Simple summary of a remediation.json (developer-facing)."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def print_summary(path: str | Path) -> int:
    p = Path(path)
    if not p.is_file():
        print(f"File not found: {p}", file=sys.stderr)
        return 1

    data: list[dict[str, Any]] = json.loads(p.read_text(encoding="utf-8"))
    if not data:
        print("No findings in report.")
        return 0

    verdicts = Counter()
    has_fix = 0
    errors = 0
    for f in data:
        rem = f.get("remediation")
        if rem:
            verdicts[rem.get("verdict", "unknown")] += 1
            if (rem.get("fixed_code") or "").strip():
                has_fix += 1
        elif f.get("remediation_error"):
            errors += 1
        else:
            verdicts["no_remediation"] += 1

    print(f"Findings:          {len(data)}")
    print(f"With suggested fix: {has_fix}")
    print(f"LLM errors:        {errors}")
    print("Verdicts:")
    for k, v in sorted(verdicts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    return 0
