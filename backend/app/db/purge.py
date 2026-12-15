"""Delete institutions together with everything that depends on them.

Used by scripts/purge_tenants.py (clean a database down to the schools you keep)
and by the test suite (remove the schools a test run created).

The foreign keys are read from PostgreSQL, so new tables are covered without
changes here: rows referencing a deleted row are deleted first, deepest level
first. Tables that carry a school_id without a foreign key are cleaned up
afterwards as orphans.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ForeignKey:
    child: str
    child_columns: tuple[str, ...]
    parent: str
    parent_columns: tuple[str, ...]


_FK_SQL = """
SELECT
    child.relname AS child,
    parent.relname AS parent,
    array_agg(child_att.attname ORDER BY keys.n) AS child_columns,
    array_agg(parent_att.attname ORDER BY keys.n) AS parent_columns
FROM pg_constraint con
JOIN pg_class child ON child.oid = con.conrelid
JOIN pg_class parent ON parent.oid = con.confrelid
JOIN pg_namespace ns ON ns.oid = child.relnamespace
CROSS JOIN LATERAL unnest(con.conkey, con.confkey) WITH ORDINALITY AS keys(child_key, parent_key, n)
JOIN pg_attribute child_att ON child_att.attrelid = con.conrelid AND child_att.attnum = keys.child_key
JOIN pg_attribute parent_att ON parent_att.attrelid = con.confrelid AND parent_att.attnum = keys.parent_key
WHERE con.contype = 'f' AND ns.nspname = current_schema()
GROUP BY con.oid, child.relname, parent.relname
"""


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _columns(names: Iterable[str]) -> str:
    return ", ".join(_quote(name) for name in names)


async def _foreign_keys(conn: AsyncConnection) -> dict[str, list[ForeignKey]]:
    by_parent: dict[str, list[ForeignKey]] = defaultdict(list)
    for row in (await conn.execute(text(_FK_SQL))).mappings():
        by_parent[row["parent"]].append(
            ForeignKey(row["child"], tuple(row["child_columns"]), row["parent"], tuple(row["parent_columns"]))
        )
    return by_parent


async def _delete(
    conn: AsyncConnection,
    fks: dict[str, list[ForeignKey]],
    table: str,
    where: str,
    params: dict,
    path: tuple[str, ...],
    counts: dict[str, int],
) -> None:
    """Delete rows of `table` matching `where`, after the rows that reference them."""
    for fk in fks.get(table, []):
        if fk.child == table or fk.child in path:
            continue  # self-reference or cycle: removed by the same statement / already handled
        child_where = (
            f"({_columns(fk.child_columns)}) IN "
            f"(SELECT {_columns(fk.parent_columns)} FROM {_quote(table)} WHERE {where})"
        )
        await _delete(conn, fks, fk.child, child_where, params, path + (table,), counts)
    result = await conn.execute(text(f"DELETE FROM {_quote(table)} WHERE {where}"), params)
    if result.rowcount:
        counts[table] = counts.get(table, 0) + result.rowcount


async def _school_id_tables(conn: AsyncConnection) -> list[str]:
    rows = await conn.execute(text(
        "SELECT table_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND column_name = 'school_id' "
        "AND table_name IN (SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE')"
    ))
    return sorted({row[0] for row in rows})


async def purge_schools(conn: AsyncConnection, where: str, params: Optional[dict] = None) -> dict[str, int]:
    """Delete the schools matching `where` (SQL on table schools) and all their data.

    Runs inside the caller's transaction; returns rows deleted per table.
    Example: await purge_schools(conn, "id <> :keep", {"keep": 5})
    """
    params = dict(params or {})
    counts: dict[str, int] = {}
    fks = await _foreign_keys(conn)

    # Tenant users of those schools first: some of their rows reference the user
    # rather than the school (sessions, notifications, memberships...).
    await _delete(
        conn,
        fks,
        "users",
        f"user_type = 'TENANT' AND school_id IN (SELECT id FROM schools WHERE {where})",
        params,
        (),
        counts,
    )
    await _delete(conn, fks, "schools", where, params, (), counts)

    # Rows that name a school that no longer exists but have no foreign key to it.
    for table in await _school_id_tables(conn):
        if table == "schools":
            continue
        await _delete(
            conn,
            fks,
            table,
            "school_id IS NOT NULL AND school_id NOT IN (SELECT id FROM schools)",
            {},
            (),
            counts,
        )
    return counts


async def school_row_counts(conn: AsyncConnection, school_id: int) -> dict[str, int]:
    """Rows per table belonging to one school (used to prove a purge left it intact)."""
    result = {}
    for table in await _school_id_tables(conn):
        if table == "schools":
            continue
        result[table] = (
            await conn.execute(text(f"SELECT count(*) FROM {_quote(table)} WHERE school_id = :id"), {"id": school_id})
        ).scalar_one()
    result["schools"] = (await conn.execute(text("SELECT count(*) FROM schools WHERE id = :id"), {"id": school_id})).scalar_one()
    return result
