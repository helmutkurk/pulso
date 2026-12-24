"""Validation shared by the HTTP API and the health importer.

Messages never repeat what was entered: this data is private and errors may be logged.
"""

from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
)

EventKind = Literal["sleep", "sex", "car", "company", "habit"]
RecordKind = Literal[
    "vaccine",
    "condition",
    "exposure",
    "test",
    "medication",
    "allergy",
    "visit",
    "question",
]
MAX_INT = 2**53 - 1  # the largest integer a browser keeps exactly
MAX_TS = 253_402_300_799  # 9999-12-31T23:59:59Z


def _storable(text: str) -> str:
    try:
        text.encode()
    except UnicodeEncodeError:
        raise ValueError("text must be valid Unicode") from None
    if "\x00" in text:
        raise ValueError("text cannot contain NUL")
    return text


def _filled(text: str) -> str:
    if not text.strip():
        raise ValueError("text cannot be blank")
    return text


def _date(text: str) -> str:
    try:
        valid = date.fromisoformat(text).isoformat() == text
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("use a real date, YYYY-MM-DD")
    return text


def _uuid(text: str) -> str:
    try:
        valid = str(UUID(text)) == text.lower()
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("use a hyphenated UUID")
    return text.lower()


Uuid = Annotated[str, AfterValidator(_uuid)]
Revision = Annotated[int, Field(ge=1, le=MAX_INT)]
Timestamp = Annotated[int, Field(ge=0, le=MAX_TS)]
Money = Annotated[int, Field(ge=0, le=MAX_INT)]
IsoDate = Annotated[str, AfterValidator(_date)]
Label = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_storable)]
ShortText = Annotated[str, Field(max_length=200), AfterValidator(_storable)]
LongText = Annotated[str, Field(max_length=4000), AfterValidator(_storable)]
EventNote = Annotated[str, Field(max_length=2000), AfterValidator(_storable)]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class EventFields(Strict):
    kind: EventKind
    habit_id: Annotated[int, Field(ge=1, le=MAX_INT)] | None
    start_ts: Timestamp
    end_ts: Timestamp | None
    note: EventNote | None

    @field_validator("habit_id")
    @classmethod
    def _habit_only(cls, value: int | None, info: ValidationInfo) -> int | None:
        if (info.data.get("kind") == "habit") != (value is not None):
            raise ValueError("required for habit events and null for every other kind")
        return value

    @field_validator("end_ts")
    @classmethod
    def _after_start(cls, value: int | None, info: ValidationInfo) -> int | None:
        start = info.data.get("start_ts")
        if value is not None and start is not None and value <= start:
            raise ValueError("must be later than start_ts")
        return value


# Fields that belong to one kind of record; every other kind keeps them null.
_ONLY_FOR = {
    "next_dose_date": "vaccine",
    "result": "test",
    "dosage": "medication",
    "reaction": "allergy",
    "visit_ts": "visit",
    "resolved": "question",
}


class RecordFields(Strict):
    kind: RecordKind
    name: Annotated[Label, AfterValidator(_filled)]
    source: Annotated[Label, AfterValidator(_filled)]
    information_date: IsoDate
    verification: Literal["documented", "self_reported", "unverified"]
    event_date: IsoDate | None
    end_date: IsoDate | None
    note: LongText | None
    vaccine_status: Literal["given", "pending", "unknown"] | None
    next_dose_date: IsoDate | None
    place: ShortText | None
    cost_minor: Money | None
    refund_minor: Money | None
    currency: Currency | None
    result: LongText | None
    dosage: LongText | None
    reaction: LongText | None
    visit_ts: Timestamp | None
    resolved: bool | None

    @field_validator("end_date")
    @classmethod
    def _ordered(cls, value: str | None, info: ValidationInfo) -> str | None:
        start = info.data.get("event_date")
        if value is not None and start is not None and value < start:
            raise ValueError("cannot be before event_date")
        return value

    @field_validator("vaccine_status")
    @classmethod
    def _vaccine_only(cls, value: str | None, info: ValidationInfo) -> str | None:
        if (info.data.get("kind") == "vaccine") != (value is not None):
            raise ValueError("required for vaccines and null for every other kind")
        return value

    @field_validator("currency")
    @classmethod
    def _with_amounts(cls, value: str | None, info: ValidationInfo) -> str | None:
        amounts = (info.data.get("cost_minor"), info.data.get("refund_minor"))
        if value is None and any(amount is not None for amount in amounts):
            raise ValueError("required when there is an amount")
        return value

    @field_validator(*_ONLY_FOR)
    @classmethod
    def _kind_field(cls, value: Any, info: ValidationInfo) -> Any:
        assert info.field_name is not None
        owner = _ONLY_FOR[info.field_name]
        if value is not None and info.data.get("kind") != owner:
            raise ValueError(f"only for {owner} records")
        return value


class InvalidFields(ValueError):
    """``problems`` are ``field: reason`` strings without any entered value."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def validated[Model: BaseModel](model: type[Model], data: object) -> Model:
    try:
        return model.model_validate(data)
    except ValidationError as err:
        problems = []
        for error in err.errors(include_input=False, include_url=False):
            field = str(error["loc"][0]) if error["loc"] else ""
            if field in model.model_fields:
                problems.append(f"{field}: {error['msg']}")
            elif error["type"] == "extra_forbidden":
                problems.append("unexpected field")
            else:
                problems.append("expected an object")
        raise InvalidFields(problems) from None


def check_event_time(event: EventFields, now: int) -> None:
    for field, value in (("start_ts", event.start_ts), ("end_ts", event.end_ts)):
        if value is not None and value > now:
            raise InvalidFields([f"{field}: cannot be in the future"])


def check_record_date(record: RecordFields, today: date) -> None:
    if date.fromisoformat(record.information_date) > today:
        raise InvalidFields(["information_date: cannot be in the future"])
