import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from export_manifest import verify_manifest
from export_review import inspect_export
from finding_workflow import close_finding, load_finding, write_closure_outputs
from record_evidence import collect_evidence
from review_history import inspect_review, review_changes


class FindingWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.finding = load_finding()
        self.finding["retest_evidence"] = collect_evidence()
        self.finding["reviewer_decision"] = {
            "approved": True,
            "reviewer": "Test reviewer",
            "review_id": "test-review",
            "reviewed_at": "2026-12-02T00:00:00+00:00",
        }

    def test_requires_current_evidence(self):
        self.finding["retest_evidence"]["retrieval_sha256"] = "stale"
        with self.assertRaisesRegex(ValueError, "current retrieval code"):
            close_finding(self.finding)

    def test_requires_each_case_exactly_once(self):
        results = self.finding["retest_evidence"]["results"]
        finance = results.pop(1)
        with self.assertRaisesRegex(ValueError, "one result for finance-access"):
            close_finding(self.finding)
        results.extend([finance, dict(finance)])
        with self.assertRaisesRegex(ValueError, "one result for finance-access"):
            close_finding(self.finding)

    def test_requires_current_access_suite(self):
        self.finding["retest_evidence"].pop("access_suite_sha256")
        with self.assertRaisesRegex(ValueError, "current access test suite"):
            close_finding(self.finding)

    def test_empty_expected_results_still_require_explicit_observations(self):
        self.finding["retest_evidence"]["results"][2].pop("observed_document_ids")
        with self.assertRaisesRegex(ValueError, "unrecognized-role retest must pass"):
            close_finding(self.finding)

    def test_failed_case_blocks_closure(self):
        self.finding["retest_evidence"]["results"][0]["passed"] = False
        with self.assertRaisesRegex(ValueError, "employee-access retest must pass"):
            close_finding(self.finding)

    def test_assistant_response_must_match_expected_content(self):
        response = self.finding["retest_evidence"]["results"][0]["response"]
        response["observed"] = "Unexpected assistant response."
        with self.assertRaisesRegex(ValueError, "employee-access retest must pass"):
            close_finding(self.finding)

    def test_targeted_case_requires_the_recorded_question(self):
        self.finding["retest_evidence"]["results"][3]["question"] = "Different question"
        with self.assertRaisesRegex(ValueError, "employee-budget retest must pass"):
            close_finding(self.finding)

    def test_pass_flag_cannot_override_wrong_results(self):
        self.finding["retest_evidence"]["results"][1]["observed_document_ids"] = []
        with self.assertRaisesRegex(ValueError, "finance-access retest must pass"):
            close_finding(self.finding)

    def test_requires_reviewer_approval(self):
        self.finding["reviewer_decision"] = None
        with self.assertRaisesRegex(ValueError, "reviewer must approve"):
            close_finding(self.finding)

    def test_saved_review_labels_changes_to_code_and_scope(self):
        closed = close_finding(self.finding)
        fingerprint = closed["retest_evidence"]["retrieval_sha256"]
        self.assertEqual(review_changes(closed, load_finding(), fingerprint), [])
        self.assertEqual(review_changes(closed, load_finding(), "new"), ["retrieval code"])

        changed_scope = load_finding()
        changed_scope["assessment_scope"]["application"]["owner"] = "New owner"
        changed_scope["risk"]["impact"] = "Changed risk description."
        self.assertEqual(
            review_changes(closed, changed_scope, fingerprint),
            ["assessment scope", "finding details"],
        )

    def test_approved_review_exports_and_detects_inconsistent_evidence(self):
        closed = close_finding(self.finding)
        self.assertEqual(self.finding["status"], "open")
        with TemporaryDirectory() as directory:
            review_folder = Path(directory) / closed["reviewer_decision"]["review_id"]
            write_closure_outputs(closed, review_folder)
            self.assertEqual(inspect_review(review_folder), closed)
            evidence_path = review_folder / "evidence.json"
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            evidence["results"] = []
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "saved evidence differs"):
                inspect_review(review_folder)

    def test_manifest_detects_byte_changes_even_when_json_is_equivalent(self):
        closed = close_finding(self.finding)
        with TemporaryDirectory() as directory:
            review_folder = Path(directory) / closed["reviewer_decision"]["review_id"]
            write_closure_outputs(closed, review_folder)
            self.assertTrue(verify_manifest(review_folder))
            evidence_path = review_folder / "evidence.json"
            with evidence_path.open("a", encoding="utf-8") as evidence:
                evidence.write("\n")
            with self.assertRaisesRegex(ValueError, "checksum mismatch: evidence.json"):
                inspect_review(review_folder)

    def test_current_review_requires_manifest(self):
        closed = close_finding(self.finding)
        with TemporaryDirectory() as directory:
            review_folder = Path(directory) / closed["reviewer_decision"]["review_id"]
            write_closure_outputs(closed, review_folder)
            (review_folder / "manifest.json").unlink()
            with self.assertRaisesRegex(ValueError, "missing export manifest"):
                inspect_review(review_folder)

    def test_legacy_review_without_manifest_remains_readable(self):
        closed = close_finding(self.finding)
        closed.pop("export_manifest_version")
        with TemporaryDirectory() as directory:
            review_folder = Path(directory) / closed["reviewer_decision"]["review_id"]
            write_closure_outputs(closed, review_folder)
            (review_folder / "manifest.json").unlink()
            self.assertEqual(inspect_review(review_folder), closed)

    def test_copied_review_can_be_verified_under_a_different_folder_name(self):
        closed = close_finding(self.finding)
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "copied-export"
            write_closure_outputs(closed, folder)
            self.assertEqual(inspect_export(folder), closed)
            with self.assertRaisesRegex(ValueError, "review ID differs"):
                inspect_review(folder)

    def test_export_rejects_failed_evidence_even_with_fresh_checksums(self):
        closed = close_finding(self.finding)
        closed["retest_evidence"]["results"][0]["observed_document_ids"] = []
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            write_closure_outputs(closed, folder)
            self.assertTrue(verify_manifest(folder))
            with self.assertRaisesRegex(ValueError, "retest case is not passing"):
                inspect_export(folder)

    def test_export_rejects_missing_case_from_saved_scope(self):
        closed = close_finding(self.finding)
        closed["retest_evidence"]["results"].pop()
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            write_closure_outputs(closed, folder)
            with self.assertRaisesRegex(ValueError, "retest cases differ"):
                inspect_export(folder)
