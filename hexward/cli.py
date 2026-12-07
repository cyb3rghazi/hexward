"""The `hexward` / `hx` command."""
from __future__ import annotations

import argparse
import sys

from hexward import __version__
from hexward.pipeline import add_scan_arguments, scan_main


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="hexward",
        description="Bandit findings explained and fixed by local or API LLMs",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="scan a file or folder, enrich findings, ask the LLM")
    add_scan_arguments(scan)

    models = sub.add_parser("models", help="list, download and choose the local LLM")
    models.add_argument(
        "action",
        choices=["list", "current", "pull", "use", "reset"],
        help="list | current | pull <model> | use <model> | reset",
    )
    models.add_argument("model", nargs="?", help="Hugging Face model id or local folder")

    config_p = sub.add_parser("config", help="show or set configuration")
    config_p.add_argument("action", choices=["show", "path"], nargs="?", default="show")

    summary = sub.add_parser("summary", help="summarise a remediation.json")
    summary.add_argument(
        "remediation",
        nargs="?",
        default="hexward_output/remediation.json",
        help="path to remediation.json",
    )

    args = parser.parse_args(argv)

    if args.command == "scan":
        sys.exit(scan_main(args) or 0)
    elif args.command == "models":
        from hexward.models_cmd import models_main
        sys.exit(models_main(args) or 0)
    elif args.command == "config":
        from hexward.config import config_path, load_config
        if args.action == "path":
            print(config_path())
        else:
            cfg = load_config()
            if not cfg:
                print("(no config file yet — defaults will be used)")
                print(f"Config path: {config_path()}")
            else:
                for k, v in cfg.items():
                    display = "********" if k in {"api_key", "token", "secret"} and v else v
                    print(f"{k} = {display}")
        return
    else:  # summary
        from hexward.summary import print_summary
        sys.exit(print_summary(args.remediation) or 0)


if __name__ == "__main__":
    main()
