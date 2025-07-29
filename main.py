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


class ShortlinkDB:
    """SQLite storage for shortened URLs and click analytics."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS links (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        code TEXT NOT NULL UNIQUE,
                        target_url TEXT NOT NULL,
                        title TEXT NOT NULL DEFAULT '',
                        clicks INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT NOT NULL,
                        last_clicked_at TEXT
                    )
                    """
                )
                count = conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
                if count == 0:
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    conn.executemany(
                        """
                        INSERT INTO links (code, target_url, title, clicks, created_at, last_clicked_at)
                        VALUES (?, ?, ?, ?, ?, NULL)
                        """,
                        [(code, url, title, clicks, now) for (code, url, title, clicks) in SEED_LINKS],
                    )
                conn.commit()
            finally:
                conn.close()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    @staticmethod
    def _random_code(length: int = 6) -> str:
        return "".join(secrets.choice(ALPHABET) for _ in range(length))

    def list_links(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT id, code, target_url, title, clicks, created_at, last_clicked_at
                    FROM links
                    ORDER BY id DESC
                    """
                ).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def get_link(self, code: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT id, code, target_url, title, clicks, created_at, last_clicked_at
                    FROM links
                    WHERE code = ?
                    """,
                    (code,),
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def create_link(self, payload: LinkCreate) -> dict[str, Any]:
        now = self._now_iso()
        title = payload.title or urlparse(payload.target_url).netloc
        with self._lock:
            conn = self._connect()
            try:
                if payload.custom_code:
                    code = payload.custom_code
                    exists = conn.execute(
                        "SELECT 1 FROM links WHERE code = ?", (code,)
                    ).fetchone()
                    if exists:
                        raise DuplicateCodeError(f"Alias '{code}' is already in use.")
                else:
                    code = self._random_code()
                    while conn.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone():
                        code = self._random_code()

                cursor = conn.execute(
                    """
                    INSERT INTO links (code, target_url, title, clicks, created_at, last_clicked_at)
                    VALUES (?, ?, ?, 0, ?, NULL)
                    """,
                    (code, payload.target_url, title, now),
                )
                conn.commit()
                row = conn.execute(
                    "SELECT id, code, target_url, title, clicks, created_at, last_clicked_at FROM links WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
                return dict(row)
            finally:
                conn.close()

    def record_click(self, code: str) -> str | None:
        now = self._now_iso()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT target_url FROM links WHERE code = ?", (code,)
                ).fetchone()
                if not row:
                    return None
                conn.execute(
                    """
                    UPDATE links
                    SET clicks = clicks + 1, last_clicked_at = ?
                    WHERE code = ?
                    """,
                    (now, code),
                )
                conn.commit()
                return str(row["target_url"])
            finally:
                conn.close()

    def delete_link(self, code: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cursor = conn.execute("DELETE FROM links WHERE code = ?", (code,))
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()


def create_app(db: ShortlinkDB | None = None) -> FastAPI:
    active_db = db or ShortlinkDB()

    app = FastAPI(
        title="ShortLink Studio API",
        description="Beginner Foundation Level 4: URL validation, short codes, HTTP redirects & analytics.",
        version="1.0.0",
    )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def serve_home() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/links")
    def list_links() -> dict[str, Any]:
        links = active_db.list_links()
        total_clicks = sum(int(link["clicks"]) for link in links)
        return {"links": links, "count": len(links), "total_clicks": total_clicks}

    @app.get("/api/links/{code}", response_model=LinkOut)
    def get_link(code: str) -> dict[str, Any]:
        link = active_db.get_link(code)
        if link is None:
            raise HTTPException(status_code=404, detail="Short link not found")
        return link

    @app.post("/api/links", response_model=LinkOut, status_code=status.HTTP_201_CREATED)
    def create_link(payload: LinkCreate) -> dict[str, Any]:
        try:
            return active_db.create_link(payload)
        except DuplicateCodeError as err:
            raise HTTPException(status_code=409, detail=str(err)) from err

    @app.delete("/api/links/{code}")
    def delete_link(code: str) -> dict[str, Any]:
        if not active_db.delete_link(code):
            raise HTTPException(status_code=404, detail="Short link not found")
        return {"deleted": True, "code": code}

    @app.get("/s/{code}")
    def redirect_shortlink(code: str) -> RedirectResponse:
        target = active_db.record_click(code)
        if target is None:
            raise HTTPException(status_code=404, detail="Short link not found")
        return RedirectResponse(url=target, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    return app


app = create_app()
