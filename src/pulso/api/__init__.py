"""FastAPI server for the local API contract (docs/api.md) and the built web app."""

from pulso.api.app import create_app

__all__ = ["create_app"]
