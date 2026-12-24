"""Owner-entered timed events. Intervals are ``[start, end)``; no end means an instant."""

import sqlite3
from typing import Any

COLUMNS = ("id", "kind", "habit_id", "start_ts", "end_ts", "note", "revision")
_SELECT = f"SELECT {', '.join(COLUMNS)} FROM day_events"
_ORDER = " ORDER BY start_ts, id"


def get(conn: sqlite3.Connection, identity: str) -> dict[str, Any] | None:
    row = conn.execute(f"{_SELECT} WHERE id=?", (identity,)).fetchone()
    return None if row is None else dict(zip(COLUMNS, row, strict=True))


def intersecting(conn: sqlite3.Connection, first: int, last: int) -> list[dict[str, Any]]:
    """Events touching ``[first, last)``, oldest first."""
    rows = conn.execute(
        f"{_SELECT} WHERE start_ts < ? AND"
        f" CASE WHEN end_ts IS NULL THEN start_ts >= ? ELSE end_ts > ? END{_ORDER}",
        (last, first, first),
    )
    return [dict(zip(COLUMNS, row, strict=True)) for row in rows]


def all_events(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(zip(COLUMNS, row, strict=True)) for row in conn.execute(_SELECT + _ORDER)]


def insert(conn: sqlite3.Connection, item: dict[str, Any]) -> None:
    conn.execute(
        f"INSERT INTO day_events ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))})",
        [item[column] for column in COLUMNS],
    )


def replace(conn: sqlite3.Connection, item: dict[str, Any]) -> bool:
    """Overwrite the row still at ``item['revision']`` and advance it by one."""
    fields = COLUMNS[1:-1]
    return (
        conn.execute(
            f"UPDATE day_events SET {', '.join(f'{f}=?' for f in fields)},"
            " revision=revision+1 WHERE id=? AND revision=?",
            [*(item[f] for f in fields), item["id"], item["revision"]],
        ).rowcount
        > 0
    )


def delete(conn: sqlite3.Connection, identity: str, revision: int) -> bool:
    return (
        conn.execute(
            "DELETE FROM day_events WHERE id=? AND revision=?", (identity, revision)
        ).rowcount
        > 0
    )
