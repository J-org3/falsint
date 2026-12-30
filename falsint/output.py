"""Human and machine-readable views of the same review."""

import csv
import io
import json

from .audit import REVIEW


def finding_lines(item):
    rows = item["observations"]
    lines = []
    labels = ", ".join(dict.fromkeys(row["site"] for row in rows))
    lines.extend(["", f"{item['id']}  {item['state'].upper():<12}  {labels}"])
    lines.extend(f"  {reason}" for reason in item["reasons"])
    for row in rows:
        lines.append(f"  {row['source']}:{row['record']}  {row['tool']}  "
                     f"{row['outcome']}  HTTP {row['http_status'] or 'unknown'}")
        for ref in row["advisories"]:
            timing = {"unknown": "capture date unknown", "same_day": "same day as capture"}.get(
                ref["timing"], ref["timing"].replace("_", " ")
            )
            lines.extend([f"    {ref['note']}", f"    {ref['reference']}  "
                          f"({ref['merged_on']}, {timing})"])
    return lines


def render(report, show_all=False):
    totals = report["summary"]
    def count(key, noun):
        n = totals[key]
        return f"{n} {noun}" + ("" if n == 1 else "s")

    lines = [
        f"FALSINT  {report['version']}  /  Offline evidence review",
        f"Capture date  {report['captured_on'] or 'unknown'}     Catalog  {report['catalog']['entries']} entries",
        "",
        f"{count('records', 'record')}    {count('groups', 'group')}    "
        f"{count('repeated_rows', 'repeated URL row')}    Review queue  {totals['needs_review']}",
        "    ".join(f"{key.replace('_', ' ')} {value}"
                    for key, value in totals["states"].items() if value),
    ]
    for item in report["findings"]:
        rows = item["observations"]
        if not show_all and item["state"] not in REVIEW and len(rows) == 1:
            continue
        lines.extend(finding_lines(item))
    if not totals["records"]:
        lines.append("No observations in the input.")
    if not show_all and any(item["state"] not in REVIEW and len(item["observations"]) == 1
                            for item in report["findings"]):
        lines.append("\nUse --all to include the remaining groups.")
    lines.append("\nA historical match does not establish a false positive or a person's identity.")
    return "\n".join(lines)


def csv_cell(text):
    # Guard free-text fields when users open the CSV in spreadsheet software.
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def export(report, suffix):
    if suffix == ".json":
        return json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    if suffix != ".csv":
        raise ValueError("use a .csv or .json output path")
    data = io.StringIO(newline="")
    writer = csv.writer(data)
    writer.writerow(["group", "state", "source", "record", "tool", "site", "outcome",
                     "http_status", "captured_on", "reasons", "corrections", "catalog_sha256"])
    for item in report["findings"]:
        for row in item["observations"]:
            refs = " | ".join(f"{ref['reference']} {ref['merged_on']} {ref['timing']} {ref['note']}"
                              for ref in row["advisories"])
            writer.writerow([item["id"], item["state"], row["source"], row["record"],
                             row["tool"], csv_cell(row["site"]), row["outcome"], row["http_status"],
                             report["captured_on"], " ".join(item["reasons"]), refs,
                             report["catalog"]["sha256"]])
    return data.getvalue()
