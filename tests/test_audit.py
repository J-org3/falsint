import csv
from datetime import date, timedelta
from io import StringIO
import json
import unittest

from falsint.audit import Catalog, DATA, audit
from falsint.output import export
from falsint.readers import Observation, normalize_url, parse


def sample(site="Example", status="claimed", http=200, url="https://forum.example/a"):
    return Observation("sherlock", site, url, status, http, "S1", 1)


class CatalogTests(unittest.TestCase):
    def test_seed(self):
        catalog = Catalog()
        self.assertEqual(catalog.counts, {"sherlock": 25, "maigret": 25})
        refs = {item["reference"] for entries in catalog.by_site.values() for item in entries}
        self.assertEqual(len(refs), 50)

    def test_reject_bad_catalog(self):
        header = "tool,site,merged_on,pr,note\n"
        for value in ("", header, "bad,column\n", header + "other,test,2026-01-01,2,test",
                      header + "maigret,test,not-a-date,1,test",
                      header + "maigret,test,2026-01-01,not-a-number,test",
                      header + "maigret,test,2026-01-01,3,test\n" * 2):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Catalog(value.encode())

    def test_two_entries_for_one_source(self):
        catalog = Catalog(b"tool,site,merged_on,pr,note\nsherlock,Example,2025-01-01,1,old\n"
                          b"sherlock,Example,2026-01-01,2,new\n")
        group = audit([sample()], catalog, date(2025, 6, 1))["findings"][0]
        self.assertEqual(group["state"], "review")
        self.assertEqual(len(group["observations"][0]["advisories"]), 2)


def make_date_test(tool, site, merged, pr, offset, expected, timing):
    def check(self):
        captured = None if offset is None else date.fromisoformat(merged) + timedelta(days=offset)
        obs = Observation(tool, site.swapcase(), "https://test.example/u", "claimed", 200, "S1", 1)
        group = audit([obs], Catalog(), captured)["findings"][0]
        self.assertEqual(group["state"], expected)
        entry = group["observations"][0]["advisories"][0]
        self.assertTrue(entry["reference"].endswith("/pull/" + pr))
        self.assertEqual(entry["timing"], timing)
    return check


class TimingTests(unittest.TestCase):
    """Boundary tests for every bundled advisory, with synthetic records."""


for entry in csv.DictReader(StringIO(DATA.joinpath("advisories.csv").read_text(encoding="utf-8"))):
    for delta, state, relation in ((-1, "review", "merged_after_capture"),
                                   (0, "review", "same_day"),
                                   (1, "history", "merged_before_capture"),
                                   (None, "review", "unknown")):
        name = f"test_{entry['tool']}_{entry['pr']}_{relation}"
        setattr(TimingTests, name, make_date_test(
            entry["tool"], entry["site"], entry["merged_on"], entry["pr"], delta, state, relation
        ))


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog()

    def group(self, *rows):
        return audit(rows, self.catalog)["findings"][0]

    def test_conflict_keeps_history(self):
        group = self.group(sample("YouTube"), sample(status="available", http=404))
        self.assertEqual(group["state"], "conflict")
        self.assertEqual(len(group["observations"][0]["advisories"]), 1)
        self.assertEqual(group["observations"][1]["advisories"], [])

    def test_negatives(self):
        self.assertEqual(self.group(sample("YouTube", "available", 404))["state"], "not_claimed")
        self.assertEqual(self.group(sample(status="available", http=500))["state"], "inconclusive")

    def test_no_inflation(self):
        report = audit([sample()] * 3, self.catalog)
        self.assertEqual(report["summary"]["groups"], 1)
        self.assertEqual(report["summary"]["repeated_rows"], 2)
        self.assertEqual(report["findings"][0]["state"], "unlisted")
        self.assertEqual(len(report["findings"][0]["observations"]), 3)

    def test_uncertain(self):
        for status, http in [("claimed", 403), ("claimed", None), ("unknown", 200), ("waf", 429)]:
            with self.subTest(status=status, http=http):
                self.assertEqual(self.group(sample(status=status, http=http))["state"], "inconclusive")

    def test_missing_urls_are_never_grouped(self):
        report = audit([sample(url="")] * 2, self.catalog)
        self.assertEqual(report["summary"]["groups"], 2)
        self.assertEqual(report["summary"]["needs_review"], 2)

    def test_different_tool(self):
        self.assertEqual(self.group(sample("OpenSea"))["state"], "unlisted")

    def test_urls(self):
        self.assertEqual(normalize_url("HTTPS://ExAmple.Org:443/A?x=5#t"), "https://example.org/A?x=5#t")
        values = ("a", "A", "a/", "a?b", "a#p")
        self.assertEqual(len({normalize_url("https://a.example/" + path) for path in values}), 5)
        for url in ("file:///etc", "https://a:b@example.org", "https://t.example:99999", "x", 5):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_url(url)

    def test_report_is_minimal(self):
        text = '{"Forum":{"status":{"status":"Claimed","username":"SECRET","ids":{"x":"SECRET"},' \
               '"url":"https://forum.example/SECRET"},"http_status":200}}'
        result = audit(parse(text, ".json", "S1"), self.catalog)
        self.assertNotIn("SECRET", json.dumps(result))
        self.assertNotIn("SECRET", export(result, ".csv"))

    def test_csv_escape(self):
        data = export(audit([sample("=2+2")], self.catalog), ".csv")
        self.assertEqual(next(csv.DictReader(StringIO(data)))["site"], "'=2+2")
