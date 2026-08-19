"""Smoke tests for examples/hermes-leadgen/scripts/prospect_store.py"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

STORE = Path(__file__).resolve().parents[1] / "examples/hermes-leadgen/scripts/prospect_store.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("prospect_store", STORE)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_upsert_dedupe_and_stats(tmp_path):
    mod = _load_module()
    db = tmp_path / "prospects.db"
    conn = mod.connect(db)
    mod.init_db(conn)

    created = mod.upsert_prospect(
        conn,
        email="ada@acme.test",
        name="Ada",
        company="Acme",
        role="CEO",
        source="exa",
        fit_score=8,
    )
    assert created["result"] == "created"

    dup = mod.upsert_prospect(
        conn, email="ada@acme.test", name="Ada Lovelace", company="Acme"
    )
    assert dup["result"] == "duplicate"
    assert dup["id"] == created["id"]

    updated = mod.set_status(
        conn,
        prospect_id=created["id"],
        status="drafted",
        new_draft_id="d_test_1",
        draft_subject="Subj",
        draft_body="Body",
    )
    assert updated["status"] == "drafted"
    assert updated["draft_id"] == "d_test_1"

    s = mod.stats(conn)
    assert s["total"] == 1
    assert s["by_status"]["drafted"] == 1
    conn.close()


def test_cli_init_and_upsert(tmp_path):
    db = tmp_path / "cli.db"
    r = subprocess.run(
        [sys.executable, str(STORE), "--db", str(db), "init"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(r.stdout)["result"] == "ok"
    r2 = subprocess.run(
        [
            sys.executable,
            str(STORE),
            "--db",
            str(db),
            "upsert",
            "--twitter",
            "@ada",
            "--name",
            "Ada",
            "--fit-score",
            "7",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(r2.stdout)["result"] == "created"
