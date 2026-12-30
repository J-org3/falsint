"""Read existing local exports. Only retain fields used during review."""

import csv
import io
import json
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Observation:
    tool: str
    site: str
    url: str
    outcome: str
    http: int | None
    source: str
    record: int


def clean_label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("missing or invalid site label")
    if any(unicodedata.category(c).startswith("C") for c in value):
        raise ValueError("control character in site label")
    return value.strip()


def normalize_url(value):
    # Avoid merging distinct resources. Keep path case, slash, query and fragment.
    if value in ("", None):
        return ""
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 for c in value):
        raise ValueError("invalid URL")
    try:
        parts = urlsplit(value)
        host = parts.hostname
        port = parts.port
    except ValueError:
        raise ValueError("invalid URL") from None
    if (parts.scheme not in ("http", "https") or not host
            or parts.username is not None or "\\" in parts.netloc):
        raise ValueError("expected an HTTP(S) URL without credentials")
    if ":" in host:
        host = f"[{host}]"
    if port is not None and (parts.scheme, port) not in (("http", 80), ("https", 443)):
        host += f":{port}"
    return parts._replace(netloc=host).geturl()


def observation(tool, site, url, status, http, source, record):
    if not isinstance(status, str) or not status.strip():
        raise ValueError("missing outcome")
    outcome = status.strip().casefold()
    if outcome not in ("claimed", "available", "unknown", "illegal", "waf"):
        outcome = "unknown"
    if http in (None, "", 0, "0"):
        http = None
    elif (isinstance(http, bool) or not str(http).isascii() or not str(http).isdecimal()
          or len(str(http)) != 3 or not 100 <= int(http) <= 599):
        raise ValueError("invalid HTTP status")
    else:
        http = int(http)
    return Observation(tool, clean_label(site), normalize_url(url), outcome, http, source, record)


def read_csv(text, source):
    rows = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    names = rows.fieldnames or []
    columns = set(names)
    if len(names) != len(columns) or not {"name", "url_user", "exists", "http_status"} <= columns:
        raise ValueError("expected a Sherlock or Maigret CSV header")
    markers = columns & {"response_time_s", "error_reason"}
    if len(markers) != 1:
        raise ValueError("ambiguous CSV source, expected either response_time_s or error_reason")
    tool = "sherlock" if "response_time_s" in markers else "maigret"
    for index, row in enumerate(rows, 1):
        try:
            if None in row or None in row.values():
                raise ValueError("wrong number of columns")
            yield observation(tool, row["name"], row["url_user"], row["exists"],
                              row["http_status"], source, index)
        except ValueError as exc:
            raise ValueError(f"CSV record {index}: {exc}") from exc


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(text):
    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as exc:
        raise ValueError(f"malformed JSON at line {exc.lineno}, column {exc.colno}") from exc
    except RecursionError:
        raise ValueError("JSON nesting too deep") from None


def entries(text, suffix):
    if suffix == ".json":
        obj = decode(text)
        if not isinstance(obj, dict):
            raise ValueError("expected a Maigret JSON object keyed by site")
        for index, (site, data) in enumerate(obj.items(), 1):
            yield index, site, data
    elif suffix in (".ndjson", ".jsonl"):
        for line, item in enumerate(io.StringIO(text), 1):
            if item.strip():
                try:
                    data = decode(item)
                except ValueError as exc:
                    raise ValueError(f"NDJSON line {line}: {exc}") from exc
                yield line, None, data
    else:
        raise ValueError("expected a .csv, .json, .ndjson or .jsonl export")


def parse(text, suffix, source):
    text = text.removeprefix("\ufeff")
    if suffix.lower() == ".csv":
        yield from read_csv(text, source)
        return
    for index, key, data in entries(text, suffix.lower()):
        try:
            if not isinstance(data, dict):
                raise ValueError("expected a Maigret result object")
            status = data.get("status")
            nested = status if isinstance(status, dict) else {}
            site = clean_label(key or data.get("sitename") or nested.get("site_name"))
            for other in (data.get("sitename"), nested.get("site_name")):
                if other and clean_label(other).casefold() != site.casefold():
                    raise ValueError("conflicting site labels")
            yield observation("maigret", site, data.get("url_user") or nested.get("url"),
                              nested.get("status", status), data.get("http_status"),
                              source, index)
        except ValueError as exc:
            raise ValueError(f"JSON record {index}: {exc}") from exc
