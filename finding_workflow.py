"""Evaluate closure for the synthetic document access finding."""

import argparse
import json
from pathlib import Path

from export_manifest import MANIFEST_VERSION, write_manifest
from record_evidence import (
    ACCESS_CASES, CASE_QUESTIONS, EXPECTED_ANSWERS, QUESTION, access_suite_fingerprint,
    assistant_fingerprint, collect_evidence, retrieval_fingerprint,
)


PROJECT = Path(__file__).resolve().parent


def close_finding(finding: dict) -> dict:
    """Return the closed record when the evidence and decision support closure."""
    evidence = finding.get("retest_evidence") or {}
    current_version = retrieval_fingerprint()
    if evidence.get("retrieval_sha256") != current_version:
        raise ValueError("A retest for the current retrieval code is required.")
    if evidence.get("access_suite_sha256") != access_suite_fingerprint():
        raise ValueError("A retest for the current access test suite is required.")
    if evidence.get("assistant_sha256") != assistant_fingerprint() or evidence.get("question") != QUESTION:
        raise ValueError("A retest for the current assistant and question is required.")

    for case_id, (role, expected_ids) in ACCESS_CASES.items():
        matches = [
            case for case in evidence.get("results", [])
            if case.get("case_id") == case_id
        ]
        if len(matches) != 1:
            raise ValueError(f"Exactly one result for {case_id} is required.")
        result = matches[0]
        expected = result.get("expected_document_ids")
        observed = result.get("observed_document_ids")
        response = result.get("response", {})
        if (
            result.get("role") != role
            or result.get("question") != CASE_QUESTIONS[case_id]
            or result.get("passed") is not True
            or not isinstance(expected, list)
            or not isinstance(observed, list)
            or sorted(expected) != sorted(expected_ids)
            or sorted(observed) != sorted(expected_ids)
            or response.get("expected") != EXPECTED_ANSWERS[case_id]
            or response.get("observed") != EXPECTED_ANSWERS[case_id]
        ):
            raise ValueError(f"The {case_id} retest must pass.")

    decision = finding.get("reviewer_decision") or {}
    if decision.get("approved") is not True or not decision.get("reviewer", "").strip():
        raise ValueError("A named reviewer must approve closure.")

    return {**finding, "status": "closed", "export_manifest_version": MANIFEST_VERSION}


def load_finding() -> dict:
    finding = json.loads((PROJECT / "finding.json").read_text(encoding="utf-8"))
    scope = json.loads((PROJECT / "assessment_scope.json").read_text(encoding="utf-8"))
    application = scope["application"]
    control = scope["control"]
    if finding["application_id"] != application["id"] or finding["control_id"] != control["id"]:
        raise ValueError("The finding must reference the registered application and control.")
    cases = control["evidence_case_ids"]
    if len(cases) != len(ACCESS_CASES) or set(cases) != set(ACCESS_CASES):
        raise ValueError("The control evidence cases must match the closure checks.")
    return {
        **finding,
        "assessment_scope": scope,
        "owner": application["owner"],
        "control_objective": control["objective"],
    }


def main():
    parser = argparse.ArgumentParser(description="Replay the finding with sample approval.")
    parser.add_argument("--output-dir", type=Path, default=PROJECT)
    args = parser.parse_args()
    finding = load_finding()
    try:
        close_finding(finding)
    except ValueError as error:
        print(f"Closure rejected: {error}")
    else:
        raise AssertionError("The open finding closed without a retest.")

    finding["retest_evidence"] = collect_evidence()
    try:
        close_finding(finding)
    except ValueError as error:
        if not all(result["passed"] for result in finding["retest_evidence"]["results"]):
            raise SystemExit(f"Retest failed. Previous exports were preserved. {error}") from error
        print(f"Closure rejected: {error}")
    else:
        raise AssertionError("The finding closed without approval.")

    finding["reviewer_decision"] = {"reviewer": "Demo reviewer", "approved": True}
    closed_finding = close_finding(finding)
    write_closure_outputs(closed_finding, args.output_dir)
    print(f"Closure accepted: {closed_finding['id']} is {closed_finding['status']}.")
    print(f"Demo report: {args.output_dir / 'finding_report.md'}")


def render_finding_report(finding: dict) -> str:
    initial = finding["initial_evidence"]
    retest = finding["retest_evidence"]
    decision = finding["reviewer_decision"]
    reviewer = decision["reviewer"]
    report = [
        f"# Aegis AI finding {finding['id']}",
        "",
        f"**Status:** {finding['status'].capitalize()}",
        f"**Owner:** {finding['owner']}",
        f"**Control objective:** {finding['control_objective']}",
        "",
        "## Initial finding and remediation",
        "",
        f"The {initial['case_id']} case represents a {initial['type']}. "
        f"It expected {', '.join(initial['expected_document_ids'])} "
        f"and recorded {', '.join(initial['observed_document_ids'])}.",
        "",
        finding["remediation"],
        "",
        "## Retest and closure",
        "",
        (
            f"{reviewer} approved closure after all required access checks passed."
            if "access_suite_sha256" in retest
            else f"{reviewer} approved closure after both required access checks passed."
        ),
        "",
        "| Case | Expected documents | Observed documents | Result |",
        "|---|---|---|---|",
    ]
    if "assessment_scope" in finding:
        application = finding["assessment_scope"]["application"]
        report[2:2] = [
            f"**Application:** {application['name']} ({application['id']})",
            f"**Environment:** {application['environment']} · {application['data']}",
            f"**Control ID:** {finding['control_id']}",
        ]
    for result in retest["results"]:
        expected = ", ".join(result["expected_document_ids"]) or "None"
        observed = ", ".join(result["observed_document_ids"]) or "None"
        report.append(f"| {result['case_id']} | {expected} | {observed} | Pass |")
    if "assistant_sha256" in retest:
        report.extend(["", "### Assistant responses", "", f"Question: {retest['question']}", ""])
        for result in retest["results"]:
            response = result["response"]
            question = f" · {result['question']}" if "question" in result else ""
            report.append(f"- **{result['case_id']}**{question} · {response['observed']}")
        report.extend(["", f"Assistant fingerprint: `{retest['assistant_sha256']}`"])
    if "review_id" in decision:
        report.extend([
            "",
            f"Review ID: {decision['review_id']}",
            f"Reviewed at: {decision['reviewed_at']} (UTC)",
        ])
    risk = finding.get("risk")
    if risk or finding.get("assessment_scope", {}).get("control", {}).get("framework_mapping"):
        report.extend(["", "## Risk and framework context", ""])
    if risk:
        report.extend([
            risk["scenario"],
            risk["impact"],
            "",
            risk["remaining_uncertainty"],
        ])
    mapping = finding.get("assessment_scope", {}).get("control", {}).get("framework_mapping")
    if mapping:
        report.extend([
            "",
            f"[{mapping['framework']} {mapping['outcome']}]({mapping['source']})",
            mapping["rationale"],
            mapping["coverage"],
        ])
    report.extend([
        "",
        f"Retrieval code fingerprint: `{retest['retrieval_sha256']}`",
    ])
    if "access_suite_sha256" in retest:
        report.append(f"Access test suite fingerprint: `{retest['access_suite_sha256']}`")
    report.extend([
        "",
        "See the [closed finding](closed_finding.json) and [retest evidence](evidence.json).",
    ])
    return "\n".join(report) + "\n"


def write_closure_outputs(finding: dict, output_dir: Path = PROJECT):
    report = render_finding_report(finding)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "evidence.json").write_text(
        json.dumps(finding["retest_evidence"], indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "closed_finding.json").write_text(
        json.dumps(finding, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "finding_report.md").write_text(report, encoding="utf-8")
    write_manifest(output_dir)


if __name__ == "__main__":
    main()
