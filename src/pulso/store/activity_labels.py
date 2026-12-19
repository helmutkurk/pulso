"""Local annotations keyed by stable detector interval identity."""

import sqlite3
from collections.abc import Iterable
from typing import Any


def labels(conn: sqlite3.Connection, day: str) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM activity_labels WHERE date = ? ORDER BY start_ts", (day,)
        )
    ]


def save(
    conn: sqlite3.Connection,
    day: str,
    session_id: str,
    start: int,
    end: int,
    sport: str | None,
    confirmed: bool,
    origin: str,
) -> None:
    conn.execute(
        "INSERT INTO activity_labels VALUES (?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(date, session_id) DO UPDATE SET start_ts=excluded.start_ts, "
        "end_ts=excluded.end_ts, sport=excluded.sport, confirmed=excluded.confirmed",
        (day, session_id, start, end, sport, int(confirmed), origin),
    )


def delete(conn: sqlite3.Connection, day: str, session_id: str) -> bool:
    return (
        conn.execute(
            "DELETE FROM activity_labels WHERE date=? AND session_id=?", (day, session_id)
        ).rowcount
        > 0
    )


def merge(
    detected: Iterable[tuple[int, int]], rows: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Visible sessions of one day: detections, saved labels, user sessions absorbing bouts.

    ``detected`` are absolute ``(start, end)`` seconds of automatic bouts; ``rows`` are saved
    labels. A label replaces the detection with the same identity. An automatic bout that
    overlaps a user session is absorbed (listed and loaded once); its confirmed sport label is
    inherited when the user session has none, so the label is never lost.
    """
    items: dict[str, dict[str, Any]] = {}
    for start, end in detected:
        identity = f"auto-{start}-{end}"
        items[identity] = dict(
            id=identity,
            start_ts=start,
            end_ts=end,
            sport=None,
            confirmed=False,
            origin="automatic",
        )
    for row in rows:
        items[row["session_id"]] = dict(
            id=row["session_id"],
            start_ts=row["start_ts"],
            end_ts=row["end_ts"],
            sport=row["sport"],
            confirmed=bool(row["confirmed"]),
            origin=row["origin"],
        )
    users = [dict(item) for item in items.values() if item["origin"] == "user"]
    kept = []
    for item in items.values():
        if item["origin"] == "user":
            continue
        host = next(
            (u for u in users if item["start_ts"] < u["end_ts"] and item["end_ts"] > u["start_ts"]),
            None,
        )
        if host is None:
            kept.append(item)
        elif item["sport"] and host["sport"] is None:
            host["sport"], host["confirmed"] = item["sport"], host["confirmed"] or item["confirmed"]
    return sorted([*users, *kept], key=lambda v: v["start_ts"])
