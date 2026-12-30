import unittest

from falsint import audit_findings


class AuditFindingsTests(unittest.TestCase):
    def test_builds_chronological_history_and_finds_conflicts(self):
        findings = [
            {
                "id": "new",
                "subject": "example.org",
                "attribute": "ip",
                "value": "192.0.2.2",
                "observed_at": "2025-02-01",
            },
            {
                "id": "old",
                "subject": "example.org",
                "attribute": "ip",
                "value": "192.0.2.1",
                "observed_at": "2025-01-01",
            },
        ]

        report = audit_findings(findings)

        self.assertEqual([item["id"] for item in report["history"]], ["old", "new"])
        self.assertEqual(
            [item["id"] for item in report["potential_conflicts"][0]["findings"]],
            ["old", "new"],
        )

    def test_groups_duplicate_observations_ignoring_ids(self):
        finding = {
            "subject": "example.org",
            "attribute": "ip",
            "value": "192.0.2.1",
            "source": "Registry",
            "observed_at": "2025-01-01T00:00:00Z",
        }
        report = audit_findings([finding, dict(finding)])

        self.assertEqual(len(report["duplicates"]), 1)
        self.assertEqual(
            [item["id"] for item in report["duplicates"][0]["findings"]],
            ["finding-1", "finding-2"],
        )

    def test_flags_low_confidence_and_disputed_findings(self):
        report = audit_findings([
            {
                "subject": "example.org",
                "attribute": "owner",
                "value": "Unknown",
                "observed_at": "2025-01-01",
                "confidence": 0.2,
                "status": "disputed",
            },
        ])

        self.assertEqual(
            report["potential_false_positives"][0]["reasons"],
            ["low_confidence", "status_disputed"],
        )

    def test_rejects_invalid_confidence(self):
        with self.assertRaisesRegex(ValueError, "confidence"):
            audit_findings([{
                "subject": "example.org",
                "attribute": "ip",
                "value": "192.0.2.1",
                "observed_at": "2025-01-01",
                "confidence": 2,
            }])


if __name__ == "__main__":
    unittest.main()
