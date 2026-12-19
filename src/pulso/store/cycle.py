"""Explicit local cycle-day entries, independent of sensor observations."""

import sqlite3


def entries(conn: sqlite3.Connection, first: str, last: str) -> dict[str, int]:
    return dict(
        conn.execute(
            "SELECT date, cycle_day FROM cycle_entries WHERE date BETWEEN ? AND ?",
            (first, last),
        )
    )


def save(conn: sqlite3.Connection, day: str, cycle_day: int) -> None:
    conn.execute(
        "INSERT INTO cycle_entries(date, cycle_day) VALUES (?, ?)"
        " ON CONFLICT(date) DO UPDATE SET cycle_day=excluded.cycle_day",
        (day, cycle_day),
    )


def delete(conn: sqlite3.Connection, day: str) -> bool:
    return conn.execute("DELETE FROM cycle_entries WHERE date=?", (day,)).rowcount > 0
