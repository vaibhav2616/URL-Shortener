# ShortLink Studio API

**Level 4 — Beginner Foundation**

A URL shortener and click-analytics web app built with **FastAPI** and **SQLite**, teaching real-world HTTP redirects (`307`), URL validation, random token generation (`secrets`), and `409 Conflict` handling.

![ShortLink Studio Preview](preview.png)

## What You Will Learn

- Generating URL-safe random codes with Python's `secrets` module
- Validating URLs (`http://` / `https://`) and rejecting unsafe schemes (`javascript:`)
- Returning `409 Conflict` when a custom alias already exists
- Serving real HTTP `307 Temporary Redirect` responses at `/s/{code}`
- Tracking atomic click counters and timestamps in SQLite

## How to Run

```bash
pip install -r requirements.txt
python app.py
```

- Web UI: **http://127.0.0.1:8000**
- Interactive Swagger Docs: **http://127.0.0.1:8000/docs**

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/links` | List all short links and total clicks |
| `GET` | `/api/links/{code}` | Get click stats for a single short code |
| `POST` | `/api/links` | Create a shortened link (optional `custom_code` and `title`) |
| `DELETE` | `/api/links/{code}` | Delete a short link |
| `GET` | `/s/{code}` | Redirect to the target URL and increment clicks |

## Running Tests

```bash
python -m pytest
```

## Next Challenges to Try

1. Add an optional `expires_at` timestamp and return `410 Gone` for expired links.
2. Add a search box to filter links by title or URL.
3. Track daily clicks in a separate `click_events` SQLite table with a foreign key.
