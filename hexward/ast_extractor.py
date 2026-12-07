import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any


def attach_parents(tree: ast.AST) -> None:
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child.parent = parent  # type: ignore[attr-defined]


def find_enclosing_context(tree: ast.AST, lines: list[str], line_no: int) -> dict[str, Any]:
    best_node: ast.AST | None = None
    best_span: int | None = None

    for node in ast.walk(tree):
        start = getattr(node, "lineno", None)
        end = getattr(node, "end_lineno", None)
        if start is not None and end is not None and start <= line_no <= end:
            span = end - start
            if best_span is None or span < best_span:
                best_node = node
                best_span = span

    curr = best_node
    while curr is not None:
        if isinstance(curr, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = getattr(curr, "lineno", 1)
            decorators = getattr(curr, "decorator_list", [])
            if decorators:
                start = min(start, min(d.lineno for d in decorators))
            end = getattr(curr, "end_lineno", len(lines))
            scope_type = (
                "class"
                if isinstance(curr, ast.ClassDef)
                else "async_function"
                if isinstance(curr, ast.AsyncFunctionDef)
                else "function"
            )
            snippet = "\n".join(lines[start - 1 : end])
            return {
                "scope_type": scope_type,
                "scope_name": curr.name,
                "context_start_line": start,
                "context_end_line": end,
                "context_code": snippet,
            }
        curr = getattr(curr, "parent", None)

    return _fallback_context(lines, line_no)


def resolve_source_path(raw_file: str, project_root: Path) -> Path | None:
    """
    Locate a source file named in a Bandit report.

    Reports are often generated on another machine, so absolute paths may not
    exist locally. Try the path as given, then relative to project_root, then
    progressively shorter trailing parts of the path under project_root.
    """
    if not raw_file:
        return None
    path = Path(raw_file)
    candidates = [path] if path.is_absolute() else [project_root / path]
    parts = path.parts[1:] if path.is_absolute() else path.parts
    for i in range(len(parts)):
        candidates.append(project_root.joinpath(*parts[i:]))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def _fallback_context(lines: list[str], line_no: int) -> dict[str, Any]:
    start = max(1, line_no - 3)
    end = max(start, min(len(lines), line_no + 3))
    return {
        "scope_type": "module",
        "scope_name": "<module>",
        "context_start_line": start,
        "context_end_line": end,
        "context_code": "\n".join(lines[start - 1 : end]),
    }


def enrich_findings(raw_findings: list[dict[str, Any]], project_root: Path) -> list[dict[str, Any]]:
    """Add AST context to raw Bandit result dicts (as found under a report's "results")."""
    project_root = project_root.resolve()

    file_cache: dict[str, tuple[ast.AST | None, list[str]] | None] = {}
    enriched: list[dict[str, Any]] = []

    for item in raw_findings:
        raw_file = item.get("filename") or item.get("file", "")
        file_path = resolve_source_path(raw_file, project_root)
        line_no = int(item.get("line_number") or item.get("line_start") or 1)

        if file_path is None:
            print(f"warning: source file not found, no context: {raw_file}", file=sys.stderr)
            ast_ctx = None
            rel_file = raw_file
        else:
            cache_key = str(file_path)
            if cache_key not in file_cache:
                source = file_path.read_text(encoding="utf-8", errors="replace")
                try:
                    tree: ast.AST | None = ast.parse(source)
                    attach_parents(tree)
                except SyntaxError:
                    tree = None
                file_cache[cache_key] = (tree, source.splitlines())
            tree, lines = file_cache[cache_key]
            if tree is None:
                ast_ctx = _fallback_context(lines, line_no)
            else:
                ast_ctx = find_enclosing_context(tree, lines, line_no)
            try:
                rel_file = file_path.relative_to(project_root).as_posix()
            except ValueError:
                rel_file = str(file_path)

        enriched.append(
            {
                "file": rel_file,
                "line_number": line_no,
                "test_id": item.get("test_id") or item.get("bandit_id"),
                "severity": item.get("issue_severity") or item.get("severity"),
                "confidence": item.get("issue_confidence") or item.get("confidence"),
                "issue_text": item.get("issue_text") or item.get("issue"),
                "cwe": (item.get("issue_cwe") or {}).get("id"),
                "code": item.get("code"),
                "ast_context": ast_ctx,
            }
        )

    return enriched


def enrich_report(report_path: Path, project_root: Path, output_path: Path) -> list[dict[str, Any]]:
    data = json.loads(report_path.read_text(encoding="utf-8"))
    raw_findings = data if isinstance(data, list) else data.get("results", [])
    enriched = enrich_findings(raw_findings, project_root)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(enriched, indent=2), encoding="utf-8")
    return enriched


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Add enclosing function/class context to Bandit findings")
    parser.add_argument("-i", "--input", default="hexward_output/bandit_report.json", help="Bandit JSON report")
    parser.add_argument("-o", "--output", default="hexward_output/enriched_report.json")
    parser.add_argument("--root", default=".", help="project root used to locate the reported files")
    args = parser.parse_args(argv)
    results = enrich_report(Path(args.input), Path(args.root).resolve(), Path(args.output))
    print(f"Enriched {len(results)} findings -> {args.output}")


if __name__ == "__main__":
    main()
