"""Check the internal consistency of a saved Aegis export."""

from datetime import datetime, timedelta
import json
from pathlib import Path

from export_manifest import MANIFEST_VERSION, verify_manifest
from finding_workflow import render_finding_report


def inspect_export(folder: Path, *, require_manifest: bool = True) -> dict:
    """Read an export using its saved scope and results."""
    finding = json.loads((folder / "closed_finding.json").read_text(encoding="utf-8"))
    evidence = json.loads((folder / "evidence.json").read_text(encoding="utf-8"))
    decision = finding["reviewer_decision"]
    reviewer = decision.get("reviewer")
    if (
        finding["status"] != "closed" or decision["approved"] is not True
        or not isinstance(reviewer, str) or not reviewer.strip()
    ):
        raise ValueError("closed status and named approval are required")
    if "review_id" in decision or "reviewed_at" in decision:
        review_id = decision.get("review_id")
        reviewed_at = decision.get("reviewed_at")
        if not isinstance(review_id, str) or not review_id.strip():
            raise ValueError("approval is missing a review ID")
        if not isinstance(reviewed_at, str):
            raise ValueError("approval is missing a review timestamp")
        if datetime.fromisoformat(reviewed_at).utcoffset() != timedelta(0):
            raise ValueError("review timestamp must be in UTC")

    if finding["retest_evidence"] != evidence:
        raise ValueError("saved evidence differs from the closed finding")
    results = evidence["results"]
    case_ids = [result["case_id"] for result in results]
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError("retest case IDs must be nonempty and unique")
    scope = finding.get("assessment_scope")
    if scope:
        application, control = scope["application"], scope["control"]
        if finding["application_id"] != application["id"] or finding["control_id"] != control["id"]:
            raise ValueError("finding IDs differ from the saved assessment scope")
        if set(case_ids) != set(control["evidence_case_ids"]):
            raise ValueError("retest cases differ from the saved control scope")
    for result in results:
        expected = result["expected_document_ids"]
        observed = result["observed_document_ids"]
        if (
            result["passed"] is not True or not isinstance(expected, list)
            or not isinstance(observed, list) or sorted(expected) != sorted(observed)
        ):
            raise ValueError(f"retest case is not passing: {result['case_id']}")
        if "assistant_sha256" in evidence:
            response = result["response"]
            if not isinstance(response["expected"], str) or response["observed"] != response["expected"]:
                raise ValueError(f"assistant response differs from expectation: {result['case_id']}")

    report = (folder / "finding_report.md").read_text(encoding="utf-8")
    if report != render_finding_report(finding):
        raise ValueError("report differs from the closed finding")
    if "export_manifest_version" in finding and finding["export_manifest_version"] != MANIFEST_VERSION:
        raise ValueError("unsupported closed finding manifest version")
    verify_manifest(folder, required=require_manifest or "export_manifest_version" in finding)
    return finding
