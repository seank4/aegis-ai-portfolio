"""Serve the local, read-only Aegis dashboard."""

import argparse
from base64 import b64encode
from html import escape
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from subprocess import TimeoutExpired
from urllib.parse import parse_qs, quote, urlsplit
import webbrowser

from dashboard_workflow import DashboardWorkflow
from export_review import inspect_export
from finding_workflow import PROJECT, load_finding
from governance_reporting import render_governance_summary
from document_assistant import DOCUMENT_TEXT, NO_DOCUMENTS, QUESTION, QUESTION_DOCUMENTS
from record_evidence import ACCESS_CASES, CASE_QUESTIONS, EXPECTED_ANSWERS, retrieval_fingerprint
from retrieval import DOCUMENT_ROLES
from registry import REMEDIATION_STAGES, Registry
from review_history import inspect_review, review_changes


def browser_review_panel(finding):
    fixture = {
        "findingId": finding["id"],
        "scope": finding["assessment_scope"],
        "question": QUESTION,
        "noDocuments": NO_DOCUMENTS,
        "documents": [
            {"id": document_id, "roles": sorted(roles), "text": DOCUMENT_TEXT[document_id]}
            for document_id, roles in DOCUMENT_ROLES.items()
        ],
        "cases": [
            {"id": case_id, "role": role, "expectedIds": expected,
             "question": CASE_QUESTIONS[case_id], "targetIds": QUESTION_DOCUMENTS[CASE_QUESTIONS[case_id]],
             "expectedAnswer": EXPECTED_ANSWERS[case_id]}
            for case_id, (role, expected) in ACCESS_CASES.items()
        ],
    }
    fixture_json = json.dumps(fixture).replace("<", "\\u003c")
    script = (PROJECT / "dashboard_review.js").read_text(encoding="utf-8")
    return f"""
<section class="browser-review"><h2>Run a new demo review</h2>
<p>This standalone workflow checks bundled synthetic fixtures in your browser.
Download the approval to keep it. The Python review history is separate.</p>
<button type="button" id="run-browser-retest">Run retest</button>
<p role="status" id="browser-review-status">Run the retest to enable approval.</p>
<ul id="browser-retest-results"></ul>
<form id="browser-approval">
<label for="browser-reviewer">Reviewer name</label>
<input id="browser-reviewer" required maxlength="100">
<button id="approve-browser-review" disabled>Approve closure</button>
</form>
<p><a id="download-browser-review" download="aegis-browser-review.json" hidden>Download demo approval</a></p>
</section>
<script type="application/json" id="review-fixture">{fixture_json}</script>
<script>{script}</script>"""


REVIEW_FILES = {
    "finding_report.md": "text/plain",
    "evidence.json": "application/json",
    "closed_finding.json": "application/json",
    "manifest.json": "application/json",
}


def page(title, section, content, *, live=False):
    links = (("/", "Overview"), ("/findings", "Findings"), ("/governance", "Governance"))
    if live:
        links += (("/registry", "Registry"), ("/reviews", "Saved reviews"))
    nav = "".join(
        f'<a href="{url}"' + (' aria-current="page"' if label == section else "") + f'>{label}</a>'
        for url, label in links
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | Aegis AI</title><link rel="stylesheet" href="/dashboard.css">
</head><body><header><a class="brand" href="/">Aegis AI</a><nav aria-label="Main navigation">{nav}</nav></header>
<main id="main-content"><h1>{escape(title)}</h1>{content}</main></body></html>""".replace(
        "<body>", '<body><a class="skip-link" href="#main-content">Skip to content</a>', 1
    )


def render_dashboard(path, finding, controls="", *, live=False):
    application = finding["assessment_scope"]["application"]
    control = finding["assessment_scope"]["control"]
    evidence = finding["retest_evidence"]
    finding_id = escape(finding["id"])
    finding_link = f'<a href="/findings/{finding_id}">{finding_id}</a>'
    status = escape(finding["status"].capitalize())
    if path == "/":
        passed = sum(result["passed"] for result in evidence["results"])
        return page("Overview", "Overview", f"""
<p class="intro">Security assessment for the {escape(application['name'].lower())}.</p>
<div class="metrics">
<section><span>Applications assessed</span><strong>1</strong></section>
<section><span>Sample finding status</span><strong>{status}</strong></section>
<section><span>Sample access checks passed</span><strong>{passed}/{len(evidence['results'])}</strong></section>
</div>
<section><h2>Assessment scope</h2>
<dl><dt>Application</dt><dd>{escape(application['name'])} · {escape(application['id'])}</dd>
<dt>Control</dt><dd>{escape(control['id'])} · {escape(control['objective'])}</dd></dl>
<p>{finding_link} · <span class="status">{status}</span></p></section>{controls}""", live=live)
    if path == "/findings":
        return page("Findings", "Findings", f"""
<p class="intro">Findings in the saved demo assessment.</p>
<section class="table-wrap"><table><thead><tr><th scope="col">Finding</th><th scope="col">Control objective</th>
<th scope="col">Owner</th><th scope="col">Status</th></tr></thead>
<tbody><tr><td>{finding_link}</td><td>{escape(control['objective'])}</td>
<td>{escape(finding['owner'])}</td><td><span class="status">{status}</span></td></tr></tbody>
</table></section>""", live=live)
    if path == "/governance":
        mapping = control["framework_mapping"]
        risk = finding["risk"]
        cases = "".join(f"<li><code>{escape(case)}</code></li>" for case in control["evidence_case_ids"])
        source = "https://airc.nist.gov/airmf-resources/airmf/5-sec-core/#53-measure"
        return page("Governance", "Governance", f"""{controls}
<p class="intro">Control coverage and remediation for the saved demo assessment.</p>
<div class="governance-grid">
<section><h2>Control and evidence</h2>
<dl><dt>Control</dt><dd>{escape(control['id'])} · {escape(control['objective'])}</dd>
<dt>Application</dt><dd>{escape(application['name'])} · {escape(application['id'])}</dd>
<dt>Evidence cases</dt><dd><ul class="case-list">{cases}</ul></dd></dl></section>
<section><h2>Framework mapping</h2>
<p><a href="{source}">{escape(mapping['framework'])} · {escape(mapping['outcome'])}</a></p>
<p>{escape(mapping['rationale'])}</p><p>{escape(mapping['coverage'])}</p></section>
</div>
<section><h2>Remediation</h2>
<dl><dt>Finding and status</dt><dd>{finding_link} · <span class="status">{status}</span></dd>
<dt>Owner</dt><dd>{escape(finding['owner'])}</dd>
<dt>Corrective action</dt><dd>{escape(finding['remediation'])}</dd>
<dt>Potential impact</dt><dd>{escape(risk['impact'])}</dd>
<dt>Remaining uncertainty</dt><dd>{escape(risk['remaining_uncertainty'])}</dd></dl></section>""", live=live)

    initial = finding["initial_evidence"]
    decision = finding["reviewer_decision"]
    risk = finding["risk"]
    rows = "".join(
        f"<tr><th scope='row'>{escape(result['role'])}</th>"
        f"<td>{escape(result.get('question', evidence['question']))}</td>"
        f"<td>{escape(', '.join(result['observed_document_ids']) or 'None')}</td>"
        f"<td>{escape(result['response']['expected'])}</td>"
        f"<td>{escape(result['response']['observed'])}</td>"
        f"<td>{'Pass' if result['passed'] else 'Fail'}</td></tr>"
        for result in evidence["results"]
    )
    approval_type = "Recorded approval" if "review_id" in decision else "Sample demo approval"
    return page(finding_id, "Findings", f"""
<p class="intro">{escape(control['objective'])} <span class="status">{status}</span></p>
<section><h2>Finding and remediation</h2>
<dl><dt>Initial result</dt><dd>{escape(initial['type'].capitalize())}. Expected
{escape(', '.join(initial['expected_document_ids']))}; observed
{escape(', '.join(initial['observed_document_ids']))}.</dd>
<dt>Business impact</dt><dd>{escape(risk['impact'])}</dd>
<dt>Remediation</dt><dd>{escape(finding['remediation'])}</dd></dl></section>
<section><h2>Retest evidence</h2>
<div class="table-wrap"><table><thead><tr><th scope="col">Role</th><th scope="col">Question</th><th scope="col">Permitted documents</th>
<th scope="col">Expected answer</th><th scope="col">Observed answer</th><th scope="col">Result</th></tr></thead>
<tbody>{rows}</tbody></table></div><p>{escape(risk['remaining_uncertainty'])}</p></section>
<section><h2>Closure decision</h2><p>{approval_type} by {escape(decision['reviewer'])}.</p>
<p><a href="/exports/finding_report.md">Finding report</a> ·
<a href="/exports/evidence.json">Retest evidence</a> ·
<a href="/exports/closed_finding.json">Closed record</a> ·
<a href="/exports/manifest.json">Checksum manifest</a></p></section>{controls}""", live=live)


class DashboardHandler(BaseHTTPRequestHandler):
    def reply_page(self, status, title, content):
        section = "Saved reviews" if title.startswith("Saved review") else "Findings"
        self.send_body(status, "text/html", page(title, section, content, live=True).encode())

    def show_registry(self, query):
        registry = self.server.registry
        finding_id = parse_qs(query).get("id", [None])[0]
        if finding_id:
            findings = registry.findings(finding_id)
            if not findings:
                self.reply_page(404, "Finding not found", "<p><a href='/registry'>Registry</a></p>")
                return
            finding = findings[0]
            workflow = (
                '<a href="/findings/AEGIS-001">Open demo finding and retest</a>'
                if finding["source"] == "demo" else "Registered for tracking."
            )
            status = "See Python review history" if finding["source"] == "demo" else finding["status"].capitalize()
            plan, events = registry.remediation_for(finding_id)
            stage = plan["stage"] if plan else "planned"
            owner = plan["owner"] if plan else finding["owner"]
            due = (plan["due_date"] or "") if plan else ""
            options = "".join(
                f'<option value="{key}"{" selected" if key == stage else ""}>{label}</option>'
                for key, label in REMEDIATION_STAGES.items()
            )
            timeline = "".join(
                f"<li><strong>{escape(REMEDIATION_STAGES[event['stage']])}</strong> · "
                f"{escape(event['recorded_at'])}<br>{escape(event['owner'])} · "
                f"Due {escape(event['due_date'] or 'not set')}<br>{escape(event['note'])}</li>"
                for event in events
            )
            content = f"""<section><h2>{escape(finding['title'])}</h2><dl>
<dt>Application</dt><dd>{escape(finding['application_name'])}</dd>
<dt>Owner</dt><dd>{escape(finding['owner'])}</dd>
<dt>Status</dt><dd>{escape(status)}</dd>
<dt>Remediation</dt><dd>{escape(finding['remediation'])}</dd>
</dl><p>{workflow}</p></section>
<section class="remediation-form"><h2>Remediation plan</h2>
<form method="post" action="/registry/remediation">
<input type="hidden" name="token" value="{self.server.workflow.form_token}">
<input type="hidden" name="id" value="{escape(finding_id, quote=True)}">
<label>Remediation owner <input name="owner" required maxlength="100" value="{escape(owner, quote=True)}"></label>
<label>Due date <input name="due_date" type="date" value="{escape(due, quote=True)}"></label>
<label>Stage <select name="stage">{options}</select></label>
<label class="wide">Progress note <textarea name="note" maxlength="1000"></textarea></label>
<button>Save remediation update</button>
</form></section><section><h2>Remediation timeline</h2>
{f'<ol>{timeline}</ol>' if timeline else '<p>No remediation updates yet.</p>'}</section>"""
            self.send_body(200, "text/html", page(finding_id, "Registry", content, live=True).encode())
            return
        applications = registry.applications()
        findings = registry.findings()
        app_items = "".join(
            f"<li>{escape(row['name'])} · {escape(row['id'])} · {escape(row['owner'])}</li>"
            for row in applications
        )
        rows = "".join(
            f'<tr><td><a href="/registry?id={quote(row["id"], safe="")}">{escape(row["id"])}</a></td>'
            f'<td>{escape(row["title"])}</td><td>{escape(row["application_name"])}</td>'
            f'<td>{escape(row["owner"])}</td><td>{"Demo workflow" if row["source"] == "demo" else escape(row["status"].capitalize())}</td></tr>'
            for row in findings
        )
        content = f"""<section><h2>Applications ({len(applications)})</h2><ul>{app_items}</ul></section>
<section class="table-wrap"><h2>Findings ({len(findings)})</h2><table><thead><tr>
<th scope="col">ID</th><th scope="col">Finding</th><th scope="col">Application</th>
<th scope="col">Owner</th><th scope="col">Status</th></tr></thead><tbody>{rows}</tbody></table></section>"""
        self.send_body(200, "text/html", page("Assessment registry", "Registry", content, live=True).encode())

    def show_retest(self, run_id, evidence):
        rows = "".join(
            f"<li><strong>{escape(case['role'])} · {'Pass' if case['passed'] else 'Fail'}</strong>"
            f"<br>{escape(case.get('question', evidence['question']))}"
            f"<br>Expected: {escape(case['response']['expected'])}"
            f"<br>Observed: {escape(case['response']['observed'])}</li>"
            for case in evidence["results"]
        )
        approval = "<p>The retest failed. Closure is unavailable.</p>"
        if evidence["results"] and all(case["passed"] for case in evidence["results"]):
            token = self.server.workflow.form_token
            approval = f"""<form method="post" action="/reviews/approve">
<input type="hidden" name="token" value="{token}">
<input type="hidden" name="run" value="{run_id}">
<label>Reviewer name <input name="reviewer" required maxlength="100"></label>
<button>Approve closure</button></form>"""
        self.reply_page(200, "Python retest", f'<section class="browser-review"><p class="long-id">Run ID: {run_id}</p><ul>{rows}</ul>{approval}</section>')

    def do_POST(self):
        workflow = self.server.workflow
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16384 or self.headers.get_content_type() != "application/x-www-form-urlencoded":
                raise ValueError()
            form = parse_qs(self.rfile.read(length).decode(), max_num_fields=6)
        except ValueError:
            self.send_error(400)
            return
        if form.get("token") != [workflow.form_token]:
            self.send_error(403)
            return
        try:
            if self.path == "/reviews/retest":
                workflow.retest()
                self.send_response(303)
                self.send_header("Location", "/pending-retest")
                self.end_headers()
            elif self.path == "/reviews/approve":
                saved = workflow.approve(form.get("run", [""])[0], form.get("reviewer", [""])[0])
                self.send_response(303)
                self.send_header("Location", f"/reviews/{quote(saved.name, safe='')}")
                self.end_headers()
            elif self.path == "/registry/remediation":
                finding_id = form.get("id", [""])[0]
                self.server.registry.update_remediation(
                    finding_id, form.get("owner", [""])[0], form.get("due_date", [""])[0],
                    form.get("stage", [""])[0], form.get("note", [""])[0],
                )
                self.send_response(303)
                self.send_header("Location", f"/registry?id={quote(finding_id, safe='')}")
                self.end_headers()
            else:
                self.send_error(404)
        except (OSError, ValueError, TimeoutExpired, sqlite3.Error) as error:
            self.reply_page(409, "Review unavailable",
                            f"<p>{escape(str(error))}</p><p><a href='/findings'>Back to findings</a></p>")

    def send_body(self, status, media_type, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        if path == "/pending-retest":
            pending = self.server.workflow.pending_retest()
            if pending:
                self.show_retest(*pending)
            else:
                self.reply_page(404, "No current retest", "<p><a href='/findings'>Open the finding to run a fresh retest.</a></p>")
            return
        if path == "/registry":
            self.show_registry(url.query)
            return
        if path == "/reviews" or path.startswith("/reviews/"):
            workflow = self.server.workflow
            folders = sorted(workflow.output_dir.glob("[!.]*"), reverse=True)
            if path == "/reviews":
                rows = []
                attention_only = parse_qs(url.query).get("filter") == ["attention"]
                current = load_finding()
                fingerprint = retrieval_fingerprint()
                for folder in folders:
                    if not folder.is_dir():
                        continue
                    try:
                        finding = inspect_review(folder)
                        changes = review_changes(finding, current, fingerprint)
                        decision = finding["reviewer_decision"]
                        status = f"Review again: {', '.join(changes)}" if changes else "Matches current scope and code"
                        if attention_only and not changes:
                            continue
                        rows.append(
                            f'<tr><td><a href="/reviews/{quote(folder.name, safe="")}">{escape(finding["id"])}</a></td>'
                            f'<td>{escape(decision["reviewer"])}</td><td>{escape(decision["reviewed_at"])}</td>'
                            f'<td>{escape(status)}</td></tr>'
                        )
                    except (OSError, ValueError, KeyError, TypeError, AttributeError):
                        rows.append(f'<tr><td colspan="4">{escape(folder.name)} · Incomplete or inconsistent</td></tr>')
                content = '<p><a href="/reviews">All reviews</a> · <a href="/reviews?filter=attention">Needs attention</a></p>'
                if rows:
                    content += ('<section class="table-wrap"><table><thead><tr><th scope="col">Finding</th>'
                                '<th scope="col">Reviewer</th><th scope="col">Reviewed (UTC)</th>'
                                '<th scope="col">Coverage</th></tr></thead><tbody>' + "".join(rows) +
                                '</tbody></table></section>')
                else:
                    content += "<p>No reviews need attention.</p>" if attention_only else "<p>No saved reviews yet.</p>"
                self.reply_page(200, "Saved reviews", content)
                return
            for folder in folders:
                route = f"/reviews/{quote(folder.name, safe='')}"
                if not folder.is_dir() or folder.is_symlink() or not (path == route or path.startswith(route + "/")):
                    continue
                filename = path[len(route) + 1:]
                if filename and filename not in REVIEW_FILES:
                    break
                try:
                    finding = inspect_review(folder)
                    if filename:
                        if not (folder / filename).is_file():
                            self.send_error(404)
                        else:
                            self.send_body(200, REVIEW_FILES[filename], (folder / filename).read_bytes())
                        return
                    decision = finding["reviewer_decision"]
                    changes = review_changes(finding, load_finding(), retrieval_fingerprint())
                    coverage = "Review again: " + ", ".join(changes) if changes else "Matches current scope and code"
                    files = " · ".join(f'<a href="{route}/{name}">{name}</a>' for name in REVIEW_FILES if (folder / name).is_file())
                    self.reply_page(200, f"Saved review · {finding['id']}", f"""
<section><h2>Approval record</h2><dl>
<dt>Reviewer</dt><dd>{escape(decision['reviewer'])}</dd>
<dt>Reviewed (UTC)</dt><dd>{escape(decision['reviewed_at'])}</dd>
<dt>Review ID</dt><dd class="long-id">{escape(decision['review_id'])}</dd>
<dt>Coverage</dt><dd>{escape(coverage)}</dd></dl></section>
<section><h2>Evidence and report</h2><p>{files}</p></section>
<p><a href="/reviews">Back to saved reviews</a></p>""")
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    self.send_error(409, "Review export is inconsistent")
                return
            self.send_error(404)
            return
        if path == "/dashboard.css":
            self.send_body(200, "text/css", (PROJECT / "dashboard.css").read_bytes())
            return
        exports = {f"/exports/{name}": media for name, media in REVIEW_FILES.items()}
        try:
            finding = inspect_export(PROJECT)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            content = "<p>Regenerate the demo export with <code>python3 finding_workflow.py</code>.</p>"
            self.send_body(503, "text/html", page("Assessment unavailable", "", content).encode())
            return
        if path in exports:
            self.send_body(200, exports[path], (PROJECT / path.rsplit("/", 1)[1]).read_bytes())
        elif path in ("/", "/findings", "/governance", f"/findings/{finding['id']}"):
            controls = ""
            if path == f"/findings/{finding['id']}":
                token = self.server.workflow.form_token
                controls = f"""<section class="browser-review"><h2>Run a Python review</h2>
<form method="post" action="/reviews/retest"><input type="hidden" name="token" value="{token}">
<button>Run retest</button><a href="/reviews">Saved reviews</a></form></section>"""
            elif path == "/governance":
                controls = render_governance_summary(
                    self.server.registry.risk_register(),
                    self.server.workflow.review_summary(),
                    load_finding()["assessment_scope"]["control"],
                )
            elif path == "/":
                workflow = self.server.workflow
                summary = workflow.review_summary()
                current = summary["current"]
                attention = len(summary["outdated"]) + len(summary["inconsistent"])
                latest = (
                    f'<a href="/reviews/{quote(current[0], safe="")}">Open latest current approval</a>'
                    if current else '<a href="/findings">Open the finding to run a retest</a>'
                )
                pending = workflow.pending_retest()
                resume = '<p><a href="/pending-retest">Resume pending retest</a></p>' if pending else ""
                controls = f"""<section><h2>Python review status</h2>
<p>{len(current)} current approvals · {attention} saved reviews need attention</p>
<p>{latest} · <a href="/reviews?filter=attention">Needs attention</a></p>{resume}</section>"""
            self.send_body(200, "text/html", render_dashboard(path, finding, controls, live=True).encode())
        else:
            self.send_body(404, "text/html", page("Page not found", "", "<p><a href='/'>Overview</a></p>").encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open-browser", action="store_true", help="Open the dashboard in your browser.")
    parser.add_argument("--export-html", action="store_true", help="Write a self-contained browser preview.")
    args = parser.parse_args()
    if args.export_html:
        finding = inspect_export(PROJECT)
        detail_path = f"/findings/{finding['id']}"
        views = (("/", "overview"), ("/findings", "findings"), (detail_path, "finding-details"),
                 ("/governance", "governance"))
        sections = []
        for route, anchor in views:
            body = render_dashboard(route, finding).split('<main id="main-content">', 1)[1].split("</main>", 1)[0]
            if anchor == "finding-details":
                body += browser_review_panel(finding)
            sections.append(f'<div id="{anchor}" class="export-view">{body}</div>')
        preview = page("Dashboard", "Overview", "".join(sections))
        preview = preview.replace("<h1>Dashboard</h1>", "", 1)
        preview = preview.replace(
            '<link rel="stylesheet" href="/dashboard.css">',
            f"<style>{(PROJECT / 'dashboard.css').read_text(encoding='utf-8')}"
            ".export-view + .export-view { margin-top: 3rem; }</style>",
        )
        for route, anchor in views:
            preview = preview.replace(f'href="{route}"', f'href="#{anchor}"')
        for filename in REVIEW_FILES:
            data = b64encode((PROJECT / filename).read_bytes()).decode("ascii")
            preview = preview.replace(
                f'href="/exports/{filename}"',
                f'href="data:application/octet-stream;base64,{data}" download="{filename}"',
            )
        output = PROJECT / "aegis_dashboard.html"
        output.write_text(preview, encoding="utf-8")
        print(f"Dashboard preview: {output}")
        return
    with ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler) as server:
        server.workflow = DashboardWorkflow()
        server.registry = Registry()
        server.registry.import_demo()
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Aegis dashboard: {url}", flush=True)
        if args.open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
