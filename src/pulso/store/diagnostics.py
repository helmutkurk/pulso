"""Lossless, frame-linked research decoding; never a production metric source."""

import json
import sqlite3
from dataclasses import asdict
from typing import Any

from pulso.protocol import Frame, decode
from pulso.protocol.records import (
    CommandResponse,
    ConsoleLog,
    Event,
    HistoricalV18,
    HistoricalV26,
    OpaqueRecord,
    decode_battery_event,
    decode_event,
)

DECODER_VERSION = "completeness_v2"


def _json_default(value: object) -> str:
    if isinstance(value, bytes):
        return value.hex()
    raise TypeError(type(value).__name__)


def fields(frame: Frame) -> tuple[str, dict[str, Any]]:
    """Keep unknown bytes in the linked raw frame, finite decoded values in JSON."""
    rec = decode(frame)
    values = asdict(rec)
    kind = type(rec).__name__
    if isinstance(rec, HistoricalV18):
        values.update(
            motion_raw=int.from_bytes(frame.raw[41:45], "little"),
            gravity_raw=[int.from_bytes(frame.raw[i : i + 4], "little") for i in (45, 49, 53)],
            band_annotation=("WAKE", "STILL", "SLEEP", "UP")[rec.band_state],
            activity_annotation={1: "walk candidate", 2: "run candidate"}.get(
                rec.activity_class, "unclassified"
            ),
            steps=None,
            limitation=(
                "Raw counter increments are not validated physical steps; band states "
                "are not PSG stages. Skin temperature is the sensor reading in °C, not "
                "core temperature; F82 is SpO2 percent only for 70-100 inside the strap's "
                "sleep windows (status codes otherwise)."
            ),
        )
    elif isinstance(rec, HistoricalV26):
        values.update(
            motion_raw=int.from_bytes(frame.raw[75:79], "little"),
            limitation=(
                "Unknown wavelength and sample rate; no sample timestamps or optical metric."
            ),
        )
    elif isinstance(rec, Event):
        battery = decode_battery_event(rec)
        if battery is not None:
            values["battery"] = asdict(battery)
            values["battery_tenths_raw"] = int.from_bytes(rec.body[1:5], "little")
        if rec.event_number == 29 and not rec.truncated and len(rec.body) >= 11:
            values["pages"] = int.from_bytes(rec.body[:4], "little")
            values["fraction_raw"] = int.from_bytes(rec.body[4:6], "little")
            charge = int.from_bytes(rec.body[6:8], "little")
            values["charge_tenths_raw"] = charge
            values["charge_candidate_pct"] = charge / 10 if charge <= 1000 else None
            values["flags_raw"] = list(rec.body[8:11])
    elif isinstance(rec, OpaqueRecord) and rec.packet_type == 54:
        candidate = decode_event(rec.inner)
        kind = "InferredType54"
        values = {
            "subtype": candidate.event_number,
            "extra": candidate.extra,
            "declared_len": candidate.declared_len,
            "body": candidate.body,
            "truncated": candidate.truncated,
            "limitation": (
                "Inferred diagnostic envelope only; no established timestamp or event semantics."
            ),
        }
    elif isinstance(rec, CommandResponse):
        # Never copy hello identity regions into the decoded projection.
        values = {
            "sequence": rec.sequence,
            "command": rec.command,
            "origin_sequence": rec.origin_sequence,
            "result": rec.result,
            "result_name": rec.result_name,
            "battery_pct": None,
            "firmware": None,
            "clock": None,
            "reason": "Unsupported result or response layout.",
        }
        b = rec.body
        if rec.result == 1:
            if rec.command == 145 and len(b) in (107, 111) and b[0] in (1, 3):
                raw = int.from_bytes(b[1:5], "little")
                values.update(
                    battery_tenths_raw=raw,
                    battery_pct=raw / 10 if raw <= 1000 else None,
                    clock=int.from_bytes(b[6:10], "little"),
                    fraction_raw=int.from_bytes(b[10:14], "little"),
                    firmware=".".join(
                        str(v) for v in (*b[91:94], int.from_bytes(b[94:98], "little"))
                    ),
                    reason=None,
                )
            elif rec.command == 26 and 4 <= len(b) <= 7 and not any(b[4:]):
                raw = int.from_bytes(b[:4], "little")
                values.update(battery_raw=raw, battery_pct=raw if raw <= 100 else None, reason=None)
            elif rec.command == 147 and len(b) >= 7 and b[0] == 1:
                values.update(
                    clock=int.from_bytes(b[1:5], "little"),
                    fraction_raw=int.from_bytes(b[5:7], "little"),
                    reason=None,
                )
            elif rec.command == 11 and len(b) >= 6:
                values.update(
                    clock=int.from_bytes(b[:4], "little"),
                    fraction_raw=int.from_bytes(b[4:6], "little"),
                    reason=None,
                )
            elif rec.command == 34:
                values.update(body=b, reason=None)
    elif isinstance(rec, ConsoleLog):
        values["declared_len"] = (
            int.from_bytes(frame.inner[10:12], "little") if len(frame.inner) >= 12 else None
        )
        values["truncated"] = values["declared_len"] is None or values["declared_len"] > len(
            rec.body
        )
    return kind, values


def store(conn: sqlite3.Connection, raw_id: int, frame: Frame) -> None:
    kind, values = fields(frame)
    conn.execute(
        "INSERT OR IGNORE INTO frame_diagnostics(raw_frame_id, decoder_version, kind, "
        "fields) VALUES (?, ?, ?, ?)",
        (raw_id, DECODER_VERSION, kind, json.dumps(values, default=_json_default, allow_nan=False)),
    )


def rebuild(conn: sqlite3.Connection) -> None:
    from pulso.protocol import FrameError, parse_frame

    for row in conn.execute("SELECT id, hex FROM raw_frames ORDER BY id"):
        try:
            frame = parse_frame(bytes.fromhex(row[1]))
        except (ValueError, FrameError):
            continue
        store(conn, row[0], frame)
