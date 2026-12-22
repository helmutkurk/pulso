"""Local research and event views. No diagnostic value feeds a health score."""

import json
import sqlite3
from typing import Any

from pulso.api.errors import ApiProblem

TRANSITIONS = {
    7: ("charging", True),
    8: ("charging", False),
    9: ("wear", True),
    10: ("wear", False),
    21: ("pack", True),
    22: ("pack", False),
    33: ("live", True),
    34: ("live", False),
}


def device_number(device: str) -> int:
    try:
        if not device.startswith("device-"):
            raise ValueError
        return int(device[7:])
    except ValueError as err:
        raise ApiProblem(422, "validation_error", "Use a local device-N identifier.") from err


def research(
    conn: sqlite3.Connection, device: str, packet_type: int | None, before: int | None, limit: int
) -> dict[str, Any]:
    if not 1 <= limit <= 200:
        raise ApiProblem(422, "validation_error", "limit must be 1-200.")
    rows = conn.execute(
        "SELECT r.*, d.decoder_version, d.kind, d.fields FROM raw_frames r"
        " JOIN frame_diagnostics d ON d.raw_frame_id = r.id WHERE r.device_id = ?"
        " AND (? IS NULL OR r.packet_type = ?) AND (? IS NULL OR r.id < ?)"
        " ORDER BY r.id DESC LIMIT ?",
        (device_number(device), packet_type, packet_type, before, before, limit + 1),
    ).fetchall()
    items = []
    for row in rows[:limit]:
        values = json.loads(row["fields"])
        # Identity-containing event/log payloads stay in the private DB, never in this API.
        if row["packet_type"] == 48 and values.get("event_number") == 109:
            values = {"event_number": 109, "reason": "Pack identity payload retained privately."}
        if row["packet_type"] == 50:
            values.pop("body", None)
            previous = conn.execute(
                "SELECT d.fields FROM frame_diagnostics d JOIN raw_frames r"
                " ON r.id = d.raw_frame_id WHERE r.device_id = ? AND r.channel IS ?"
                " AND r.id < ? AND r.packet_type IN (48,50) ORDER BY r.id DESC LIMIT 1",
                (device_number(device), row["channel"], row["id"]),
            ).fetchone()
            sequence = json.loads(previous[0]).get("sequence") if previous else None
            values["sequence_delta_mod256"] = (
                (values["sequence"] - sequence) % 256 if sequence is not None else None
            )
            values["continuity"] = (
                "Not joined: connection continuity unknown; delta is diagnostic only."
            )

        items.append(
            {
                "id": row["id"],
                "device_id": device,
                "packet_type": row["packet_type"],
                "record_time": row["unix"],
                "received_ms": row["recv_ms"],
                "channel": row["channel"],
                "decoder_version": row["decoder_version"],
                "kind": row["kind"],
                "quality": "research",
                "fields": {k: json.dumps(v, ensure_ascii=True) for k, v in values.items()},
            }
        )
    return {
        "items": items,
        "next_before": rows[limit - 1]["id"] if len(rows) > limit else None,
        "limitation": (
            "Unvalidated diagnostic annotations. Raw frames stay in the local database; "
            "no clinical interpretation."
        ),
    }


def timeline(conn: sqlite3.Connection, device: str) -> dict[str, Any]:
    """Replay in device receive order; never assert state across reconnects/time regressions."""
    states: dict[str, bool | None] = dict.fromkeys(("charging", "wear", "pack", "live"))
    items = []
    previous_time: int | None = None
    for row in conn.execute(
        "SELECT r.id, r.recv_ms, r.channel, r.unix, d.fields"
        " FROM raw_frames r JOIN frame_diagnostics d ON d.raw_frame_id = r.id"
        " WHERE r.device_id = ? AND r.packet_type = 48 ORDER BY r.recv_ms, r.id",
        (device_number(device),),
    ):
        values = json.loads(row["fields"])
        number = values["event_number"]
        issues = []
        timestamp = values["unix"]
        if values.get("truncated") or values.get("extra") != 0:
            issues.append("Truncated or ambiguous header; state not applied.")
        if timestamp is None or (previous_time is not None and timestamp < previous_time):
            states = dict.fromkeys(states)
            issues.append("Missing or out-of-order record time; continuity unknown.")
        gap = (
            timestamp is not None and previous_time is not None and timestamp - previous_time > 300
        )
        if gap:
            states = dict.fromkeys(states)
        if number in (11, 12, 15):
            states = dict.fromkeys(states)
            issues.append("Connection or boot boundary; previous states unknown.")
        if number in TRANSITIONS and not issues:
            field, value = TRANSITIONS[number]
            if states[field] == value:
                issues.append("Repeated transition; missing opposite event or replay possible.")
            states[field] = value
        if gap:
            issues.append("Record-time gap over 5 min; preceding states unknown.")
        previous_time = timestamp
        if number in (*TRANSITIONS, 14, 11, 12, 15):
            items.append(
                {
                    "id": row["id"],
                    "event_number": number,
                    "name": values["name"],
                    "record_time": timestamp,
                    "received_ms": row["recv_ms"],
                    "channel": row["channel"],
                    "quality": "uncertain" if issues else "annotation",
                    "reason": " ".join(issues)
                    or "Reference interpretation; owner validation pending.",
                    "states": dict(states),
                }
            )
    return {
        "device_id": device,
        "items": items[-200:],
        "states": states,
        "limitation": (
            "Historical transitions only; unknown before first event and across "
            "connection boundaries. Missing events cannot prove current state."
        ),
    }


def ledger(conn: sqlite3.Connection, device: str) -> dict[str, Any]:
    attempts = []
    for row in conn.execute(
        "SELECT * FROM sync_attempts WHERE device_id = ? ORDER BY id DESC LIMIT 100",
        (device_number(device),),
    ):
        item = dict(row)
        item.pop("device_id")
        item["boundaries"] = []
        for boundary in conn.execute(
            "SELECT * FROM sync_boundaries WHERE attempt_id = ? ORDER BY id", (row["id"],)
        ):
            entry = dict(boundary)
            entry.pop("attempt_id")
            entry["end_token"] = entry["end_token"].hex() if entry["end_token"] else None
            item["boundaries"].append(entry)
        attempts.append(item)
    return {"attempts": attempts}


def wrist(conn: sqlite3.Connection, device: str) -> dict[str, Any]:
    """Last retained wrist transition, never a claim about current wear."""
    number = device_number(device)
    if conn.execute("SELECT 1 FROM devices WHERE id = ?", (number,)).fetchone() is None:
        raise ApiProblem(404, "not_found", "No such device.")
    row = conn.execute(
        "SELECT event_number, unix FROM events WHERE device_id = ? "
        "AND event_number IN (9, 10) AND truncated = 0 AND unix >= 1420070400 "
        "AND unix <= CAST(strftime('%s', 'now') AS INTEGER) "
        "ORDER BY unix DESC, raw_frame_id DESC LIMIT 1",
        (number,),
    ).fetchone()
    return {
        "device_id": device,
        "state": None if row is None else "on" if row[0] == 9 else "off",
        "event_at": None if row is None else row[1],
        "as_of": "last_sync",
        "reason": "No retained wrist event." if row is None else None,
    }
