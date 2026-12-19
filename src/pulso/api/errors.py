"""The contract's ``ApiError`` as an exception."""

from typing import Any


class ApiProblem(Exception):
    def __init__(self, status: int, code: str, message: str, details: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.body: dict[str, Any] = {
            "error": {"code": code, "message": message, "details": details}
        }
