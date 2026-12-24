"""The HTTP routes of docs/api.md plus the built web app (no authentication, loopback only)."""

import logging
import os
import sqlite3
from collections.abc import Awaitable, Callable, Iterator
from email.parser import BytesParser
from email.policy import HTTP
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, Body, Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from pulso import __version__, pipeline
from pulso.analytics.catalog import CATALOGUE, DISCLAIMER, METHOD_VERSION
from pulso.api import (
    alarms,
    calibration,
    cycle,
    day_events,
    diagnostics,
    health_records,
    history,
    journal,
    live,
    naps,
    queries,
    sessions,
    sleep_diary,
    theme,
)
from pulso.api import jobs as writers
from pulso.api.errors import ApiProblem
from pulso.ble.alarm import TransportFactory, strap_address
from pulso.store import SCHEMA_VERSION, activity_labels, connect, db_path

log = logging.getLogger(__name__)

Json = dict[str, Any]
WEB_DIST = Path(__file__).resolve().parents[3] / "web" / "dist"
LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})
MAX_UPLOAD = 64 * 1024**2
MAX_HEALTH_BODY = 64 * 1024


def _private(path: str) -> bool:
    """Routes that carry day events or the health record."""
    return path.startswith(("/api/day-events", "/api/health-records")) or (
        path.startswith("/api/journal/") and path.endswith("/events")
    )


async def _guard_private(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Bounded bodies, no caching and no logged content for health data."""
    length = request.headers.get("content-length", "0")
    if "transfer-encoding" in request.headers or not (
        length.isdecimal() and int(length) <= MAX_HEALTH_BODY
    ):
        response: Response = _problem(400, "bad_request", "The request body is too large.")
    else:
        try:
            response = await call_next(request)
        except Exception as err:  # the traceback or message could quote health data
            log.error("health data request failed: %s", type(err).__name__)
            response = _problem(500, "internal", "Pulso hit an internal error.")
    response.headers["Cache-Control"] = "no-store"
    return response


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    birth_date: str | None
    sex: Literal["male", "female"] | None
    height_cm: float | None
    weight_kg: float | None
    hrmax_override: StrictInt | None
    hrrest_override: StrictInt | None
    hrmax_formula: Literal["tanaka", "gulati"]
    sleep_target_min: StrictInt
    timezone: str
    units: Literal["metric", "imperial"]
    theme: Literal["system", "light", "dark"]


class SessionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_ts: StrictInt
    end_ts: StrictInt
    confirmed: StrictBool
    sport: str | None


class CycleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cycle_day: StrictInt


class NapUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start_ts: StrictInt
    end_ts: StrictInt


class SleepDiaryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bed_ts: StrictInt | None
    rise_ts: StrictInt | None


class HabitCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str


class HabitAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: StrictBool | None
    amount: float | None = Field(default=None, strict=True, ge=0, allow_inf_nan=False)
    unit: StrictStr | None = Field(default=None, max_length=80)


class AlarmWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    time: str
    days: list[str]
    once_date: str | None
    label: str
    duration_s: StrictInt
    enabled: StrictBool
    snooze_minutes: StrictInt = Field(default=9, ge=1, le=60)
    snooze_repeats: StrictInt = Field(default=0, ge=0, le=5)


class SyncRequest(BaseModel):
    ack: StrictBool


class DeleteRequest(BaseModel):
    confirm: Literal["DELETE"]


def _problem(status: int, code: str, message: str, details: str | None = None) -> JSONResponse:
    return JSONResponse(ApiProblem(status, code, message, details).body, status_code=status)


def _upload(content_type: str, body: bytes) -> tuple[str, bytes]:
    """The ``file`` part of a multipart/form-data body."""
    if content_type.startswith("multipart/form-data"):
        head = f"Content-Type: {content_type}\r\n\r\n".encode("latin-1")
        message = BytesParser(policy=HTTP).parsebytes(head + body)
        for part in message.iter_parts():
            if part.get_param("name", header="content-disposition") == "file":
                payload = part.get_payload(decode=True)
                if isinstance(payload, bytes):
                    return Path(part.get_filename() or "upload").name, payload
    raise ApiProblem(422, "validation_error", "Send a multipart/form-data part named `file`.")


def create_app(
    db: str | os.PathLike[str] | None = None,
    *,
    web_dist: Path = WEB_DIST,
    capabilities: pipeline.Capabilities | None = None,
    engine_factory: writers.EngineFactory = writers.ble_engine,
    address: str | None = None,
    alarm_factory: Callable[[str], TransportFactory] | None = None,
) -> FastAPI:
    """Build the server for one database. ``address`` overrides the last synced strap."""
    path = db_path(db)
    caps = capabilities or pipeline.Capabilities()
    jobs = writers.Jobs(path, caps, engine_factory, address or os.environ.get("PULSO_ADDRESS"))
    app = FastAPI(title="Pulso", version=__version__, docs_url=None, redoc_url=None)
    app.state.jobs = jobs
    app.state.closing = lambda: False

    @app.middleware("http")
    async def local_only(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Reject other host names (DNS rebinding) and cross-site writes."""
        host = urlsplit(f"//{request.headers.get('host', '')}").hostname
        origin = request.headers.get("origin")
        try:
            parsed = urlsplit(origin) if origin else None
            expected = urlsplit(str(request.base_url))
            foreign = parsed is not None and (
                parsed.scheme != expected.scheme
                or parsed.hostname != expected.hostname
                or (parsed.port or (443 if parsed.scheme == "https" else 80))
                != (expected.port or (443 if expected.scheme == "https" else 80))
                or parsed.username is not None
                or parsed.password is not None
                or bool(parsed.query or parsed.fragment)
                or parsed.path not in ("", "/")
            )
        except ValueError:
            foreign = True
        if host not in LOCAL_HOSTS or (
            foreign
            and (request.method not in ("GET", "HEAD") or request.url.path == "/api/live/stream")
        ):
            refused = _problem(400, "bad_request", "Pulso only answers its own local pages.")
            if _private(request.url.path):
                refused.headers["Cache-Control"] = "no-store"
            return refused
        if _private(request.url.path):
            return await _guard_private(request, call_next)
        return await call_next(request)

    @app.exception_handler(ApiProblem)
    async def on_problem(_: Request, err: ApiProblem) -> JSONResponse:
        return JSONResponse(err.body, status_code=err.status)

    @app.exception_handler(RequestValidationError)
    async def on_invalid(request: Request, err: RequestValidationError) -> JSONResponse:
        if request.url.path == "/api/sync":
            return _problem(422, "ack_required", "Send a boolean `ack`: true or false.")
        if _private(request.url.path) and any(e["type"] == "json_invalid" for e in err.errors()):
            return _problem(400, "bad_request", "The request body is not valid JSON.")
        where = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in err.errors()
        )
        return _problem(422, "validation_error", "The request is not valid.", where or None)

    @app.exception_handler(HTTPException)
    async def on_http(_: Request, err: HTTPException) -> JSONResponse:
        code = "not_found" if err.status_code == 404 else "bad_request"
        return _problem(err.status_code, code, str(err.detail))

    @app.exception_handler(Exception)
    async def on_crash(_: Request, err: Exception) -> JSONResponse:
        log.error("unhandled error", exc_info=err)
        return _problem(500, "internal", "Pulso hit an internal error.")

    def database() -> Iterator[sqlite3.Connection]:
        conn = connect(path)
        conn.close()
        # FastAPI may run the dependency and the endpoint on different worker threads.
        conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    Db = Annotated[sqlite3.Connection, Depends(database)]

    def context(conn: Db) -> queries.Context:
        return queries.Context(conn, caps)

    Ctx = Annotated[queries.Context, Depends(context)]
    From = Annotated[str | None, Query(alias="from")]
    FromTs = Annotated[int | None, Query(alias="from")]

    @app.get("/api/health")
    def health() -> Json:
        return {
            "status": "ok",
            "version": __version__,
            "schema_version": SCHEMA_VERSION,
            "method_version": METHOD_VERSION,
            "api_version": 1,
        }

    def profile_json(conn: sqlite3.Connection) -> Json:
        return dict(vars(pipeline.load_profile(conn)))

    @app.get("/api/profile")
    def get_profile(conn: Db) -> Json:
        return profile_json(conn)

    @app.put("/api/profile")
    def put_profile(update: ProfileUpdate, conn: Db, tasks: BackgroundTasks) -> Json:
        if writers.save_profile(conn, update.model_dump()):
            tasks.add_task(jobs.recompute, "all")
        return profile_json(conn)

    @app.get("/api/devices")
    def get_devices(ctx: Ctx) -> Json:
        return queries.devices(ctx)

    @app.get("/api/devices/{device}/wrist")
    def wrist_status(device: str, conn: Db) -> Json:
        return diagnostics.wrist(conn, device)

    @app.get("/api/devices/{device}/research")
    def research(
        device: str,
        conn: Db,
        packet_type: int | None = None,
        before: int | None = None,
        limit: int = 50,
    ) -> Json:
        return diagnostics.research(conn, device, packet_type, before, limit)

    @app.get("/api/devices/{device}/timeline")
    def timeline(device: str, conn: Db) -> Json:
        return diagnostics.timeline(conn, device)

    @app.get("/api/devices/{device}/ledger")
    def ledger(device: str, conn: Db) -> Json:
        return diagnostics.ledger(conn, device)

    @app.get("/api/sync/status")
    def sync_status(conn: Db) -> Json:
        return jobs.status(conn)

    @app.post("/api/sync", status_code=202)
    def start_sync(body: SyncRequest, conn: Db) -> Json:
        jobs.start_sync(body.ack)
        status = jobs.status(conn)
        if status["current"] is None and status["history"]:
            # The attempt already ended (e.g. no strap known); the contract answers "running"
            # and the next status poll reports how it ended.
            run = {**status["history"][0], "outcome": "running", "finished_at": None, "error": None}
            status = {
                **status,
                "state": "running",
                "current": run,
                "history": [run, *status["history"][1:]],
            }
        return status

    @app.post("/api/import")
    async def import_data(request: Request) -> Json:
        try:
            length = int(request.headers.get("content-length") or 0)
        except ValueError as err:
            raise ApiProblem(422, "validation_error", "Invalid Content-Length.") from err
        if length < 0 or length > MAX_UPLOAD:
            raise ApiProblem(422, "validation_error", "Upload exceeds the 64 MiB limit.")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_UPLOAD:
                raise ApiProblem(422, "validation_error", "Upload exceeds the 64 MiB limit.")
            body.extend(chunk)
        filename, content = _upload(request.headers.get("content-type", ""), bytes(body))
        return await run_in_threadpool(jobs.import_file, filename, content)

    @app.get("/api/data")
    def get_data(ctx: Ctx) -> Json:
        return queries.data_info(ctx, path)

    @app.delete("/api/data", status_code=204)
    def delete_data(body: Annotated[DeleteRequest, Body()]) -> Response:
        jobs.delete_data()
        return Response(status_code=204)

    @app.get("/api/export.csv")
    def export(ctx: Ctx, start: From = None, to: str | None = None) -> PlainTextResponse:
        return PlainTextResponse(
            queries.export_csv(ctx, start, to),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="pulso.csv"'},
        )

    @app.get("/api/days")
    def days(ctx: Ctx, start: From = None, to: str | None = None, latest: bool = False) -> Json:
        if latest:
            last = ctx.conn.execute(
                "SELECT MAX(date) FROM daily_metrics WHERE family = 'day' "
                "AND json_extract(metrics, '$.has_data') = 1"
            ).fetchone()[0]
            if last is not None:
                start = to = last
        return queries.day_list(ctx, start, to)

    @app.get("/api/calibration/{day}")
    def personal_calibration(day: str, ctx: Ctx) -> Json:
        return calibration.view(ctx.conn, ctx.parse_date(day))

    @app.get("/api/days/{day}")
    def day_summary(day: str, ctx: Ctx) -> Json:
        return queries.day_summary(ctx, ctx.parse_date(day))

    @app.get("/api/days/{day}/hr")
    def day_hr(
        day: str, ctx: Ctx, start: FromTs = None, to: int | None = None, step: int = 1
    ) -> Json:
        return queries.hr_series(ctx, ctx.parse_date(day), start, to, step)

    @app.get("/api/days/{day}/rr")
    def day_rr(day: str, ctx: Ctx, start: FromTs = None, to: int | None = None) -> Json:
        return queries.rr_series(ctx, ctx.parse_date(day), start, to)

    @app.get("/api/days/{day}/activity")
    def day_activity(day: str, ctx: Ctx) -> Json:
        return queries.activity_series(ctx, ctx.parse_date(day))

    @app.get("/api/days/{day}/stress")
    def day_stress(day: str, ctx: Ctx) -> Json:
        return queries.stress_strip(ctx, ctx.parse_date(day))

    @app.get("/api/days/{day}/sessions")
    def get_sessions(day: str, ctx: Ctx) -> Json:
        return sessions.sessions(ctx, ctx.parse_date(day))

    @app.post("/api/days/{day}/sessions", status_code=201)
    def add_session(day: str, body: SessionUpdate, ctx: Ctx) -> Json:
        return sessions.update(ctx, ctx.parse_date(day), None, body.model_dump())

    @app.put("/api/days/{day}/sessions/{identity}")
    def edit_session(day: str, identity: str, body: SessionUpdate, ctx: Ctx) -> Json:
        return sessions.update(ctx, ctx.parse_date(day), identity, body.model_dump())

    @app.delete("/api/days/{day}/sessions/{identity}", status_code=204)
    def delete_session(day: str, identity: str, ctx: Ctx) -> Response:
        parsed = ctx.parse_date(day)
        if not activity_labels.delete(ctx.conn, parsed.isoformat(), identity):
            raise ApiProblem(404, "not_found", "No saved annotation for this session.")
        return Response(status_code=204)

    @app.get("/api/journal/{day}/events")
    def get_day_events(day: str, ctx: Ctx) -> Json:
        return day_events.day_view(ctx, journal.entry_date(ctx, day))

    @app.post("/api/day-events", status_code=201)
    def create_day_event(body: Annotated[Any, Body()], ctx: Ctx) -> Json:
        return day_events.create(ctx, body)

    @app.put("/api/day-events/{identity}")
    def put_day_event(identity: str, body: Annotated[Any, Body()], ctx: Ctx) -> Json:
        return day_events.replace(ctx, identity, body)

    @app.delete("/api/day-events/{identity}", status_code=204)
    def delete_day_event(identity: str, revision: int, ctx: Ctx) -> Response:
        day_events.delete(ctx, identity, revision)
        return Response(status_code=204)

    @app.get("/api/health-records")
    def get_health_records(
        ctx: Ctx,
        kind: str | None = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 100,
        offset: Annotated[int, Query(ge=0, le=2**53 - 1)] = 0,
    ) -> Json:
        return health_records.listing(ctx, kind, limit, offset)

    @app.get("/api/health-records/agenda")
    def get_health_agenda(ctx: Ctx) -> Json:
        return health_records.agenda(ctx)

    @app.post("/api/health-records", status_code=201)
    def create_health_record(body: Annotated[Any, Body()], ctx: Ctx) -> Json:
        return health_records.create(ctx, body)

    @app.put("/api/health-records/{identity}")
    def put_health_record(identity: str, body: Annotated[Any, Body()], ctx: Ctx) -> Json:
        return health_records.replace(ctx, identity, body)

    @app.delete("/api/health-records/{identity}", status_code=204)
    def delete_health_record(identity: str, revision: int, ctx: Ctx) -> Response:
        health_records.delete(ctx, identity, revision)
        return Response(status_code=204)

    @app.get("/api/days/{day}/manual-naps")
    def get_manual_naps(day: str, ctx: Ctx) -> Json:
        return naps.view(ctx, ctx.parse_date(day))

    @app.put("/api/days/{day}/manual-naps")
    def put_manual_naps(day: str, body: list[NapUpdate], ctx: Ctx) -> Json:
        return naps.save(ctx, ctx.parse_date(day), [(v.start_ts, v.end_ts) for v in body])

    @app.get("/api/days/{day}/sleep")
    def day_sleep(day: str, ctx: Ctx) -> Json:
        return queries.sleep_night(ctx, ctx.parse_date(day))

    @app.get("/api/days/{day}/sleep-plan")
    def sleep_plan(day: str, ctx: Ctx) -> Json:
        return queries.bedtime_plan(ctx, ctx.parse_date(day))

    @app.get("/api/metrics")
    def metrics() -> Json:
        return {
            "method_version": METHOD_VERSION,
            "disclaimer": DISCLAIMER,
            "items": list(CATALOGUE.values()),
        }

    @app.get("/api/metrics/{metric_id}")
    def metric(metric_id: str) -> Json:
        if metric_id not in CATALOGUE:
            raise ApiProblem(404, "not_found", f"Unknown metric: {metric_id}")
        return CATALOGUE[metric_id]

    @app.get("/api/trends/{metric_id}")
    def trends(
        metric_id: str, ctx: Ctx, days: int = 30, start: From = None, to: str | None = None
    ) -> Json:
        return queries.trend(ctx, metric_id, days, start, to)

    @app.get("/api/history")
    def history_overview(
        ctx: Ctx, period: str = "30d", start: From = None, to: str | None = None
    ) -> Json:
        return history.overview(ctx, history.resolve(ctx, period, start, to))

    @app.get("/api/history/patterns")
    def history_patterns(
        ctx: Ctx, period: str = "90d", start: From = None, to: str | None = None
    ) -> Json:
        return history.patterns(ctx, history.resolve(ctx, period, start, to))

    @app.get("/api/history/metrics/{metric_id}")
    def history_metric(
        metric_id: str,
        ctx: Ctx,
        period: str = "90d",
        start: From = None,
        to: str | None = None,
    ) -> Json:
        return history.metric_detail(ctx, metric_id, history.resolve(ctx, period, start, to))

    @app.get("/api/history/export.csv")
    def history_csv(
        ctx: Ctx, period: str = "30d", start: From = None, to: str | None = None
    ) -> PlainTextResponse:
        rng = history.resolve(ctx, period, start, to)
        name = f"pulso_{rng.first.isoformat()}_{rng.last.isoformat()}.csv"
        return PlainTextResponse(
            history.export_csv(history.export_rows(ctx, rng)),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @app.get("/api/history/export.json")
    def history_json(
        ctx: Ctx, period: str = "30d", start: From = None, to: str | None = None
    ) -> Response:
        rng = history.resolve(ctx, period, start, to)
        name = f"pulso_{rng.first.isoformat()}_{rng.last.isoformat()}.json"
        return JSONResponse(
            {
                "from": rng.first.isoformat(),
                "to": rng.last.isoformat(),
                "timezone": ctx.profile.timezone,
                "days": history.export_rows(ctx, rng),
            },
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @app.get("/api/reports/{kind}")
    def report(kind: str, ctx: Ctx, date: str | None = None) -> Json:
        return history.overview(ctx, history.report_range(ctx, kind, date))

    @app.get("/api/cycle/{day}")
    def get_cycle(day: str, ctx: Ctx) -> Json:
        return cycle.view(ctx, journal.entry_date(ctx, day))

    @app.put("/api/cycle/{day}")
    def save_cycle(day: str, body: CycleUpdate, ctx: Ctx) -> Json:
        return cycle.save(ctx, journal.entry_date(ctx, day), body.cycle_day)

    @app.delete("/api/cycle/{day}", status_code=204)
    def delete_cycle(day: str, ctx: Ctx) -> Response:
        parsed = journal.entry_date(ctx, day)
        cycle.delete(ctx, parsed)
        return Response(status_code=204)

    @app.get("/api/journal/{day}/sleep-diary")
    def get_sleep_diary(day: str, ctx: Ctx) -> Json:
        return sleep_diary.view(ctx, journal.entry_date(ctx, day))

    @app.put("/api/journal/{day}/sleep-diary")
    def put_sleep_diary(day: str, body: SleepDiaryUpdate, ctx: Ctx) -> Json:
        return sleep_diary.save(ctx, journal.entry_date(ctx, day), body.bed_ts, body.rise_ts)

    @app.get("/api/journal/{day}")
    def get_journal(day: str, ctx: Ctx) -> Json:
        return journal.view(ctx, journal.entry_date(ctx, day))

    @app.post("/api/journal/{day}/habits", status_code=201)
    def create_habit(day: str, body: HabitCreate, ctx: Ctx) -> Json:
        return journal.add(ctx, journal.entry_date(ctx, day), body.name)

    @app.put("/api/journal/{day}/habits/{habit}")
    def answer_habit(day: str, habit: int, body: HabitAnswer, ctx: Ctx) -> Json:
        return journal.save(
            ctx, journal.entry_date(ctx, day), habit, body.answer, body.amount, body.unit
        )

    def strap_factory(conn: sqlite3.Connection) -> tuple[str | None, TransportFactory | None]:
        """The configured address override and, in tests, a fake transport factory."""
        override = address or os.environ.get("PULSO_ADDRESS")
        target = strap_address(conn, override)
        if alarm_factory is None or target is None:
            return override, None
        return override, alarm_factory(target)

    @app.get("/api/alarms")
    def get_alarms(conn: Db) -> Json:
        return alarms.view(conn)

    @app.post("/api/alarms/test")
    def test_alarm(conn: Db) -> Json:
        override, factory = strap_factory(conn)
        return alarms.test(conn, override, factory)

    @app.post("/api/alarms/sync")
    def sync_alarms(conn: Db) -> Json:
        override, factory = strap_factory(conn)
        return alarms.sync(conn, override, factory)

    @app.post("/api/alarms", status_code=201)
    def create_alarm(body: AlarmWrite, conn: Db) -> Json:
        return alarms.create(
            conn,
            body.time,
            body.days,
            body.once_date,
            body.label,
            body.duration_s,
            body.enabled,
            body.snooze_minutes,
            body.snooze_repeats,
        )

    @app.put("/api/alarms/{alarm_id}")
    def put_alarm(alarm_id: int, body: AlarmWrite, conn: Db) -> Json:
        return alarms.replace(
            conn,
            alarm_id,
            body.time,
            body.days,
            body.once_date,
            body.label,
            body.duration_s,
            body.enabled,
            body.snooze_minutes,
            body.snooze_repeats,
        )

    @app.post("/api/alarms/{alarm_id}/snooze")
    def snooze_alarm(alarm_id: int, conn: Db) -> Json:
        override, factory = strap_factory(conn)
        return alarms.snooze(conn, alarm_id, override, factory)

    @app.delete("/api/alarms/{alarm_id}", status_code=204)
    def delete_alarm(alarm_id: int, conn: Db) -> Response:
        alarms.delete(conn, alarm_id)
        return Response(status_code=204)

    @app.get("/api/quality")
    def quality(ctx: Ctx, start: From = None, to: str | None = None) -> Json:
        return queries.quality_report(ctx, start, to)

    app.include_router(theme.router)
    app.include_router(live.router)

    @app.get("/docs/sleep-staging-validation.md", include_in_schema=False)
    def stage_validation_report() -> Response:
        report = Path(__file__).resolve().parents[3] / "docs" / "sleep-staging-validation.md"
        if not report.is_file():
            raise ApiProblem(404, "not_found", "Sleep-stage validation report is unavailable.")
        return FileResponse(report, media_type="text/plain; charset=utf-8")

    @app.get("/{spa_path:path}", include_in_schema=False)
    def web(spa_path: str) -> Response:
        """Files of the built web app; any other non-API path gets index.html."""
        if spa_path == "api" or spa_path.startswith("api/"):
            raise ApiProblem(404, "not_found", "No such endpoint.")
        root = web_dist.resolve()
        target = (root / spa_path).resolve()
        if not (target.is_relative_to(root) and target.is_file()):
            target = root / "index.html"
        if not target.is_file():
            raise ApiProblem(404, "not_found", "The web app is not built: run `npm run build`.")
        return FileResponse(target)

    return app
