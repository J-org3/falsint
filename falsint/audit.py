"""Conservative, offline historical review. No target lookups."""

import csv
import hashlib
import io
from collections import Counter, defaultdict
from datetime import date
from importlib.resources import files

from . import __version__
from .readers import clean_label

REPOS = {"sherlock": "sherlock-project/sherlock", "maigret": "soxoj/maigret"}
STATES = ("conflict", "inconclusive", "review", "history", "unlisted", "not_claimed")
REVIEW = STATES[:3]
DATA = files("falsint").joinpath("data")


def parse_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("use YYYY-MM-DD")
    return parsed


class Catalog:
    def __init__(self, content=None):
        if content is None:
            content = DATA.joinpath("advisories.csv").read_bytes()
        self.digest = hashlib.sha256(content).hexdigest()
        self.by_site = defaultdict(list)
        self.counts = Counter()
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")), strict=True)
        if reader.fieldnames != ["tool", "site", "merged_on", "pr", "note"]:
            raise ValueError("invalid catalog header")
        seen = set()
        for row in reader:
            try:
                tool = row["tool"]
                site = clean_label(row["site"])
                pr = row["pr"]
                if (None in row or None in row.values() or tool not in REPOS
                        or not pr.isascii() or not pr.isdecimal() or not 1 <= int(pr) <= 10**9):
                    raise ValueError("invalid repository or pull request")
                key = (tool, site.casefold())
                if (key, int(pr)) in seen:
                    raise ValueError("duplicate advisory")
                seen.add((key, int(pr)))
                self.by_site[key].append({
                    "merged_on": parse_date(row["merged_on"]).isoformat(),
                    "reference": f"https://github.com/{REPOS[tool]}/pull/{int(pr)}",
                    "note": clean_label(row["note"]),
                })
                self.counts[tool] += 1
            except ValueError as exc:
                raise ValueError(f"catalog line {reader.line_num}: {exc}") from exc
        if not seen:
            raise ValueError("empty catalog")

    def evidence(self, obs, captured):
        if obs.outcome != "claimed":
            return []
        result = []
        for advisory in self.by_site.get((obs.tool, obs.site.casefold()), ()):
            day = advisory["merged_on"]
            if captured is None:
                timing = "unknown"
            elif day == captured:
                timing = "same_day"
            elif day < captured:
                timing = "merged_before_capture"
            else:
                timing = "merged_after_capture"
            result.append({**advisory, "timing": timing})
        return result


def assess(group, catalog, captured):
    rows, reasons, outcomes = [], [], set()
    for obs in group:
        refs = catalog.evidence(obs, captured)
        rows.append({"source": obs.source, "record": obs.record, "tool": obs.tool,
                     "site": obs.site, "outcome": obs.outcome,
                     "http_status": obs.http, "advisories": refs})
        outcomes.add(obs.outcome)
        if not obs.url:
            reasons.append("Missing URL. This record was kept separate.")
        if obs.outcome not in {"claimed", "available"}:
            reasons.append("At least one observation has no definite outcome.")
        if obs.outcome == "claimed" and (obs.http is None or not 200 <= obs.http < 300):
            reasons.append("A positive observation lacks a successful HTTP status.")
        if obs.outcome == "available" and (
            obs.http is None or (not 200 <= obs.http < 300 and obs.http not in {404, 410})
        ):
            reasons.append("The negative observation lacks a clear HTTP response.")

    refs = [ref for row in rows for ref in row["advisories"]]
    if {"claimed", "available"} <= outcomes:
        state = "conflict"
        reasons.insert(0, "Positive and negative observations share a URL. Check their dates.")
    elif reasons:
        state = "inconclusive"
    elif "claimed" not in outcomes:
        state = "not_claimed"
        reasons.append("No positive observation to check against the catalog.")
    elif any(ref["timing"] != "merged_before_capture" for ref in refs):
        state = "review"
        reasons.append("A historical correction may affect this observation. Check the original evidence.")
    elif refs:
        state = "history"
        reasons.append("All listed corrections predate capture. Deployment is unknown.")
    else:
        state = "unlisted"
        reasons.append("No matching correction in this catalog. Accuracy is unknown.")
    if len(group) > 1:
        reasons.append("Repeated URL. Independent corroboration is not established.")
    return {"state": state, "reasons": list(dict.fromkeys(reasons)), "observations": rows}


def audit(observations, catalog, captured_on=None):
    captured = captured_on.isoformat() if captured_on else None
    groups = defaultdict(list)
    for index, obs in enumerate(observations):
        # Missing URLs have no valid shared key.
        groups[obs.url or index].append(obs)
    findings = [{"id": f"F{i:04d}", **assess(group, catalog, captured)}
                for i, group in enumerate(groups.values(), 1)]
    counts = Counter(item["state"] for item in findings)
    total = sum(len(group) for group in groups.values())
    return {
        "schema": "falsint.audit.v1",
        "version": __version__,
        "captured_on": captured,
        "catalog": {"sha256": catalog.digest, "entries": sum(catalog.counts.values())},
        "summary": {
            "records": total, "groups": len(groups), "repeated_rows": total - len(groups),
            "needs_review": sum(counts[state] for state in REVIEW),
            "states": {state: counts[state] for state in STATES},
        },
        "findings": findings,
    }
