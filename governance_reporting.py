"""Summarize local risks, remediation schedules, and review coverage."""

from datetime import date
from html import escape
from urllib.parse import quote

from registry import REMEDIATION_STAGES


def due_state(row, today):
    if row["status"] == "closed":
        return "Closed"
    if row["stage"] == "ready_for_review":
        return "Ready for review"
    if not row["due_date"]:
        return "No due date"
    due = date.fromisoformat(row["due_date"])
    if due < today:
        return "Overdue"
    if due == today:
        return "Due today"
    return "Scheduled"


def render_governance_summary(register, reviews, control, today=None):
    today = today or date.today()
    entries = [(row, due_state(row, today)) for row in register]
    overdue = sum(state == "Overdue" for _, state in entries)
    ready = sum(state == "Ready for review" for _, state in entries)
    attention = len(reviews["outdated"]) + len(reviews["inconsistent"])
    rows = "".join(
        f'<tr><th scope="row"><a href="/registry?id={quote(row["id"], safe="")}">'
        f'{escape(row["id"])}</a><br>{escape(row["title"])}</th>'
        f'<td>{escape(row["application_name"])}</td><td>{escape(row["owner"])}</td>'
        f'<td>{escape(REMEDIATION_STAGES.get(row["stage"], "Not planned"))}</td>'
        f'<td>{escape(row["due_date"] or "Not set")}<br>{escape(state)}</td>'
        f'<td>{escape(control["id"]) if row["source"] == "demo" else "Unmapped"}</td></tr>'
        for row, state in entries
    )
    verdict = (
        '<a href="/reviews">Current approval available</a>' if reviews["current"]
        else "Fresh approval needed"
    )
    return f"""
<section><h2>Governance report</h2><p>As of {today.isoformat()} · Local registry and Python reviews</p>
<div class="metrics governance-metrics">
<div><span>Registered findings</span><strong>{len(entries)}</strong></div>
<div><span>Overdue fixes</span><strong>{overdue}</strong></div>
<div><span>Ready for review</span><strong>{ready}</strong></div>
<div><span>Saved reviews needing attention</span><strong>{attention}</strong></div>
</div>
<p><a href="/reviews?filter=attention">Review queue</a></p></section>
<section class="table-wrap"><h2>Risk register</h2>
<table><thead><tr><th scope="col">Finding</th><th scope="col">Application</th>
<th scope="col">Remediation owner</th><th scope="col">Stage</th>
<th scope="col">Due date</th><th scope="col">Control</th></tr></thead>
<tbody>{rows}</tbody></table></section>
<section><h2>Current control coverage</h2>
<p><strong>{escape(control['id'])}</strong> · {verdict}</p>
<p>The demo control has {len(control['evidence_case_ids'])} configured evidence cases.
Other registry findings are shown as unmapped until they have an assessment workflow.</p></section>"""
