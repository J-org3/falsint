"""Command line entry point for Falsint."""

import argparse
import csv
import json
from datetime import date
from pathlib import Path
import sys

from . import __version__
from .audit import Catalog, DATA, audit, parse_date
from .output import export, render
from .readers import parse


def arguments(argv):
    parser = argparse.ArgumentParser(
        prog="falsint", description="Review saved Sherlock and Maigret exports offline.",
        epilog="Start with 'falsint demo'. Use 'falsint audit --help' for import options.",
    )
    parser.add_argument("--version", action="version", version=f"Falsint {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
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
    return parser.parse_args(argv)


def read_inputs(paths):
    for number, path in enumerate(paths, 1):
        try:
            if isinstance(path, Path) and not path.is_file():
                raise ValueError("expected an existing local file")
            text = path.read_text(encoding="utf-8-sig")
            yield from parse(text, Path(path.name).suffix, f"S{number}")
        except (ValueError, csv.Error, OSError) as exc:
            raise ValueError(f"S{number} ({path.name!r}): {exc}") from exc


def main(argv=None):
    args = arguments(argv)
    try:
        custom = getattr(args, "catalog", None)
        catalog = Catalog(custom.read_bytes() if custom else None)
        if args.command == "catalog":
            print(f"Falsint catalog  /  {sum(catalog.counts.values())} entries")
            for tool, count in sorted(catalog.counts.items()):
                print(f"{tool:<12} {count}")
            print(f"SHA-256  {catalog.digest}")
            if args.all:
                for (tool, site), entries in sorted(catalog.by_site.items()):
                    for entry in entries:
                        print(tool, site, entry["merged_on"], entry["reference"], entry["note"])
            return 0
        if args.command == "demo":
            paths = [DATA.joinpath("demo.csv"), DATA.joinpath("demo.ndjson")]
            captured = date(2026, 11, 1)
        else:
            paths, captured = args.inputs, args.captured_on
        report = audit(read_inputs(paths), catalog, captured)
        report["demo"] = args.command == "demo"
        if args.output:
            content = export(report, args.output.suffix.lower())
            with args.output.open("x", encoding="utf-8", newline="") as stream:
                stream.write(content)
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
