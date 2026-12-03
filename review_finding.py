"""Run access checks and present their results for manual review."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from finding_workflow import PROJECT, close_finding, load_finding, write_closure_outputs
from record_evidence import collect_evidence


def save_review(finding, evidence, reviewer, output_dir):
    reviewed_at = datetime.now(timezone.utc)
    review_id = f"{reviewed_at:%Y%m%dT%H%M%SZ}-{uuid4().hex}"
    decision = {
        "reviewer": reviewer, "approved": True,
        "reviewed_at": reviewed_at.isoformat(), "review_id": review_id,
    }
    closed = close_finding({**finding, "retest_evidence": evidence, "reviewer_decision": decision})
    output_dir.mkdir(parents=True, exist_ok=True)
    review_dir = output_dir / review_id
    with TemporaryDirectory(dir=output_dir, prefix=".pending-") as temporary_dir:
        staged_review = Path(temporary_dir) / "review"
        write_closure_outputs(closed, staged_review)
        staged_review.rename(review_dir)
    return review_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "reviewed")
    args = parser.parse_args()

    finding = load_finding()
    evidence = collect_evidence()
    print(f"{finding['id']} | {finding['control_objective']}")
    application = finding["assessment_scope"]["application"]
    print(f"Application: {application['name']} ({application['id']}) | Control: {finding['control_id']}")
    print(f"Owner: {finding['owner']}")
    print(f"Initial evidence: {finding['initial_evidence']['type']}")
    print(f"Remediation: {finding['remediation']}")
    print(f"Risk: {finding['risk']['scenario']}")
    print(f"Impact: {finding['risk']['impact']}")
    print(f"Remaining uncertainty: {finding['risk']['remaining_uncertainty']}")
    mapping = finding["assessment_scope"]["control"]["framework_mapping"]
    print(f"Framework reference: {mapping['framework']} {mapping['outcome']} | {mapping['coverage']}")
    print(f"Retrieval code fingerprint: {evidence['retrieval_sha256']}")
    print(f"Access test suite fingerprint: {evidence['access_suite_sha256']}")
    for result in evidence["results"]:
        outcome = "PASS" if result["passed"] else "FAIL"
        expected = ", ".join(result["expected_document_ids"]) or "none"
        observed = ", ".join(result["observed_document_ids"]) or "none"
        print(f"{result['case_id']}: {outcome} | expected {expected} | observed {observed}")
        print(f"  Assistant response: {result['response']['observed']}")
    if not all(result["passed"] for result in evidence["results"]):
        parser.exit(1, "Retest failed. The finding remains open.\n")

    try:
        reviewer = input("Reviewer name: ").strip()
        decision = input("Type approve to close the finding: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "\nReview canceled.\n")
    if not reviewer or decision != "approve":
        parser.exit(1, "Approval was not recorded. The finding remains open.\n")

    try:
        review_dir = save_review(finding, evidence, reviewer, args.output_dir)
    except ValueError as error:
        parser.exit(1, f"Closure rejected: {error}\n")
    print(f"{finding['id']} closed. Evidence and report saved to {review_dir}.")


if __name__ == "__main__":
    main()
