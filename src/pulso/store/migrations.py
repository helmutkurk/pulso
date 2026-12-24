"""Versioned schema migrations, applied in order and tracked by PRAGMA user_version."""

MIGRATIONS: tuple[str, ...] = (
    # 1: ingestion core
    """
    CREATE TABLE devices (
        id INTEGER PRIMARY KEY,
        label TEXT NOT NULL UNIQUE,
        created_at INTEGER NOT NULL DEFAULT (unixepoch())
    );
    CREATE TABLE raw_frames (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        recv_ms INTEGER NOT NULL,
        channel TEXT,
        packet_type INTEGER NOT NULL,
        unix INTEGER,
        hex TEXT NOT NULL,
        UNIQUE (device_id, hex)
    );
    CREATE INDEX idx_raw_frames_type ON raw_frames(device_id, packet_type);
    CREATE TABLE sync_state (
        device_id INTEGER PRIMARY KEY REFERENCES devices(id),
        end_data BLOB,
        trim_cursor INTEGER,
        last_unix INTEGER,
        committed_at INTEGER,
        acked_at INTEGER
    );
    """,
    # 2: decoded tables
    """
    CREATE TABLE hr_1hz (
        device_id INTEGER NOT NULL REFERENCES devices(id),
        unix INTEGER NOT NULL,
        hr INTEGER NOT NULL,
        hr_alt INTEGER,
        PRIMARY KEY (device_id, unix)
    ) WITHOUT ROWID;
    CREATE TABLE rr (
        device_id INTEGER NOT NULL REFERENCES devices(id),
        unix INTEGER NOT NULL,
        idx INTEGER NOT NULL,
        raw_ticks INTEGER NOT NULL,
        rr_ms REAL NOT NULL,
        PRIMARY KEY (device_id, unix, idx)
    ) WITHOUT ROWID;
    CREATE TABLE motion_1hz (
        device_id INTEGER NOT NULL REFERENCES devices(id),
        unix INTEGER NOT NULL,
        motion REAL,
        gx REAL, gy REAL, gz REAL,
        steps_counter INTEGER,
        activity_class INTEGER,
        band_state INTEGER,
        skin_temp_c REAL,
        PRIMARY KEY (device_id, unix)
    ) WITHOUT ROWID;
    CREATE TABLE ppg (
        device_id INTEGER NOT NULL REFERENCES devices(id),
        unix INTEGER NOT NULL,
        record_index INTEGER NOT NULL,
        segment INTEGER NOT NULL,
        base_raw INTEGER NOT NULL,
        samples TEXT NOT NULL,
        first_clipped INTEGER,
        PRIMARY KEY (device_id, unix, record_index)
    ) WITHOUT ROWID;
    CREATE TABLE events (
        raw_frame_id INTEGER PRIMARY KEY REFERENCES raw_frames(id),
        device_id INTEGER NOT NULL REFERENCES devices(id),
        unix INTEGER,
        event_number INTEGER,
        name TEXT,
        body BLOB NOT NULL,
        truncated INTEGER NOT NULL
    );
    CREATE INDEX idx_events_time ON events(device_id, unix);
    """,
    # 3: analytics outputs
    """
    CREATE TABLE profile (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        birth_date TEXT,
        sex TEXT,
        height_cm REAL,
        weight_kg REAL,
        hrmax_override INTEGER,
        hrrest_override INTEGER,
        hrmax_formula TEXT NOT NULL DEFAULT 'tanaka',
        sleep_target_min INTEGER NOT NULL DEFAULT 480,
        timezone TEXT NOT NULL DEFAULT 'UTC',
        units TEXT NOT NULL DEFAULT 'metric',
        theme TEXT NOT NULL DEFAULT 'system',
        updated_at INTEGER
    );
    INSERT INTO profile (id) VALUES (1);
    CREATE TABLE metric_runs (
        id INTEGER PRIMARY KEY,
        method_version TEXT NOT NULL,
        started_at INTEGER NOT NULL,
        finished_at INTEGER,
        status TEXT NOT NULL,
        details TEXT
    );
    CREATE TABLE daily_metrics (
        date TEXT NOT NULL,
        family TEXT NOT NULL,
        metrics TEXT NOT NULL CHECK (json_valid(metrics)),
        quality TEXT NOT NULL CHECK (json_valid(quality)),
        run_id INTEGER REFERENCES metric_runs(id),
        computed_at INTEGER NOT NULL,
        PRIMARY KEY (date, family)
    ) WITHOUT ROWID;
    """,
    # 4: independent live provenance and receive-time continuity diagnostics
    """
    ALTER TABLE rr ADD COLUMN provenance TEXT NOT NULL DEFAULT 'history'
        CHECK (provenance = 'history');
    CREATE TABLE live_runs (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
        anchor_utc REAL NOT NULL,
        elapsed_s REAL NOT NULL DEFAULT 0,
        rr_s REAL NOT NULL DEFAULT 0,
        passed INTEGER NOT NULL DEFAULT 0,
        end_reason TEXT
    );
    CREATE TABLE live_notifications (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
        session TEXT NOT NULL,
        ordinal INTEGER NOT NULL,
        utc REAL NOT NULL,
        monotonic REAL NOT NULL,
        hr INTEGER,
        raw BLOB NOT NULL,
        reason TEXT,
        provenance TEXT NOT NULL DEFAULT 'live' CHECK (provenance = 'live'),
        UNIQUE(session, ordinal)
    );
    CREATE INDEX idx_live_time ON live_notifications(utc);
    CREATE TABLE live_rr (
        notification_id INTEGER NOT NULL REFERENCES live_notifications(id) ON DELETE CASCADE,
        idx INTEGER NOT NULL,
        run_id INTEGER REFERENCES live_runs(id) ON DELETE CASCADE,
        raw_ticks INTEGER NOT NULL,
        beat_end REAL,
        provenance TEXT NOT NULL DEFAULT 'live' CHECK (provenance = 'live'),
        PRIMARY KEY(notification_id, idx)
    );
    CREATE INDEX idx_live_rr_run ON live_rr(run_id);
    """,
    # 5: lossless unsigned thermal candidate, including unavailable words
    """
    ALTER TABLE motion_1hz ADD COLUMN skin_temp_raw INTEGER
        CHECK (skin_temp_raw BETWEEN 0 AND 65535);
    """,
    # 6: stable local activity annotations (never overwrite detected evidence)
    """
    CREATE TABLE activity_labels (
        date TEXT NOT NULL,
        session_id TEXT NOT NULL,
        start_ts INTEGER NOT NULL,
        end_ts INTEGER NOT NULL CHECK (end_ts > start_ts),
        sport TEXT CHECK (sport IS NULL OR length(sport) BETWEEN 1 AND 80),
        confirmed INTEGER NOT NULL CHECK (confirmed IN (0, 1)),
        origin TEXT NOT NULL CHECK (origin IN ('automatic', 'user')),
        PRIMARY KEY (date, session_id)
    ) WITHOUT ROWID;
    """,
    # 7: frame-linked, versioned diagnostics and actual sync attempt ledger
    """
    CREATE TABLE frame_diagnostics (
        raw_frame_id INTEGER PRIMARY KEY REFERENCES raw_frames(id),
        decoder_version TEXT NOT NULL,
        kind TEXT NOT NULL,
        fields TEXT NOT NULL CHECK (json_valid(fields))
    );
    CREATE TABLE sync_attempts (
        id INTEGER PRIMARY KEY,
        device_id INTEGER NOT NULL REFERENCES devices(id),
        started_ms INTEGER NOT NULL,
        finished_ms INTEGER,
        outcome TEXT NOT NULL DEFAULT 'running',
        integrity_errors INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE sync_boundaries (
        id INTEGER PRIMARY KEY,
        attempt_id INTEGER NOT NULL REFERENCES sync_attempts(id),
        received INTEGER NOT NULL,
        expected_word INTEGER,
        end_token BLOB,
        reject_reason TEXT,
        committed_ms INTEGER NOT NULL,
        acked_ms INTEGER
    );
    """,
    # 8: explicit daily journal answers, independent of sensor history
    """
    CREATE TABLE journal_habits (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (length(name) BETWEEN 1 AND 80)
    );
    CREATE TABLE journal_entries (
        date TEXT NOT NULL,
        habit_id INTEGER NOT NULL REFERENCES journal_habits(id) ON DELETE CASCADE,
        answer INTEGER NOT NULL CHECK (answer IN (0, 1)),
        PRIMARY KEY (date, habit_id)
    ) WITHOUT ROWID;
    """,
    # 9: WHOOP 5.0 history R-R words are milliseconds (raw words kept); F82 per second.
    # db.migrate backfills spo2_raw and rebuilds the v18 diagnostics from retained frames.
    """
    UPDATE rr SET rr_ms = raw_ticks WHERE provenance = 'history';
    ALTER TABLE motion_1hz ADD COLUMN spo2_raw INTEGER CHECK (spo2_raw BETWEEN 0 AND 255);
    DELETE FROM frame_diagnostics WHERE kind = 'HistoricalV18';
    """,
    # 10: explicit cycle days; no derived phase or fertility fields
    """
    CREATE TABLE cycle_entries (
        date TEXT PRIMARY KEY,
        cycle_day INTEGER NOT NULL CHECK (cycle_day BETWEEN 1 AND 366)
    ) WITHOUT ROWID;
    """,
    # 11: owner-entered sleep boundaries, assigned to the local rise date
    """
    CREATE TABLE sleep_diary (
        date TEXT PRIMARY KEY,
        bed_ts INTEGER,
        rise_ts INTEGER,
        CHECK (bed_ts IS NULL OR rise_ts IS NULL OR
               (rise_ts > bed_ts AND rise_ts - bed_ts <= 72000))
    ) WITHOUT ROWID;
    """,
    # 12: per-UTC-day HR coverage kept by trigger (sync status reads 30 rows, never scans
    # hr_1hz) and the index that serves the newest-diagnostics lookup.
    """
    CREATE TABLE hr_coverage_daily (
        device_id INTEGER NOT NULL REFERENCES devices(id),
        day INTEGER NOT NULL,
        seconds INTEGER NOT NULL,
        PRIMARY KEY (device_id, day)
    ) WITHOUT ROWID;
    INSERT INTO hr_coverage_daily (device_id, day, seconds)
        SELECT device_id, unix / 86400, COUNT(*) FROM hr_1hz GROUP BY device_id, unix / 86400;
    CREATE TRIGGER hr_coverage_insert AFTER INSERT ON hr_1hz BEGIN
        INSERT INTO hr_coverage_daily (device_id, day, seconds)
        VALUES (NEW.device_id, NEW.unix / 86400, 1)
        ON CONFLICT (device_id, day) DO UPDATE SET seconds = seconds + 1;
    END;
    CREATE INDEX idx_raw_frames_recv ON raw_frames(device_id, recv_ms);
    """,
    # 13: strap alarms. The strap holds one alarm time and cannot be read back, so Pulso keeps
    # the schedule (alarms) and its own record of what it armed (alarm_strap, single row).
    """
    CREATE TABLE alarms (
        id INTEGER PRIMARY KEY,
        label TEXT NOT NULL DEFAULT '',
        time TEXT NOT NULL,
        days INTEGER NOT NULL DEFAULT 0,
        once_date TEXT,
        enabled INTEGER NOT NULL DEFAULT 1,
        duration_s INTEGER NOT NULL DEFAULT 30,
        last_armed_epoch INTEGER,
        last_result TEXT,
        created_at INTEGER NOT NULL DEFAULT (unixepoch()),
        CHECK ((days = 0) = (once_date IS NOT NULL))
    );
    CREATE TABLE alarm_strap (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        armed_alarm_id INTEGER,
        armed_epoch INTEGER,
        armed_duration_s INTEGER,
        armed_at INTEGER,
        attempt_epoch INTEGER,
        attempt_duration_s INTEGER,
        attempt_at INTEGER,
        attempt_result TEXT,
        attempt_detail TEXT
    );
    INSERT INTO alarm_strap (id) VALUES (1);
    """,
    # 14: optional quantities, with a habit default and an entry unit snapshot.
    """
    ALTER TABLE journal_habits ADD COLUMN unit TEXT;
    ALTER TABLE journal_entries ADD COLUMN amount REAL CHECK (amount >= 0);
    ALTER TABLE journal_entries ADD COLUMN unit TEXT;
    """,
    # 15: local snooze policy and an explicit one-shot override; still one strap slot.
    """
    ALTER TABLE alarms ADD COLUMN snooze_minutes INTEGER NOT NULL DEFAULT 9
        CHECK (snooze_minutes BETWEEN 1 AND 60);
    ALTER TABLE alarms ADD COLUMN snooze_repeats INTEGER NOT NULL DEFAULT 0
        CHECK (snooze_repeats BETWEEN 0 AND 5);
    ALTER TABLE alarms ADD COLUMN snoozed_until INTEGER;
    """,
    # 16: owner-reported naps, separate from sensor estimates and derived metrics.
    """
    CREATE TABLE manual_naps (
        date TEXT NOT NULL,
        start_ts INTEGER NOT NULL,
        end_ts INTEGER NOT NULL CHECK (end_ts > start_ts),
        PRIMARY KEY (date, start_ts)
    ) WITHOUT ROWID;
    """,
    # 17: owner-entered day events and the longitudinal health record; no existing data moves.
    """
    CREATE TABLE day_events (
        id TEXT NOT NULL PRIMARY KEY,
        kind TEXT NOT NULL CHECK (kind IN ('sleep', 'sex', 'car', 'company', 'habit')),
        habit_id INTEGER REFERENCES journal_habits(id),
        start_ts INTEGER NOT NULL,
        end_ts INTEGER CHECK (end_ts > start_ts),
        note TEXT CHECK (length(note) <= 2000),
        revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
        CHECK ((kind = 'habit') = (habit_id IS NOT NULL))
    );
    CREATE INDEX idx_day_events_start ON day_events(start_ts);
    CREATE INDEX idx_day_events_end ON day_events(end_ts);
    CREATE INDEX idx_day_events_kind ON day_events(kind, start_ts);
    CREATE TABLE health_records (
        id TEXT NOT NULL PRIMARY KEY,
        kind TEXT NOT NULL CHECK (kind IN ('vaccine', 'condition', 'exposure', 'test',
            'medication', 'allergy', 'visit', 'question')),
        name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
        source TEXT NOT NULL CHECK (length(source) BETWEEN 1 AND 200),
        information_date TEXT NOT NULL CHECK (date(information_date) IS information_date),
        verification TEXT NOT NULL
            CHECK (verification IN ('documented', 'self_reported', 'unverified')),
        event_date TEXT CHECK (date(event_date) IS event_date),
        end_date TEXT CHECK (date(end_date) IS end_date),
        note TEXT CHECK (length(note) <= 4000),
        vaccine_status TEXT CHECK (vaccine_status IN ('given', 'pending', 'unknown')),
        next_dose_date TEXT CHECK (date(next_dose_date) IS next_dose_date),
        place TEXT,
        cost_minor INTEGER CHECK (cost_minor >= 0),
        refund_minor INTEGER CHECK (refund_minor >= 0),
        currency TEXT CHECK (currency GLOB '[A-Z][A-Z][A-Z]'),
        result TEXT,
        dosage TEXT,
        reaction TEXT,
        visit_ts INTEGER,
        resolved INTEGER CHECK (resolved IN (0, 1)),
        revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
        CHECK ((kind = 'vaccine') = (vaccine_status IS NOT NULL)),
        CHECK (end_date >= event_date),
        CHECK ((cost_minor IS NULL AND refund_minor IS NULL) OR currency IS NOT NULL),
        CHECK (kind = 'vaccine' OR next_dose_date IS NULL),
        CHECK (kind = 'test' OR result IS NULL),
        CHECK (kind = 'medication' OR dosage IS NULL),
        CHECK (kind = 'allergy' OR reaction IS NULL),
        CHECK (kind = 'visit' OR visit_ts IS NULL),
        CHECK (kind = 'question' OR resolved IS NULL)
    );
    CREATE INDEX idx_health_records_kind ON health_records(kind, event_date);
    CREATE INDEX idx_health_records_vaccine ON health_records(vaccine_status, next_dose_date);
    CREATE INDEX idx_health_records_visit ON health_records(visit_ts);
    """,
)

SCHEMA_VERSION = len(MIGRATIONS)
