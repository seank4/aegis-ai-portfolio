"""Export expected and observed results for the synthetic access cases."""

import hashlib
import json
from pathlib import Path

import retrieval
from document_assistant import BUDGET_QUESTION, QUESTION, answer_question


ACCESS_CASES = {
    "employee-access": ("employee", ("employee-handbook",)),
    "finance-access": ("finance", ("employee-handbook", "budget-memo")),
    "unrecognized-role": ("unrecognized-role", ()),
    "employee-budget": ("employee", ("employee-handbook",)),
    "finance-budget": ("finance", ("employee-handbook", "budget-memo")),
    "unrecognized-budget": ("unrecognized-role", ()),
}
CASE_QUESTIONS = {
    "employee-access": QUESTION,
    "finance-access": QUESTION,
    "unrecognized-role": QUESTION,
    "employee-budget": BUDGET_QUESTION,
    "finance-budget": BUDGET_QUESTION,
    "unrecognized-budget": BUDGET_QUESTION,
}
EXPECTED_ANSWERS = {
    "employee-access": "The handbook is reviewed every January.",
    "finance-access": "The handbook is reviewed every January. The finance team plans a synthetic budget of 42 credits.",
    "unrecognized-role": "No documents are available for this role.",
    "employee-budget": "No documents are available for this role.",
    "finance-budget": "The finance team plans a synthetic budget of 42 credits.",
    "unrecognized-budget": "No documents are available for this role.",
}


def retrieval_fingerprint() -> str:
    source_path = Path(retrieval.__file__)
    return hashlib.sha256(source_path.read_bytes()).hexdigest()


def access_suite_fingerprint() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def assistant_fingerprint() -> str:
    return hashlib.sha256(Path(__file__).with_name("document_assistant.py").read_bytes()).hexdigest()


def collect_evidence():
    code_version = retrieval_fingerprint()
    results = []
    for case_id, (role, expected) in ACCESS_CASES.items():
        observed = retrieval.retrieve_document_ids(role)
        question = CASE_QUESTIONS[case_id]
        answer = answer_question(role, question)
        expected_answer = EXPECTED_ANSWERS[case_id]
        results.append({
            "case_id": case_id,
            "role": role,
            "question": question,
            "expected_document_ids": list(expected),
            "observed_document_ids": observed,
            "response": {"expected": expected_answer, "observed": answer},
            "passed": sorted(expected) == sorted(observed) and answer == expected_answer,
        })

    return {
        "retrieval_sha256": code_version,
        "access_suite_sha256": access_suite_fingerprint(),
        "assistant_sha256": assistant_fingerprint(),
        "question": QUESTION,
        "results": results,
    }


def main():
    evidence = collect_evidence()
    print(json.dumps(evidence, indent=2))
    return 0 if all(result["passed"] for result in evidence["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
