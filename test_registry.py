import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from registry import Registry


class RegistryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "registry.sqlite3"
        self.registry = Registry(self.path)

    def test_demo_import_preserves_existing_records_and_is_repeatable(self):
        self.registry.import_demo()
        self.registry.add_finding("AEGIS-002", "APP-001", "Second finding", "Owner", "Document the fix")
        self.registry.import_demo()
        reopened = Registry(self.path)
        self.assertEqual([row["id"] for row in reopened.findings()], ["AEGIS-001", "AEGIS-002"])
        self.assertEqual(reopened.findings("AEGIS-001")[0]["source"], "demo")

    def test_finding_requires_a_registered_application(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.registry.add_finding("AEGIS-002", "APP-404", "Example", "Owner", "Document the fix")
        self.assertEqual(self.registry.findings(), [])

    def test_new_application_and_finding_are_linked(self):
        self.registry.add_application("APP-002", "New application", "App owner")
        self.registry.add_finding("AEGIS-002", "APP-002", "Example", "Finding owner", "Document the fix")
        finding = self.registry.findings("AEGIS-002")[0]
        self.assertEqual(finding["application_name"], "New application")
        self.assertEqual(finding["status"], "open")

    def test_remediation_survives_reopen_and_keeps_prior_updates(self):
        self.registry.import_demo()
        self.registry.update_remediation(
            "AEGIS-001", "Security owner", "2026-12-15", "in_progress", "Started the fix."
        )
        self.registry.update_remediation(
            "AEGIS-001", "Review owner", "", "ready_for_review", "Ready for retest."
        )
        plan, events = Registry(self.path).remediation_for("AEGIS-001")
        self.assertEqual(plan["owner"], "Review owner")
        self.assertIsNone(plan["due_date"])
        self.assertEqual(plan["stage"], "ready_for_review")
        self.assertEqual([event["note"] for event in events], ["Ready for retest.", "Started the fix."])
        self.assertEqual(events[1]["due_date"], "2026-12-15")
        self.assertEqual(self.registry.findings("AEGIS-001")[0]["status"], "open")

    def test_invalid_update_does_not_create_a_plan_or_event(self):
        self.registry.import_demo()
        with self.assertRaisesRegex(ValueError, "due date"):
            self.registry.update_remediation("AEGIS-001", "Owner", "2026-02-30", "planned", "")
        self.assertEqual(self.registry.remediation_for("AEGIS-001"), (None, []))
