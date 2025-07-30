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


