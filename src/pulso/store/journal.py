"""Local habit answers; unknown is represented by absence, never by false."""

import sqlite3
from typing import Any

ALCOHOL_UNIT = "standard drinks (10 g ethanol)"


def habits(conn: sqlite3.Connection, day: str) -> list[dict[str, Any]]:
    return [
        {
            "id": row[0],
            "name": row[1],
            "answer": None if row[2] is None else bool(row[2]),
            "amount": row[3],
            "unit": ALCOHOL_UNIT if row[1].casefold() == "alcohol" else row[4],
        }
        for row in conn.execute(
            "SELECT h.id, h.name, e.answer, e.amount, COALESCE(e.unit, h.unit)"
            " FROM journal_habits h LEFT JOIN journal_entries e"
            " ON e.habit_id=h.id AND e.date=? ORDER BY h.id",
            (day,),
        )
    ]


def add(conn: sqlite3.Connection, name: str) -> None:
    conn.execute("INSERT INTO journal_habits(name) VALUES (?)", (name,))


def answer(
    conn: sqlite3.Connection,
    day: str,
    habit: int,
    value: bool | None,
    amount: float | None = None,
    unit: str | None = None,
) -> None:
    if unit is not None:
        conn.execute("UPDATE journal_habits SET unit=? WHERE id=?", (unit, habit))
    if value is None:
        conn.execute("DELETE FROM journal_entries WHERE date=? AND habit_id=?", (day, habit))
    else:
        conn.execute(
            "INSERT INTO journal_entries(date, habit_id, answer, amount, unit)"
            " VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(date, habit_id) DO UPDATE SET answer=excluded.answer,"
            " amount=excluded.amount, unit=excluded.unit",
            (day, habit, int(value), amount, unit),
        )


def sleep_diary(conn: sqlite3.Connection, day: str) -> tuple[int | None, int | None]:
    """Explicit instants only; missing boundaries are never inferred."""
    row = conn.execute("SELECT bed_ts, rise_ts FROM sleep_diary WHERE date=?", (day,)).fetchone()
    return (row[0], row[1]) if row else (None, None)


def save_sleep_diary(
    conn: sqlite3.Connection, day: str, bed_ts: int | None, rise_ts: int | None
) -> None:
    if bed_ts is None and rise_ts is None:
        conn.execute("DELETE FROM sleep_diary WHERE date=?", (day,))
    else:
        conn.execute(
            "INSERT INTO sleep_diary(date, bed_ts, rise_ts) VALUES (?, ?, ?)"
            " ON CONFLICT(date) DO UPDATE SET bed_ts=excluded.bed_ts, rise_ts=excluded.rise_ts",
            (day, bed_ts, rise_ts),
        )
