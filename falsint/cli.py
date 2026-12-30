"""Command line entry point for Falsint."""

import argparse
import csv
import json
from pathlib import Path
import sys

from . import __version__
from .audit import Catalog, parse_date
from .output import render
from .session import review, save, show_catalog


def arguments(argv):
    parser = argparse.ArgumentParser(
        prog="falsint", description="Review saved Sherlock and Maigret exports offline.",
        epilog="Run 'falsint' in a terminal to start the interactive console. Use 'falsint audit --help' for import options.",
    )
    parser.add_argument("--version", action="version", version=f"Falsint {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    console = commands.add_parser("console", help="open the interactive console")
    console.add_argument("--no-color", action="store_true", help="use plain ASCII")
    console.add_argument("--catalog", type=Path, metavar="FILE", help="use a local catalog CSV")
    review = commands.add_parser("audit", help="review existing local exports")
    review.add_argument("inputs", nargs="+", type=Path, help="CSV, JSON, NDJSON or JSONL paths")
    review.add_argument("--captured-on", type=parse_date, metavar="YYYY-MM-DD",
                        help="shared UTC capture date for all inputs, if known")
    demo = commands.add_parser("demo", help="review bundled synthetic examples")
    catalog = commands.add_parser("catalog", help="show catalog metadata and optionally all sources")
    for action in (review, demo, catalog):
        action.add_argument("--all", action="store_true", help="show all entries")
        if action is not demo:
            action.add_argument("--catalog", type=Path, metavar="FILE", help="use a local catalog CSV")
    for action in (review, demo):
        action.add_argument("-o", "--output", type=Path, metavar="FILE",
                            help="save a full .json or .csv audit to a new file")
        action.add_argument("--json", action="store_true", help="print full JSON instead of text")
        action.add_argument("--fail-on-review", action="store_true",
                            help="return 1 if any group requires review")
    if argv is None:
        argv = sys.argv[1:]
    if not argv and sys.stdin.isatty() and sys.stdout.isatty():
        argv = ["console"]
    return parser.parse_args(argv)


def main(argv=None):
    args = arguments(argv)
    try:
        custom = getattr(args, "catalog", None)
        catalog = Catalog(custom.read_bytes() if custom else None)
        if args.command == "console":
            from .console import Console

            return Console(catalog, args.no_color).loop()
        if args.command == "catalog":
            show_catalog(catalog, args.all)
            return 0
        if args.command == "demo":
            report = review(catalog, [], demo=True)
        else:
            report = review(catalog, args.inputs, args.captured_on)
        if args.output:
            save(report, args.output)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            if report["demo"]:
                print("DEMO  /  Synthetic records with reserved .example URLs\n")
            print(render(report, args.all))
            if args.output:
                print(f"Saved {args.output.name!r}")
        return int(args.fail_on_review and report["summary"]["needs_review"] > 0)
    except FileExistsError:
        print("falsint: output already exists. Choose a new path.", file=sys.stderr)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"falsint: {exc}", file=sys.stderr)
    return 2
