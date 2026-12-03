from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from governance_reporting import render_governance_summary
from registry import Registry


class GovernanceReportingTests(unittest.TestCase):
    def test_report_counts_overdue_ready_and_review_attention(self):
        with TemporaryDirectory() as directory:
            registry = Registry(Path(directory) / "registry.sqlite3")
            registry.import_demo()
            registry.add_finding("AEGIS-002", "APP-001", "Second finding", "Owner", "Fix")
            registry.add_finding("AEGIS-003", "APP-001", "<Third finding>", "Owner", "Fix")
            registry.update_remediation("AEGIS-001", "Assigned owner", "2026-12-01", "in_progress", "")
            registry.update_remediation("AEGIS-002", "Owner", "2026-12-01", "ready_for_review", "")
            summary = render_governance_summary(
                registry.risk_register(),
                {"current": [], "outdated": ["old"], "inconsistent": ["broken"]},
                {"id": "AC-01", "evidence_case_ids": ["employee-access"]},
                date(2026, 12, 2),
            )
        self.assertIn("Registered findings</span><strong>3", summary)
        self.assertIn("Overdue fixes</span><strong>1", summary)
        self.assertIn("Ready for review</span><strong>1", summary)
        self.assertIn("Saved reviews needing attention</span><strong>2", summary)
        self.assertIn("Assigned owner", summary)
        self.assertIn("Fresh approval needed", summary)
        self.assertEqual(summary.count(">Unmapped<"), 2)
        self.assertIn("&lt;Third finding&gt;", summary)
