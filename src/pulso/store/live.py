"""Durable live notifications and conservative run continuity (science.md §1.4)."""

import sqlite3
from collections.abc import Callable
from uuid import uuid4

from pulso.protocol.heart_rate import HeartRateMeasurement, parse_heart_rate


class LiveRecorder:
    """One connection session. Each call commits raw and decoded data atomically."""

    def __init__(self, conn: sqlite3.Connection, device_id: int) -> None:
        self.conn = conn
        self.device_id = device_id
        self.session = uuid4().hex
        self.ordinal = 0
        self.run_id: int | None = None
        self.anchor = 0.0
        self.anchor_utc = 0.0
        self.last_mono = 0.0
        self.last_utc = 0.0
        self.total = 0.0
        self.low = 0.0
        self.high = 0.0

    def break_run(self, reason: str) -> None:
        if self.run_id is not None:
            self.conn.execute("UPDATE live_runs SET end_reason=? WHERE id=?", (reason, self.run_id))
        self.run_id = None

    def _advance(
        self, m: HeartRateMeasurement, utc: float, mono: float, ordinal: int
    ) -> tuple[str | None, bool]:
        reason = None
        if ordinal != self.ordinal + 1:
            reason = "notification_sequence_gap"
        elif not m.rr_ms or 0 in m.rr_ms:
            reason = "rr_missing_or_zero"
        elif m.contact is False:
            reason = "contact_lost"
        elif self.run_id is not None:
            delta = mono - self.last_mono
            residual = mono - self.anchor - self.total - sum(m.rr_ms) / 1000
            if not 0 < delta <= 5:
                reason = "notification_gap"
            elif abs(utc - self.last_utc - delta) > 0.25:
                reason = "clock_jump"
            elif abs(residual) > 2.25 or max(self.high, residual) - min(self.low, residual) > 2.25:
                reason = "rr_clock_drift"
            else:
                self.low, self.high = min(self.low, residual), max(self.high, residual)
        if reason:
            self.break_run(reason)
        usable = bool(m.rr_ms) and 0 not in m.rr_ms and m.contact is not False
        if self.run_id is None and usable:
            self.run_id = self.conn.execute(
                "INSERT INTO live_runs(device_id,anchor_utc) VALUES (?,?)", (self.device_id, utc)
            ).lastrowid
            self.anchor, self.anchor_utc = mono, utc
            self.total = self.low = self.high = 0.0
            return reason, False
        return reason, usable

    def record(
        self,
        raw: bytes,
        utc: float,
        mono: float,
        ordinal: int,
        parse: Callable[[bytes], HeartRateMeasurement] = parse_heart_rate,
    ) -> None:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            try:
                m = parse(raw)
            except ValueError:
                m = None
            reason: str | None
            if m is None:
                reason, include = "malformed_notification", False
                self.break_run(reason)
            else:
                reason, include = self._advance(m, utc, mono, ordinal)
            notification_id = self.conn.execute(
                "INSERT INTO live_notifications"
                "(device_id,session,ordinal,utc,monotonic,hr,raw,reason) VALUES (?,?,?,?,?,?,?,?)",
                (
                    self.device_id,
                    self.session,
                    ordinal,
                    utc,
                    mono,
                    (m.hr or None) if m else None,
                    raw,
                    reason,
                ),
            ).lastrowid
            for idx, word in enumerate(m.rr_ms if m else ()):
                if include:
                    self.total += word / 1000
                self.conn.execute(
                    "INSERT INTO live_rr(notification_id,idx,run_id,raw_ticks,beat_end)"
                    " VALUES (?,?,?,?,?)",
                    (
                        notification_id,
                        idx,
                        self.run_id if include else None,
                        word,
                        self.anchor_utc + self.total if include else None,
                    ),
                )
            if self.run_id is not None:
                elapsed = mono - self.anchor
                self.conn.execute(
                    "UPDATE live_runs SET elapsed_s=?,rr_s=?,passed=? WHERE id=?",
                    (elapsed, self.total, int(elapsed >= 300 and self.total >= 300), self.run_id),
                )
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            self.run_id = None
            raise
        self.ordinal, self.last_mono, self.last_utc = ordinal, mono, utc
