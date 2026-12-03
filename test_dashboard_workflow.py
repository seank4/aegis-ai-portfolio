from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard_workflow import DashboardWorkflow
from finding_workflow import load_finding


class DashboardWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workflow = DashboardWorkflow(Path(directory.name))

    def test_pending_retest_can_resume_and_is_consumed_on_approval(self):
        run_id, evidence = self.workflow.retest()
        self.assertEqual(self.workflow.pending_retest(), (run_id, evidence))
        saved = self.workflow.approve(run_id, "Example reviewer")
        self.assertIsNone(self.workflow.pending_retest())
        self.assertEqual(self.workflow.review_summary()["current"], [saved.name])
        with self.assertRaisesRegex(ValueError, "fresh retest"):
            self.workflow.approve(run_id, "Example reviewer")

    def test_scope_change_invalidates_pending_retest(self):
        self.workflow.retest()
        changed = {**load_finding(), "owner": "Different owner"}
        with patch("dashboard_workflow.load_finding", return_value=changed):
            self.assertIsNone(self.workflow.pending_retest())

    def test_expired_retest_cannot_be_resumed(self):
        with patch("dashboard_workflow.monotonic", return_value=100):
            self.workflow.retest()
        with patch("dashboard_workflow.monotonic", return_value=1000):
            self.assertIsNone(self.workflow.pending_retest())

    def test_summary_counts_outdated_and_inconsistent_approvals(self):
        run_id, _ = self.workflow.retest()
        saved = self.workflow.approve(run_id, "Example reviewer")
        broken = self.workflow.output_dir / "incomplete-review"
        broken.mkdir()
        changed = {**load_finding(), "remediation": "Updated remediation"}
        with patch("dashboard_workflow.load_finding", return_value=changed):
            self.assertEqual(
                self.workflow.review_summary(),
                {"current": [], "outdated": [saved.name], "inconsistent": [broken.name]},
            )
