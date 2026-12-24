"""Health record API: what the owner knows, with its provenance."""

from typing import Any, get_args

from pulso.api.day_events import checked, created_envelope, missing_or_stale, replaced_envelope
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json
from pulso.health_models import RecordFields, RecordKind, check_record_date, validated
from pulso.store import health_records as store
from pulso.store.db import immediate

NEXT_VISITS = 3


def listing(ctx: Context, kind: str | None, limit: int, offset: int) -> Json:
    if kind is not None and kind not in get_args(RecordKind):
        raise ApiProblem(422, "validation_error", "Unknown record kind.")
    items, total = store.page(ctx.conn, kind, limit, offset)
    return {"items": items, "total": total}


def agenda(ctx: Context) -> Json:
    return {
        "pending_vaccines": store.pending_vaccines(ctx.conn),
        "next_visits": store.next_visits(ctx.conn, ctx.now, NEXT_VISITS),
    }


def _item(ctx: Context, identity: str, revision: int, fields: dict[str, Any]) -> Json:
    record = validated(RecordFields, fields)
    check_record_date(record, ctx.today)
    item = {**record.model_dump(), "id": identity, "revision": revision}
    return {column: item[column] for column in store.COLUMNS}


def create(ctx: Context, body: Any) -> Json:
    with checked():
        item = _item(ctx, *created_envelope(body))
    with immediate(ctx.conn):
        if store.get(ctx.conn, item["id"]) is not None:
            raise ApiProblem(409, "conflict", "An item with this id already exists.")
        store.insert(ctx.conn, item)
    return item


def replace(ctx: Context, identity: str, body: Any) -> Json:
    with checked():
        item = _item(ctx, *replaced_envelope(identity, body))
    with immediate(ctx.conn):
        if not store.replace(ctx.conn, item):
            raise missing_or_stale(store.get(ctx.conn, item["id"]) is not None)
    return {**item, "revision": item["revision"] + 1}


def delete(ctx: Context, identity: str, revision: int) -> None:
    identity = identity.lower()
    with immediate(ctx.conn):
        if not store.delete(ctx.conn, identity, revision):
            raise missing_or_stale(store.get(ctx.conn, identity) is not None)
