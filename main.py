"""FastAPI + SQLite URL shortener with HTTP redirects and click analytics."""

from __future__ import annotations

import re
import secrets
import sqlite3
import string
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DB_PATH = BASE_DIR / "data" / "links.db"

ALPHABET = string.ascii_letters + string.digits
CODE_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED_CODES = {"api", "docs", "redoc", "openapi.json", "static"}

SEED_LINKS: list[tuple[str, str, str, int]] = [
    ("pydocs", "https://docs.python.org/3/", "Official Python 3 Docs", 4),
    ("mdnweb", "https://developer.mozilla.org/en-US/docs/Learn", "MDN Web Docs — Learn", 2),
]


class LinkCreate(BaseModel):
    """Validated payload for creating a short link."""

    target_url: str = Field(..., max_length=2000)
    custom_code: str | None = Field(default=None, max_length=32)
    title: str = Field(default="", max_length=120)

    @field_validator("target_url")
    @classmethod
    def validate_target_url(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL must start with http:// or https:// and include a valid host.")
        return cleaned

    @field_validator("custom_code")
    @classmethod
    def validate_custom_code(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if cleaned.lower() in RESERVED_CODES:
            raise ValueError("That alias is reserved.")
        if not CODE_PATTERN.match(cleaned):
            raise ValueError("Alias must be 3-32 chars using letters, numbers, '-' or '_'.")
        return cleaned

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        return value.strip()


class LinkOut(BaseModel):
    """Response model for a shortened link."""

    id: int
    code: str
    target_url: str
    title: str
    clicks: int
    created_at: str
    last_clicked_at: str | None


class DuplicateCodeError(Exception):
    """Raised when a requested custom alias already exists."""


