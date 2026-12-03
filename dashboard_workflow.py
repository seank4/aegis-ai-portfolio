"""Keep a pending local browser retest and save approved reviews."""

import json
import secrets
import subprocess
import sys
from threading import Lock
from time import monotonic

from finding_workflow import PROJECT, load_finding
from record_evidence import retrieval_fingerprint
from review_finding import save_review
from review_history import inspect_review, review_changes


class DashboardWorkflow:
    def __init__(self, output_dir=PROJECT / "reviewed"):
        self.output_dir = output_dir
        self.form_token = secrets.token_urlsafe(32)
        self.lock = Lock()
        self.pending = None

    def pending_retest(self):
        with self.lock:
            if not self.pending:
                return None
            run_id, expires, finding, evidence = self.pending
            if monotonic() >= expires or finding != load_finding() or review_changes(
                {**finding, "retest_evidence": evidence}, finding, retrieval_fingerprint()
            ):
                self.pending = None
                return None
            return run_id, evidence

    def review_summary(self):
        current = load_finding()
        fingerprint = retrieval_fingerprint()
        summary = {"current": [], "outdated": [], "inconsistent": []}
        for folder in sorted(self.output_dir.glob("[!.]*"), reverse=True):
            if not folder.is_dir() or folder.is_symlink():
                continue
            try:
                finding = inspect_review(folder)
                label = "outdated" if review_changes(finding, current, fingerprint) else "current"
                summary[label].append(folder.name)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                summary["inconsistent"].append(folder.name)
        return summary

    def retest(self):
        with self.lock:
            self.pending = None
            finding = load_finding()
            result = subprocess.run(
                [sys.executable, "-B", str(PROJECT / "record_evidence.py")],
                cwd=PROJECT, capture_output=True, text=True, timeout=10,
            )
            if result.returncode not in (0, 1) or not result.stdout:
                raise ValueError("The Python retest could not produce evidence.")
            evidence = json.loads(result.stdout)
            run_id = secrets.token_urlsafe(24)
            self.pending = (run_id, monotonic() + 900, finding, evidence)
            return run_id, evidence

    def approve(self, run_id, reviewer):
        with self.lock:
            if not self.pending or self.pending[0] != run_id:
                raise ValueError("Run a fresh retest before approving.")
            _, expires, finding, evidence = self.pending
            if monotonic() >= expires or finding != load_finding():
                self.pending = None
                raise ValueError("Assessment changed or the retest expired. Run a fresh retest.")
            reviewer = reviewer.strip()
            if not reviewer or len(reviewer) > 100:
                raise ValueError("Enter a reviewer name of up to 100 characters.")
            saved = save_review(finding, evidence, reviewer, self.output_dir)
            self.pending = None
            return saved
