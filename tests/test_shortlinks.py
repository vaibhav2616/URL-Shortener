"""Automated tests for shortlink-studio-api."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import ShortlinkDB, create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    db = ShortlinkDB(tmp_path / "links.db")
    app = create_app(db=db)
    return TestClient(app)


def test_serves_ui_and_seeded_links(client: TestClient):
    home = client.get("/")
    assert home.status_code == 200
    assert "ShortLink Studio" in home.text

    links = client.get("/api/links")
    assert links.status_code == 200
    assert links.json()["count"] >= 2


def test_rejects_unsafe_or_invalid_urls(client: TestClient):
    bad_scheme = client.post(
        "/api/links",
        json={"target_url": "javascript:alert(1)", "title": "Bad"},
    )
    assert bad_scheme.status_code == 422

    bad_alias = client.post(
        "/api/links",
        json={"target_url": "https://docs.python.org", "custom_code": "a b"},
    )
    assert bad_alias.status_code == 422


def test_create_redirect_click_tracking_conflict_and_delete(client: TestClient):
    # Create link with custom alias
    created = client.post(
        "/api/links",
        json={
            "target_url": "https://fastapi.tiangolo.com/",
            "custom_code": "fastapi-docs",
            "title": "FastAPI Official Docs",
        },
    )
    assert created.status_code == 201
    link = created.json()
    assert link["code"] == "fastapi-docs"
    assert link["clicks"] == 0

    # Duplicate custom alias returns 409 Conflict
    dup = client.post(
        "/api/links",
        json={
            "target_url": "https://python.org",
            "custom_code": "fastapi-docs",
        },
    )
    assert dup.status_code == 409

    # Redirect route returns 307 and increments click counter
    redir = client.get("/s/fastapi-docs", follow_redirects=False)
    assert redir.status_code == 307
    assert redir.headers["location"] == "https://fastapi.tiangolo.com/"

    stats = client.get("/api/links/fastapi-docs")
    assert stats.status_code == 200
    assert stats.json()["clicks"] == 1
    assert stats.json()["last_clicked_at"] is not None

    # Auto-generated random code works too
    auto = client.post("/api/links", json={"target_url": "https://developer.mozilla.org"})
    assert auto.status_code == 201
    assert len(auto.json()["code"]) == 6

    # Delete custom link
    deleted = client.delete("/api/links/fastapi-docs")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    # Redirect after delete returns 404
    missing = client.get("/s/fastapi-docs", follow_redirects=False)
    assert missing.status_code == 404
