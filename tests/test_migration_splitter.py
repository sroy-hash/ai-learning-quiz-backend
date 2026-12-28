"""Regression tests for the PostgreSQL-aware Alembic baseline migration splitter."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def _load_migration():
    path = (
        Path(__file__).resolve().parent.parent
        / "migrations"
        / "versions"
        / "0001_v2_single_org_schema.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0001_v2", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_split_pg_statements_preserves_dollar_quoted_blocks() -> None:
    mig = _load_migration()
    sql = """
    CREATE OR REPLACE FUNCTION f() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      NEW.updated_at = now();
      RETURN NEW;
    END $$;

    DO $body$
    DECLARE x text := 'a; b; ''c;''';
    BEGIN
      RAISE NOTICE '%', x;
    END $body$;
    """
    stmts = mig.split_pg_statements(sql)
    assert len(stmts) == 2
    assert stmts[0].startswith("CREATE OR REPLACE FUNCTION f()")
    assert "NEW.updated_at = now();" in stmts[0]
    assert stmts[1].startswith("DO $body$")
    assert "RAISE NOTICE '%', x;" in stmts[1]


def test_split_pg_statements_handles_comments_and_quotes() -> None:
    mig = _load_migration()
    sql = """
    -- comment with ; semicolon
    /* outer /* nested ; comment */ still comment; */
    CREATE TABLE "t;1" (a text DEFAULT 'x;y''z;w');
    SELECT 1;
    """
    stmts = mig.split_pg_statements(sql)
    assert len(stmts) == 2
    assert 'CREATE TABLE "t;1"' in stmts[0]
    assert "DEFAULT 'x;y''z;w'" in stmts[0]
    assert stmts[1] == "SELECT 1"


def test_baseline_schema_sql_splits_cleanly_without_org_tables() -> None:
    mig = _load_migration()
    stmts = mig.split_pg_statements(mig.SCHEMA_SQL)
    assert any(s.startswith("CREATE EXTENSION IF NOT EXISTS vector") for s in stmts)
    assert sum(1 for s in stmts if s.startswith("CREATE TABLE ")) == 25
    assert sum(1 for s in stmts if s.startswith("CREATE OR REPLACE FUNCTION ")) == 2
    assert sum(1 for s in stmts if s.startswith("DO $$")) == 2
    joined = "\n".join(stmts).lower()
    assert "org_id" not in joined
    assert "create table organizations" not in joined
    assert "create table memberships" not in joined
