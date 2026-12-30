"""Shared operations for the batch CLI and interactive sessions."""

import csv
from datetime import date
from pathlib import Path

from .audit import DATA, audit
from .output import export
from .readers import parse


def read_inputs(paths):
    for number, path in enumerate(paths, 1):
        try:
            if isinstance(path, Path) and not path.is_file():
                raise ValueError("expected an existing local file")
            text = path.read_text(encoding="utf-8-sig")
            yield from parse(text, Path(path.name).suffix, f"S{number}")
        except (ValueError, csv.Error, OSError) as exc:
            raise ValueError(f"S{number} ({path.name!r}): {exc}") from exc


def review(catalog, paths, captured=None, *, demo=False):
    if demo:
        paths = [DATA.joinpath("demo.csv"), DATA.joinpath("demo.ndjson")]
        captured = date(2026, 11, 1)
    if not paths:
        raise ValueError("No inputs. Use set inputs FILE [FILE ...] first.")
    report = audit(read_inputs(paths), catalog, captured)
    report["demo"] = demo
    return report


def save(report, path):
    content = export(report, path.suffix.lower())
    with path.open("x", encoding="utf-8", newline="") as stream:
        stream.write(content)


def show_catalog(catalog, verbose):
    print(f"Falsint catalog  /  {sum(catalog.counts.values())} entries")
    for tool, count in sorted(catalog.counts.items()):
        print(f"{tool:<12} {count}")
    print(f"SHA-256  {catalog.digest}")
    if verbose:
        for (tool, site), entries in sorted(catalog.by_site.items()):
            for entry in entries:
                print(tool, site, entry["merged_on"], entry["reference"], entry["note"])
