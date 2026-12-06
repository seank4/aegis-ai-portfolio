# Aegis

Aegis is a governance and control-testing workbench around a deterministic, synthetic document assistant. It uses Python and SQLite to test role-based document access and to track findings through remediation and reviewer approval. It records what each test expected and observed, then links that evidence to a saved decision and a checksum-verified export.

## 60-second demo

**Same question, different access.** Both roles ask, “What does the budget memo say?” The employee gets no budget content. Finance gets the authorized synthetic excerpt. Both checks pass because the observed answers match the access policy.

![Aegis retest results for the employee and finance roles. Both observed answers match their expected results.](aegis-role-retest.png)

- **[Read the sample finding report](finding_report.md)** to see the simulated issue, remediation, retest results, and sample approval in one place.
- **[View the passing GitHub Actions run](https://github.com/seank4/aegis-ai-portfolio/actions/runs/47229436446).** The project has **33 automated tests** covering access rules, closure, export verification, and registry behavior. The sample assessment separately runs **six access scenarios** across two questions and three roles.
- **[Download the portfolio ZIP](https://github.com/seank4/aegis-ai-portfolio/releases/download/v1.0.0/Aegis-AI-portfolio.zip)** to try the dashboard on your machine.

## What Aegis demonstrates

| Capability | What to look for |
|---|---|
| Access verification | Aegis filters documents by role before assembling an answer. The evidence includes the question, permitted documents, and expected and observed responses. |
| Evidence-backed closure | The Python workflow requires passing evidence for the current code and a named reviewer approval. The report, closed finding, and evidence are saved with a checksum manifest. |
| Remediation and governance | The SQLite registry tracks applications, finding owners, due dates, and progress. Governance highlights overdue fixes and reviews that need attention. The demo maps its access evidence to [NIST AI RMF 1.0 Measure 2.7](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/#53-measure) as partial evidence for one control. |

## Run locally

Download and extract the [portfolio ZIP](https://github.com/seank4/aegis-ai-portfolio/releases/download/v1.0.0/Aegis-AI-portfolio.zip), then choose a mode:

- **Standalone preview:** Open `aegis_dashboard.html` directly in your browser. Browse **Findings → AEGIS-001** or run a simulated review with the bundled fixtures. Approvals can be downloaded from the page.
- **Python-backed dashboard:** With Python 3.9 or later, run `python3 dashboard.py --open-browser` from the extracted folder. Open **Findings → AEGIS-001 → Run retest** to execute the Python checks, then review and approve the result. **Saved reviews** shows past decisions, **Registry** tracks remediation, and **Governance** summarizes control coverage and open work. These records are stored locally.

### Reproduce the evidence

```bash
python3 -m unittest -v
python3 finding_workflow.py --output-dir demo-output
python3 verify_export.py demo-output
```

The demo command produces a fresh report, closed finding, access evidence, and checksum manifest using a sample approval. The standalone verifier checks the exported files and verifies that their records agree.

## Scope and limitations

Aegis uses synthetic documents and a deterministic assistant to make expected answers repeatable. The automated assessment covers one control in the sample application. Additional registry findings can be tracked for remediation. Reviewer names are local attestations, and the exports use unsigned checksums. Production authentication and generative model behavior are outside the scope of this demo.

## License

Aegis is released under the [MIT License](LICENSE).
