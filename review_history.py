"""List saved reviews and check that each export set agrees."""

import argparse
from pathlib import Path

from export_review import inspect_export
from finding_workflow import PROJECT, load_finding
from record_evidence import access_suite_fingerprint, assistant_fingerprint, retrieval_fingerprint


def inspect_review(folder: Path) -> dict:
    finding = inspect_export(folder, require_manifest=False)
    if finding["reviewer_decision"].get("review_id") != folder.name:
        raise ValueError("review ID differs from folder name")
    return finding


def review_changes(saved: dict, current: dict, current_fingerprint: str) -> list[str]:
    changes = []
    if saved["retest_evidence"]["retrieval_sha256"] != current_fingerprint:
        changes.append("retrieval code")
    if saved["retest_evidence"].get("access_suite_sha256") != access_suite_fingerprint():
        changes.append("access test suite")
    if saved["retest_evidence"].get("assistant_sha256") != assistant_fingerprint():
        changes.append("assistant")
    if saved.get("assessment_scope") != current.get("assessment_scope"):
        changes.append("assessment scope")
    if any(
        saved.get(field) != current.get(field)
        for field in ("id", "initial_evidence", "risk", "remediation")
    ):
        changes.append("finding details")
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=PROJECT / "reviewed")
    args = parser.parse_args()
    if not args.output_dir.exists():
        print("No approved reviews saved yet.")
        return 0
    if not args.output_dir.is_dir():
        parser.error("The review history path must be a directory.")

    folders = sorted(
        (path for path in args.output_dir.iterdir() if path.is_dir() and not path.name.startswith(".")),
        reverse=True,
    )
    if not folders:
        print("No approved reviews saved yet.")
        return 0

    current = load_finding()
    current_fingerprint = retrieval_fingerprint()
    failed = False
    for folder in folders:
        try:
            finding = inspect_review(folder)
            changes = review_changes(finding, current, current_fingerprint)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"INCOMPLETE OR INCONSISTENT | {folder.name} | {error}")
            failed = True
            continue
        decision = finding["reviewer_decision"]
        coverage = f"REVIEW AGAIN ({', '.join(changes)})" if changes else "MATCHES CURRENT SCOPE AND CODE"
        manifest_status = "CHECKSUMS VERIFIED" if (folder / "manifest.json").is_file() else "LEGACY EXPORT"
        print(
            f"{finding['id']} | {decision['reviewed_at']} | {decision['reviewer']} | "
            f"{folder.name} | {coverage} | {manifest_status}"
        )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
