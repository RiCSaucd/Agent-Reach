#!/usr/bin/env python3
"""SQLite prospect store for Hermes lead-gen (upsert, dedupe, draft status).

Default DB: $LEADGEN_DB_PATH or ~/.hermes/leadgen/prospects.db
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VALID_STATUSES = frozenset(
    {
        "new",
        "drafted",
        "waiting_approval",
        "approved",
        "rejected",
        "sent",
        "failed",
        "skipped",
    }
)


def _default_db_path() -> Path:
    env = os.environ.get("LEADGEN_DB_PATH")
    if env:
        return Path(env).expanduser()
    home = os.environ.get("LEADGEN_HOME", str(Path.home() / ".hermes" / "leadgen"))
    return Path(home).expanduser() / "prospects.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS prospects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT,
            name TEXT,
            company TEXT,
            role TEXT,
            linkedin_url TEXT,
            twitter TEXT,
            source TEXT,
            fit_score INTEGER,
            notes TEXT,
            status TEXT NOT NULL DEFAULT 'new',
            draft_id TEXT,
            draft_subject TEXT,
            draft_body TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_prospects_email
            ON prospects(email) WHERE email IS NOT NULL AND email != '';
        CREATE UNIQUE INDEX IF NOT EXISTS idx_prospects_linkedin
            ON prospects(linkedin_url)
            WHERE linkedin_url IS NOT NULL AND linkedin_url != '';
        CREATE UNIQUE INDEX IF NOT EXISTS idx_prospects_twitter
            ON prospects(twitter) WHERE twitter IS NOT NULL AND twitter != '';
        CREATE UNIQUE INDEX IF NOT EXISTS idx_prospects_draft_id
            ON prospects(draft_id) WHERE draft_id IS NOT NULL AND draft_id != '';
        CREATE INDEX IF NOT EXISTS idx_prospects_status ON prospects(status);
        CREATE INDEX IF NOT EXISTS idx_prospects_updated ON prospects(updated_at);
        """
    )
    conn.commit()


def _normalize(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _find_duplicate(
    conn: sqlite3.Connection,
    email: str | None,
    linkedin_url: str | None,
    twitter: str | None,
) -> sqlite3.Row | None:
    if email:
        row = conn.execute(
            "SELECT * FROM prospects WHERE lower(email) = lower(?)", (email,)
        ).fetchone()
        if row:
            return row
    if linkedin_url:
        row = conn.execute(
            "SELECT * FROM prospects WHERE linkedin_url = ?", (linkedin_url,)
        ).fetchone()
        if row:
            return row
    if twitter:
        handle = twitter.lstrip("@")
        row = conn.execute(
            "SELECT * FROM prospects WHERE lower(replace(twitter, '@', '')) = lower(?)",
            (handle,),
        ).fetchone()
        if row:
            return row
    return None


def upsert_prospect(
    conn: sqlite3.Connection,
    *,
    email: str | None = None,
    name: str | None = None,
    company: str | None = None,
    role: str | None = None,
    linkedin_url: str | None = None,
    twitter: str | None = None,
    source: str | None = None,
    fit_score: int | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    email = _normalize(email)
    name = _normalize(name)
    company = _normalize(company)
    role = _normalize(role)
    linkedin_url = _normalize(linkedin_url)
    twitter = _normalize(twitter)
    source = _normalize(source)
    notes = _normalize(notes)

    if not any([email, linkedin_url, twitter]):
        raise ValueError("Need at least one of: email, linkedin_url, twitter")

    if fit_score is not None and not (1 <= fit_score <= 10):
        raise ValueError("fit_score must be between 1 and 10")

    existing = _find_duplicate(conn, email, linkedin_url, twitter)
    now = _utc_now()
    if existing:
        return {
            "result": "duplicate",
            "id": existing["id"],
            "status": existing["status"],
            "draft_id": existing["draft_id"],
        }

    cur = conn.execute(
        """
        INSERT INTO prospects (
            email, name, company, role, linkedin_url, twitter,
            source, fit_score, notes, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)
        """,
        (
            email,
            name,
            company,
            role,
            linkedin_url,
            twitter,
            source,
            fit_score,
            notes,
            now,
            now,
        ),
    )
    conn.commit()
    return {"result": "created", "id": cur.lastrowid, "status": "new", "draft_id": None}


def set_status(
    conn: sqlite3.Connection,
    *,
    prospect_id: int | None = None,
    draft_id: str | None = None,
    status: str,
    draft_subject: str | None = None,
    draft_body: str | None = None,
    new_draft_id: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    if status not in VALID_STATUSES:
        raise ValueError(f"status must be one of {sorted(VALID_STATUSES)}")
    if prospect_id is None and not draft_id:
        raise ValueError("Provide --id or --draft-id to select a prospect")

    if prospect_id is not None:
        row = conn.execute(
            "SELECT * FROM prospects WHERE id = ?", (prospect_id,)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM prospects WHERE draft_id = ?", (draft_id,)
        ).fetchone()
    if not row:
        raise LookupError("prospect not found")

    fields: list[str] = ["status = ?", "updated_at = ?"]
    values: list[Any] = [status, _utc_now()]
    if new_draft_id is not None or draft_id is not None:
        # Prefer explicit new draft id; else keep selector draft_id when setting
        did = _normalize(new_draft_id) if new_draft_id is not None else None
        if did:
            fields.append("draft_id = ?")
            values.append(did)
        elif status == "drafted" and draft_id and prospect_id is not None:
            fields.append("draft_id = ?")
            values.append(_normalize(draft_id))
    if draft_subject is not None:
        fields.append("draft_subject = ?")
        values.append(draft_subject)
    if draft_body is not None:
        fields.append("draft_body = ?")
        values.append(draft_body)
    if notes is not None:
        fields.append("notes = ?")
        values.append(notes)

    values.append(row["id"])
    conn.execute(
        f"UPDATE prospects SET {', '.join(fields)} WHERE id = ?", values
    )
    conn.commit()
    updated = conn.execute(
        "SELECT * FROM prospects WHERE id = ?", (row["id"],)
    ).fetchone()
    assert updated is not None
    return {
        "result": "updated",
        "id": updated["id"],
        "status": updated["status"],
        "draft_id": updated["draft_id"],
    }


def list_prospects(
    conn: sqlite3.Connection,
    *,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    if status:
        if status not in VALID_STATUSES:
            raise ValueError(f"status must be one of {sorted(VALID_STATUSES)}")
        rows = conn.execute(
            """
            SELECT * FROM prospects WHERE status = ?
            ORDER BY updated_at DESC LIMIT ?
            """,
            (status, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM prospects ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    by_status = {
        r["status"]: r["c"]
        for r in conn.execute(
            "SELECT status, COUNT(*) AS c FROM prospects GROUP BY status"
        )
    }
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    drafted_today = conn.execute(
        """
        SELECT COUNT(*) AS c FROM prospects
        WHERE draft_id IS NOT NULL
          AND substr(updated_at, 1, 10) = ?
          AND status IN ('drafted', 'waiting_approval', 'approved', 'sent', 'failed')
        """,
        (today,),
    ).fetchone()["c"]
    sent_today = conn.execute(
        """
        SELECT COUNT(*) AS c FROM prospects
        WHERE status = 'sent' AND substr(updated_at, 1, 10) = ?
        """,
        (today,),
    ).fetchone()["c"]
    total = conn.execute("SELECT COUNT(*) AS c FROM prospects").fetchone()["c"]
    return {
        "total": total,
        "by_status": by_status,
        "drafted_today": drafted_today,
        "sent_today": sent_today,
        "utc_date": today,
    }


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Hermes lead-gen prospect store")
    p.add_argument(
        "--db",
        default=str(_default_db_path()),
        help="SQLite path (default: LEADGEN_DB_PATH or ~/.hermes/leadgen/prospects.db)",
    )
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create DB schema")

    up = sub.add_parser("upsert", help="Insert prospect if not duplicate")
    up.add_argument("--email")
    up.add_argument("--name")
    up.add_argument("--company")
    up.add_argument("--role")
    up.add_argument("--linkedin-url")
    up.add_argument("--twitter")
    up.add_argument("--source")
    up.add_argument("--fit-score", type=int)
    up.add_argument("--notes")

    st = sub.add_parser("set-status", help="Update status / draft fields")
    st.add_argument("--id", type=int, dest="prospect_id")
    st.add_argument(
        "--draft-id",
        dest="draft_id",
        help="Select by draft_id, or set draft_id when used with --id and drafted",
    )
    st.add_argument("--status", required=True, choices=sorted(VALID_STATUSES))
    st.add_argument("--draft-subject")
    st.add_argument("--draft-body")
    st.add_argument(
        "--new-draft-id",
        help="Explicitly set/replace draft_id",
    )
    st.add_argument("--notes")

    ls = sub.add_parser("list", help="List prospects")
    ls.add_argument("--status", choices=sorted(VALID_STATUSES))
    ls.add_argument("--limit", type=int, default=50)

    sub.add_parser("stats", help="Pipeline counts")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_path = Path(args.db).expanduser()
    try:
        with connect(db_path) as conn:
            if args.command == "init":
                init_db(conn)
                _print_json({"result": "ok", "db": str(db_path)})
                return 0

            init_db(conn)

            if args.command == "upsert":
                payload = upsert_prospect(
                    conn,
                    email=args.email,
                    name=args.name,
                    company=args.company,
                    role=args.role,
                    linkedin_url=args.linkedin_url,
                    twitter=args.twitter,
                    source=args.source,
                    fit_score=args.fit_score,
                    notes=args.notes,
                )
                _print_json(payload)
                return 0

            if args.command == "set-status":
                # Allow: --id N --draft-id d_x --status drafted
                new_draft = args.new_draft_id
                select_draft = args.draft_id
                if args.prospect_id is not None and args.draft_id and not new_draft:
                    new_draft = args.draft_id
                    select_draft = None
                payload = set_status(
                    conn,
                    prospect_id=args.prospect_id,
                    draft_id=select_draft,
                    status=args.status,
                    draft_subject=args.draft_subject,
                    draft_body=args.draft_body,
                    new_draft_id=new_draft,
                    notes=args.notes,
                )
                _print_json(payload)
                return 0

            if args.command == "list":
                _print_json(
                    list_prospects(conn, status=args.status, limit=args.limit)
                )
                return 0

            if args.command == "stats":
                _print_json(stats(conn))
                return 0

            parser.error(f"unknown command {args.command}")
            return 2
    except (ValueError, LookupError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    except sqlite3.IntegrityError as exc:
        print(json.dumps({"error": f"integrity: {exc}"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
