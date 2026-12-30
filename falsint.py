#!/usr/bin/env python3
"""Offline auditor for historical OSINT observations."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import sys


LOW_CONFIDENCE_THRESHOLD = 0.5
FALSE_POSITIVE_STATUSES = {"disputed", "false_positive", "retracted"}


def _parse_observed_at(value, index):
    if not isinstance(value, str):
        raise ValueError(f"finding {index}: observed_at must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError(f"finding {index}: invalid observed_at: {value}") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def audit_findings(findings):
    """Return a chronological audit with duplicate, conflict, and review flags."""
    if not isinstance(findings, list):
        raise ValueError("input must contain a list of findings")

    history = []
    parsed_dates = {}
    ids = set()
    for index, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict):
            raise ValueError(f"finding {index}: expected an object")

        for field in ("subject", "attribute"):
            if not isinstance(finding.get(field), str) or not finding[field].strip():
                raise ValueError(f"finding {index}: {field} must be a non-empty string")
        if "value" not in finding:
            raise ValueError(f"finding {index}: value is required")

        confidence = finding.get("confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise ValueError(f"finding {index}: confidence must be a number from 0 to 1")
            if not 0 <= confidence <= 1:
                raise ValueError(f"finding {index}: confidence must be a number from 0 to 1")

        observed = _parse_observed_at(finding.get("observed_at"), index)
        record = dict(finding)
        record_id = str(record.get("id", f"finding-{index}"))
        if not record_id or record_id in ids:
            raise ValueError(f"finding {index}: id must be non-empty and unique")
        ids.add(record_id)
        record["id"] = record_id
        history.append(record)
        parsed_dates[record_id] = observed

    history.sort(key=lambda item: (parsed_dates[item["id"]], item["id"]))

    duplicate_groups = defaultdict(list)
    conflict_groups = defaultdict(list)
    for record in history:
        subject = record["subject"].strip().casefold()
        attribute = record["attribute"].strip().casefold()
        value = json.dumps(record["value"], sort_keys=True, separators=(",", ":"))
        source = str(record.get("source", "")).strip().casefold()
        observed_at = parsed_dates[record["id"]]
        duplicate_groups[(subject, attribute, value, source, observed_at)].append(record)
        conflict_groups[(subject, attribute)].append(record)

    duplicates = [
        {"findings": group}
        for group in duplicate_groups.values()
        if len(group) > 1
    ]
    conflicts = []
    for (subject, attribute), group in conflict_groups.items():
        values = {
            json.dumps(item["value"], sort_keys=True, separators=(",", ":"))
            for item in group
        }
        if len(values) > 1:
            conflicts.append({
                "subject": group[0]["subject"],
                "attribute": group[0]["attribute"],
                "findings": group,
            })

    potential_false_positives = []
    for record in history:
        reasons = []
        confidence = record.get("confidence")
        if confidence is not None and confidence < LOW_CONFIDENCE_THRESHOLD:
            reasons.append("low_confidence")
        status = str(record.get("status", "")).strip().casefold().replace(" ", "_")
        if status in FALSE_POSITIVE_STATUSES:
            reasons.append(f"status_{status}")
        if reasons:
            potential_false_positives.append({
                "finding": record,
                "reasons": reasons,
            })

    return {
        "history": history,
        "potential_conflicts": conflicts,
        "duplicates": duplicates,
        "potential_false_positives": potential_false_positives,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Audit a local JSON file of historical OSINT findings."
    )
    parser.add_argument(
        "input",
        help="JSON file containing {\"findings\": [...]} (use - to read stdin)",
    )
    parser.add_argument("-o", "--output", help="write the audit report to this file")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            source = sys.stdin
        else:
            source = open(args.input, encoding="utf-8")
        with source:
            data = json.load(source)
        if not isinstance(data, dict) or "findings" not in data:
            raise ValueError('input must be an object with a "findings" list')
        report = audit_findings(data["findings"])
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.output:
            with open(args.output, "w", encoding="utf-8") as destination:
                destination.write(rendered)
        else:
            sys.stdout.write(rendered)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
