# Aegis AI

A local portfolio prototype that traces a document-access finding from a simulated failure to verified remediation and human review. A deterministic document assistant answers two questions by assembling excerpts from authorized synthetic documents. It uses Python's standard library.

## 60-second demo

1. Download and extract the [portfolio release](https://github.com/seank4/aegis-ai-portfolio/releases/tag/v1.0.0). Open `aegis_dashboard.html`, then select **Findings → AEGIS-001**.
2. Find **What does the budget memo say?** under **Retest evidence**. The employee receives no budget content. Finance receives the synthetic budget excerpt. Both are checked against explicit expectations.
3. Open **Governance** to see how the access checks support control AC-01. Open the [sample finding report](finding_report.md) to follow the evidence through the closure decision.

The standalone preview runs in a browser without setup. The Python-backed app adds saved approvals, review history, and remediation tracking.

![Aegis retest results: the employee receives no budget content, finance receives the synthetic excerpt, and both cases pass.](aegis-role-retest.png)

*The same budget question produces different answers based on document permissions.*

## Portfolio release

- **Quick preview:** Open [aegis_dashboard.html](aegis_dashboard.html) in a browser to explore the bundled synthetic assessment.
- **Full local workflow:** On macOS, double-click `Open Aegis Dashboard.command`. On other platforms, run `python3 dashboard.py --open-browser` from the extracted folder. The dashboard requires Python 3.9 or later and binds to the local computer.
- **Verification:** Run `python3 -m unittest -v` and `python3 verify_export.py .` from the extracted folder.

For a short interview demo, open the finding, compare the employee and finance answers to the direct budget question, run a Python retest, and save a review. Then use **Governance** to show how the control evidence connects to finding ownership and remediation tracking.

## Replay the portfolio demo

From the project folder, use Python 3.9 or later:

```bash
python3 finding_workflow.py --output-dir demo-output
```

The command uses a sample reviewer and writes its own copy of the [finding report](finding_report.md), [closed record](closed_finding.json), and [access evidence](evidence.json) to `demo-output/`, alongside a checksum manifest.

The case starts with a simulated disclosure of a finance-only budget memo. Aegis rejects closure without evidence, runs the current access checks, then rejects closure again until the sample reviewer approves. The employee check confirms the handbook remains accessible and the memo stays restricted. The finance check confirms the authorized user can still retrieve both documents. The report connects those results to the control and records the limits of the local test.

To explain the demo in an interview, read the report first and follow its evidence links. Then point to the closure rule in [finding_workflow.py](finding_workflow.py) and the access checks in [test_retrieval.py](test_retrieval.py). For a manually recorded approval, use the review command below.

### Interview walkthrough

1. **Show the boundary.** Open [document_assistant.py](document_assistant.py) and follow how retrieval filters document IDs before the answer can use their excerpts.
2. **Show the evidence.** In the report, compare the employee answer with the finance answer. The same question yields different content because their access differs. The unknown role receives no content.
3. **Show the decision.** Explain the failed closure attempts and how a named approval is stored with passing evidence. Verify the exported files with `python3 verify_export.py demo-output`.

The deterministic assistant makes response expectations exact and repeatable. The suite covers a general inventory question and a direct budget memo question, each across three supplied roles. Production authentication and generative model behavior would require separate implementation and tests.

## Assessment scope

For the read-only dashboard, run `python3 dashboard.py` and open `http://127.0.0.1:8000`. Browse Overview, Findings, and AEGIS-001 to see the saved demo evidence and closure decision. Run `python3 finding_workflow.py` to refresh the verified demo export.

**Governance** shows the access control, its linked test cases, the NIST mapping and coverage, and the remediation owner. In the Python-backed dashboard it also links to history, where changes that call for another review are flagged.

The live **Governance** page also includes a dated risk register, counts of overdue fixes and reviews needing attention, and the current approval status for the demo control. A fix is overdue when its due date has passed and it is still planned or in progress. Items marked **Ready for review** have their own count. Use your browser's Print command to save the page as a PDF.

For a browser preview without a server, run `python3 dashboard.py --export-html` and open `aegis_dashboard.html` directly.

For a Python-backed browser review, start `python3 dashboard.py`, open `http://127.0.0.1:8000`, and open AEGIS-001. **Run retest** executes the Python evidence generator. Approval saves to the same local history as the CLI. Each running dashboard keeps one pending retest for up to 15 minutes, and a fresh retest replaces the pending one. Reviewer names are local attestations.

On macOS, you can also double-click `Open Aegis Dashboard.command` in Finder. It starts the dashboard on an available port and opens your browser. Leave the Terminal window open while using it.

After approval, the dashboard opens the saved review with links to its report, evidence, closed record, and checksum manifest. Use **Saved reviews → Needs attention** to focus on approvals that need a fresh review or exports that failed verification. The standalone dashboard keeps the sample exports available as downloads, including the checksum manifest.

The live Overview labels its sample metrics separately from Python-backed approval counts. It links to the latest current approval and can reopen an unexpired pending retest. Refreshing a pending result displays the same run. Starting a new retest replaces it.

## Local assessment registry

The Python-backed dashboard creates a local SQLite database and imports the demo application and AEGIS-001 at launch. Importing again preserves existing records. Open **Registry** to browse the saved inventory and finding details.

```bash
python3 registry.py add-application APP-002 "Sample support assistant" "Support team"
python3 registry.py add-finding AEGIS-002 APP-002 "Review document access" "Support team" "Document the access policy"
```

New entries are open tracking records. AEGIS-001 links to the existing Python retest and approval workflow, with its decisions still stored in the review exports.

Open a record in **Registry** to assign a remediation owner, set or clear a due date, choose a stage, and save a progress note. Each save updates the plan and adds a timestamped timeline entry in one database transaction. **Ready for review** signals that the fix can be reviewed. Closure approval remains a separate step.

In the standalone preview, open the finding and scroll to **Run a new demo review**. Run the retest, check the six question-and-role results, enter a name, and approve closure. Download the browser approval to retain it. This browser simulation uses synthetic fixtures embedded in the HTML and creates a separate download. Run `python3 review_finding.py` for the Python-backed workflow and its review history.

The application and its internal access control are registered in `assessment_scope.json`. The finding references both IDs. Aegis checks that the control references the required evidence cases and copies the scope into the closed record so reviewers can see what the approval covered.

The example finding documents the potential business impact and remaining uncertainty. The control links its retest evidence to [NIST AI RMF 1.0 Measure 2.7](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/#53-measure) as partial evidence for evaluating and documenting AI system security.

## Review a finding

Run `python3 review_finding.py` from the project folder.

1. **Retest the current retrieval code.** Aegis checks that employees can see the handbook, finance can see both documents, and an unrecognized role sees neither. The evidence records fingerprints of the retrieval code and the access test suite so reviewers can identify which implementation and checks produced the result.
2. **Review the evidence.** The command shows the control objective, remediation, and expected and observed results. Enter your name and type `approve` if those results support closure. Aegis records the supplied name and time as a local demo attestation.
3. **Save the review.** Aegis rechecks the evidence against the current code fingerprint before closing the finding. Each approval creates its own folder under `reviewed/` with the evidence, closed record, and Markdown report. The report and closed record share the same review ID and UTC timestamp. Keeping each review together makes it possible to trace a past decision after a new review runs.

Run `python3 -m unittest -v` to check the access rules, closure requirements, and consistency of saved evidence. Run `python3 finding_workflow.py` to replay the example with sample approval.

## Inspect past reviews

Run `python3 review_history.py` to list approved reviews and check whether the finding, evidence, and report still agree. An incomplete or inconsistent export gives the command a nonzero exit status. This is a local consistency check. File signatures and authenticated reviewer identities would require additional controls.

History also compares each approval with the current retrieval code, access suite, assessment scope, and finding details. A change is labeled `REVIEW AGAIN` so you can keep the earlier decision for reference and run a fresh review for the changed scope. Reviews created before the suite fingerprint was introduced also get this label.

Run `python3 verify_export.py demo-output` to check a copied demo export, or supply the path to an approved review folder. The command reports missing or changed files and exits with an error when verification fails. Review history applies the same checksum check and labels earlier approvals without a manifest as legacy exports. The checksums detect changes relative to the saved manifest. A person who can replace both the files and the manifest can recalculate them.

The verifier also checks the approval record, saved scope, retest results, and report against one another. It uses the scope bundled with the export, so it works on copied or renamed folders without comparing the approval to the current source files. Use history when you also want to know whether a new review is due.

## Automated verification on GitHub

When this project is hosted on GitHub with Actions enabled, the **Verify Aegis** workflow runs on pushes and pull requests. It runs the test suite and attaches fresh access evidence to the workflow run, including when an access check fails. Reviewer approval remains a separate local step. Personal review records under `reviewed/` are ignored by Git by default.
