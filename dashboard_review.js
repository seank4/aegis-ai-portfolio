"use strict";

const fixture = JSON.parse(document.getElementById("review-fixture").textContent);
const form = document.getElementById("browser-approval");
const approve = document.getElementById("approve-browser-review");
const status = document.getElementById("browser-review-status");
const results = document.getElementById("browser-retest-results");
const download = document.getElementById("download-browser-review");
let retest = null;
let exportUrl = null;

document.getElementById("run-browser-retest").addEventListener("click", () => {
    if (exportUrl) URL.revokeObjectURL(exportUrl);
    exportUrl = null;
    download.hidden = true;
    download.removeAttribute("href");
    const cases = fixture.cases.map(({id, role, question, targetIds, expectedIds, expectedAnswer}) => {
        const observedIds = fixture.documents
            .filter(doc => doc.roles.includes(role))
            .map(doc => doc.id);
        const answer = fixture.documents
            .filter(doc => observedIds.includes(doc.id) && targetIds.includes(doc.id))
            .map(doc => doc.text)
            .join(" ") || fixture.noDocuments;
        return {
            id, role, question, expectedIds, observedIds, expectedAnswer, observedAnswer: answer,
            passed: JSON.stringify([...observedIds].sort()) === JSON.stringify([...expectedIds].sort())
                && answer === expectedAnswer,
        };
    });
    retest = {question: fixture.question, testedAt: new Date().toISOString(), cases};
    results.replaceChildren(...cases.map(result => {
        const item = document.createElement("li");
        item.textContent = `${result.role} · ${result.passed ? "Pass" : "Fail"}. ${result.question} `
            + `Expected: ${result.expectedAnswer} Observed: ${result.observedAnswer}`;
        return item;
    }));
    approve.disabled = !cases.every(result => result.passed);
    status.textContent = approve.disabled
        ? "Retest failed. Approval is unavailable."
        : "All access cases passed. Review the answers before approving.";
});

form.addEventListener("submit", event => {
    event.preventDefault();
    const reviewer = document.getElementById("browser-reviewer").value.trim();
    if (approve.disabled || !retest || !retest.cases.every(result => result.passed)) return;
    if (!reviewer) {
        status.textContent = "Enter a reviewer name to record approval.";
        return;
    }
    const record = {
        type: "aegis-browser-demo-review",
        findingId: fixture.findingId,
        scope: fixture.scope,
        retest,
        decision: {reviewer, approved: true, reviewedAt: new Date().toISOString()},
    };
    exportUrl = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], {type: "application/json"}));
    download.href = exportUrl;
    download.hidden = false;
    approve.disabled = true;
    status.textContent = `Demo approval recorded for ${reviewer}. Download it to keep a copy.`;
});
