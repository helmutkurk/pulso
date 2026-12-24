"""Day events API: owner-entered context, never a change to answers or metrics."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any
from uuid import uuid4

from pulso import pipeline
from pulso.api.errors import ApiProblem
from pulso.api.queries import Context, Json
from pulso.health_models import (
    EventFields,
    InvalidFields,
    Revision,
    Strict,
    Uuid,
    check_event_time,
    validated,
)
from pulso.store import day_events as store
from pulso.store.db import immediate


class _Create(Strict):
    id: Uuid | None = None
    revision: Revision = 1


class _Replace(Strict):
    id: Uuid | None = None
    revision: Revision


@contextmanager
def checked() -> Iterator[None]:
    """Report invalid health input as 422 naming fields only."""
    try:
        yield
    except InvalidFields as err:
        raise ApiProblem(422, "validation_error", "The request is not valid.", str(err)) from None


def split(body: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """The identity keys of a resource body and its remaining fields."""
    if not isinstance(body, dict):
        raise InvalidFields(["expected an object"])
    keys = {"id", "revision"}
    return (
        {k: v for k, v in body.items() if k in keys},
        {k: v for k, v in body.items() if k not in keys},
    )


def created_envelope(body: Any) -> tuple[str, int, dict[str, Any]]:
    head, fields = split(body)
    envelope = validated(_Create, head)
    return envelope.id or str(uuid4()), envelope.revision, fields


def replaced_envelope(identity: str, body: Any) -> tuple[str, int, dict[str, Any]]:
    head, fields = split(body)
    envelope = validated(_Replace, head)
    identity = identity.lower()
    if envelope.id not in (None, identity):
        raise InvalidFields(["id: does not match the address"])
    return identity, envelope.revision, fields


def missing_or_stale(exists: bool) -> ApiProblem:
    if exists:
        return ApiProblem(409, "conflict", "This item changed since it was read; reload it.")
    return ApiProblem(404, "not_found", "No such item.")


def day_view(ctx: Context, day: date) -> Json:
    first, last = pipeline.day_bounds(day, ctx.tz)
    return {
        "date": day.isoformat(),
        "timezone": ctx.profile.timezone,
        "items": store.intersecting(ctx.conn, first, last),
    }


def _validated_event(ctx: Context, fields: dict[str, Any]) -> Json:
    """Call inside the write transaction so the habit cannot vanish before the write."""
    event = validated(EventFields, fields)
    check_event_time(event, ctx.now)
    if event.habit_id is not None:
        found = ctx.conn.execute("SELECT 1 FROM journal_habits WHERE id=?", (event.habit_id,))
        if found.fetchone() is None:
            raise InvalidFields(["habit_id: no such habit"])
    return event.model_dump()


def create(ctx: Context, body: Any) -> Json:
    with checked():
        identity, revision, fields = created_envelope(body)
        if fields.get("start_ts") is None:
            fields["start_ts"] = ctx.now
        with immediate(ctx.conn):
            item = {**_validated_event(ctx, fields), "id": identity, "revision": revision}
            if store.get(ctx.conn, identity) is not None:
                raise ApiProblem(409, "conflict", "An item with this id already exists.")
            store.insert(ctx.conn, item)
    return {column: item[column] for column in store.COLUMNS}


def replace(ctx: Context, identity: str, body: Any) -> Json:
    with checked():
        identity, revision, fields = replaced_envelope(identity, body)
        with immediate(ctx.conn):
            item = {**_validated_event(ctx, fields), "id": identity, "revision": revision}
            if not store.replace(ctx.conn, item):
                raise missing_or_stale(store.get(ctx.conn, identity) is not None)
    return {**{column: item[column] for column in store.COLUMNS}, "revision": revision + 1}


def delete(ctx: Context, identity: str, revision: int) -> None:
    identity = identity.lower()
    with immediate(ctx.conn):
        if not store.delete(ctx.conn, identity, revision):
            raise missing_or_stale(store.get(ctx.conn, identity) is not None)
