"""The longitudinal health record; unknown values stay null."""

import sqlite3
from typing import Any

COLUMNS = (
    "id",
    "kind",
    "name",
    "source",
    "information_date",
    "verification",
    "event_date",
    "end_date",
    "note",
    "vaccine_status",
    "next_dose_date",
    "place",
    "cost_minor",
    "refund_minor",
    "currency",
    "result",
    "dosage",
    "reaction",
    "visit_ts",
    "resolved",
    "revision",
)
_SELECT = f"SELECT {', '.join(COLUMNS)} FROM health_records"
_NEWEST = " ORDER BY COALESCE(event_date, information_date) DESC, id"


def _item(row: sqlite3.Row | tuple[Any, ...]) -> dict[str, Any]:
    item = dict(zip(COLUMNS, row, strict=True))
    if item["resolved"] is not None:
        item["resolved"] = bool(item["resolved"])
    return item


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any] | None:
    row = conn.execute(f"{_SELECT} WHERE id=?", (identity,)).fetchone()
    return None if row is None else _item(row)


def page(
    conn: sqlite3.Connection, kind: str | None, limit: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    where, args = ("", ()) if kind is None else (" WHERE kind=?", (kind,))
    total = conn.execute(f"SELECT COUNT(*) FROM health_records{where}", args).fetchone()[0]
    rows = conn.execute(f"{_SELECT}{where}{_NEWEST} LIMIT ? OFFSET ?", (*args, limit, offset))
    return [_item(row) for row in rows], total


def all_records(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [_item(row) for row in conn.execute(f"{_SELECT} ORDER BY id")]


def pending_vaccines(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) FROM health_records WHERE vaccine_status='pending'")
    return int(row.fetchone()[0])


def next_visits(conn: sqlite3.Connection, now: int, limit: int) -> list[dict[str, Any]]:
    rows = conn.execute(
        f"{_SELECT} WHERE visit_ts >= ? ORDER BY visit_ts, id LIMIT ?", (now, limit)
    )
    return [_item(row) for row in rows]


def insert(conn: sqlite3.Connection, item: dict[str, Any]) -> None:
    conn.execute(
        f"INSERT INTO health_records ({', '.join(COLUMNS)})"
        f" VALUES ({', '.join('?' * len(COLUMNS))})",
        [item[column] for column in COLUMNS],
    )


def replace(conn: sqlite3.Connection, item: dict[str, Any]) -> bool:
    """Overwrite the row still at ``item['revision']`` and advance it by one."""
    fields = COLUMNS[1:-1]
    return (
        conn.execute(
            f"UPDATE health_records SET {', '.join(f'{f}=?' for f in fields)},"
            " revision=revision+1 WHERE id=? AND revision=?",
            [*(item[f] for f in fields), item["id"], item["revision"]],
        ).rowcount
        > 0
    )


def delete(conn: sqlite3.Connection, identity: str, revision: int) -> bool:
    return (
        conn.execute(
            "DELETE FROM health_records WHERE id=? AND revision=?", (identity, revision)
        ).rowcount
        > 0
    )
