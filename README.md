# falsint

An open-source, offline OSINT evidence auditor. It reads local JSON findings and
produces a chronological history, groups identical observations, highlights
different values reported for the same subject and attribute, and flags
low-confidence or explicitly disputed/retracted findings for human review. It
does not contact external services and its flags are leads, not determinations.

## Usage

Run with Python 3:

```sh
python falsint.py findings.json
python falsint.py findings.json --output audit.json
cat findings.json | python falsint.py -
```

Input is a JSON object containing a `findings` array. Each finding requires a
non-empty `subject` and `attribute`, a `value`, and an ISO 8601 `observed_at`.
Optional fields include `id`, `source`, `confidence` (0–1), and `status`.

```json
{
  "findings": [
    {
      "id": "finding-1",
      "subject": "example.org",
      "attribute": "ip",
      "value": "192.0.2.1",
      "source": "Passive DNS report",
      "observed_at": "2025-01-01T12:00:00Z",
      "confidence": 0.8
    }
  ]
}
```

The JSON report contains `history`, `potential_conflicts`, `duplicates`, and
`potential_false_positives`. Conflict and false-positive results are
intentionally labeled as potential so investigators can review temporal
changes and source context themselves.

Run the tests with:

```sh
python -m unittest discover -s tests
```
