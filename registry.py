"""Store local application and finding inventory in SQLite."""

import argparse
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
import re
import sqlite3

from finding_workflow import PROJECT, load_finding


DEFAULT_DB = PROJECT / "aegis_registry.sqlite3"
REMEDIATION_STAGES = {
    "planned": "Planned",
    "in_progress": "In progress",
    "ready_for_review": "Ready for review",
}


def validate_id(value):
    if not re.fullmatch(r"[A-Z][A-Z0-9-]{0,39}", value):
        raise ValueError("Use an ID of up to 40 uppercase letters, digits, and hyphens.")
    return value


class Registry:
    def __init__(self, path: Path = DEFAULT_DB):
        self.path = path
        with self.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, owner TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS findings (
                id TEXT PRIMARY KEY, application_id TEXT NOT NULL REFERENCES applications(id),
                title TEXT NOT NULL, owner TEXT NOT NULL, remediation TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('open', 'closed')),
                source TEXT NOT NULL CHECK (source IN ('demo', 'registry'))
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS remediation (
                finding_id TEXT PRIMARY KEY REFERENCES findings(id),
                owner TEXT NOT NULL, due_date TEXT, stage TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS remediation_events (
                id INTEGER PRIMARY KEY, finding_id TEXT NOT NULL REFERENCES findings(id),
                recorded_at TEXT NOT NULL, owner TEXT NOT NULL, due_date TEXT,
                stage TEXT NOT NULL, note TEXT NOT NULL
            )""")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.row_factory = sqlite3.Row
            with db:
                yield db
        finally:
            db.close()

    def import_demo(self):
        finding = load_finding()
        application = finding["assessment_scope"]["application"]
        with self.connection() as db:
            db.execute(
                "INSERT INTO applications VALUES (?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (application["id"], application["name"], application["owner"]),
            )
            db.execute(
                "INSERT INTO findings VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (finding["id"], application["id"], finding["control_objective"], finding["owner"],
                 finding["remediation"], "open", "demo"),
            )

    def add_application(self, application_id, name, owner):
        with self.connection() as db:
            db.execute("INSERT INTO applications VALUES (?, ?, ?)",
                       (validate_id(application_id), name, owner))

    def add_finding(self, finding_id, application_id, title, owner, remediation):
        with self.connection() as db:
            db.execute(
                "INSERT INTO findings VALUES (?, ?, ?, ?, ?, 'open', 'registry')",
                (validate_id(finding_id), validate_id(application_id), title, owner, remediation),
            )

    def applications(self):
        with self.connection() as db:
            return db.execute("SELECT * FROM applications ORDER BY id").fetchall()

    def findings(self, finding_id=None):
        sql = """SELECT findings.*, applications.name AS application_name FROM findings
                 JOIN applications ON applications.id = findings.application_id"""
        with self.connection() as db:
            if finding_id is not None:
                return db.execute(sql + " WHERE findings.id = ?", (finding_id,)).fetchall()
            return db.execute(sql + " ORDER BY findings.id").fetchall()

    def remediation_for(self, finding_id):
        with self.connection() as db:
            plan = db.execute("SELECT * FROM remediation WHERE finding_id = ?", (finding_id,)).fetchone()
            events = db.execute(
                "SELECT * FROM remediation_events WHERE finding_id = ? ORDER BY id DESC",
                (finding_id,),
            ).fetchall()
            return plan, events

    def risk_register(self):
        with self.connection() as db:
            return db.execute("""SELECT f.id, f.title, f.status, f.source,
                a.name AS application_name, COALESCE(r.owner, f.owner) AS owner,
                r.due_date, r.stage
                FROM findings f JOIN applications a ON a.id = f.application_id
                LEFT JOIN remediation r ON r.finding_id = f.id
                ORDER BY r.due_date IS NULL, r.due_date, f.id""").fetchall()

    def update_remediation(self, finding_id, owner, due_date, stage, note):
        owner, note = owner.strip(), note.strip()
        if not owner or len(owner) > 100 or len(note) > 1000:
            raise ValueError("Enter an owner of up to 100 characters and a note of up to 1000.")
        if stage not in REMEDIATION_STAGES:
            raise ValueError("Select a valid remediation stage.")
        if due_date:
            try:
                due_date = date.fromisoformat(due_date).isoformat()
            except ValueError as error:
                raise ValueError("Enter a due date in YYYY-MM-DD format.") from error
        with self.connection() as db:
            if not db.execute("SELECT 1 FROM findings WHERE id = ?", (finding_id,)).fetchone():
                raise ValueError("Finding not found.")
            db.execute("""INSERT INTO remediation VALUES (?, ?, ?, ?)
                ON CONFLICT(finding_id) DO UPDATE SET
                owner = excluded.owner, due_date = excluded.due_date, stage = excluded.stage""",
                (finding_id, owner, due_date or None, stage),
            )
            db.execute("INSERT INTO remediation_events VALUES (NULL, ?, ?, ?, ?, ?, ?)",
                       (finding_id, datetime.now(timezone.utc).isoformat(),
                        owner, due_date or None, stage, note))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    application = commands.add_parser("add-application")
    application.add_argument("id")
    application.add_argument("name")
    application.add_argument("owner")
    finding = commands.add_parser("add-finding")
    for field in ("id", "application_id", "title", "owner", "remediation"):
        finding.add_argument(field)
    args = parser.parse_args()
    try:
        registry = Registry(args.db)
        registry.import_demo()
        if args.command == "add-application":
            registry.add_application(args.id, args.name, args.owner)
        elif args.command == "add-finding":
            registry.add_finding(args.id, args.application_id, args.title, args.owner, args.remediation)
    except (sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Registry update failed: {error}\n")
    print(f"Registry ready: {args.db}")


if __name__ == "__main__":
    main()
