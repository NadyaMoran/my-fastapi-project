import os
import secrets
import sqlite3
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

DATA_DIR = os.getenv("DATA_DIR", "data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "shorturl.db")

app = FastAPI(title="Short URL Service", version="1.0.0")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS urls (
            short_id TEXT PRIMARY KEY,
            full_url TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


class ShortenRequest(BaseModel):
    url: str


class ShortenResponse(BaseModel):
    short_id: str
    short_url: str
    full_url: str


class StatsResponse(BaseModel):
    short_id: str
    full_url: str
    created_at: str


def generate_short_id(length: int = 6) -> str:
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


@app.post("/shorten", response_model=ShortenResponse, status_code=201)
def shorten(payload: ShortenRequest, request: Request):
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(
            status_code=422,
            detail="URL must start with http:// or https://",
        )

    conn = get_db()
    short_id = generate_short_id()
    while conn.execute("SELECT 1 FROM urls WHERE short_id = ?", (short_id,)).fetchone():
        short_id = generate_short_id()

    conn.execute(
        "INSERT INTO urls (short_id, full_url, created_at) VALUES (?, ?, ?)",
        (short_id, url, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()

    base = str(request.base_url).rstrip("/")
    return ShortenResponse(
        short_id=short_id,
        short_url=f"{base}/{short_id}",
        full_url=url,
    )


@app.get("/stats/{short_id}", response_model=StatsResponse)
def stats(short_id: str):
    conn = get_db()
    row = conn.execute(
        "SELECT short_id, full_url, created_at FROM urls WHERE short_id = ?",
        (short_id,),
    ).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return StatsResponse(
        short_id=row["short_id"],
        full_url=row["full_url"],
        created_at=row["created_at"],
    )


@app.get("/{short_id}")
def redirect(short_id: str):
    conn = get_db()
    row = conn.execute(
        "SELECT full_url FROM urls WHERE short_id = ?", (short_id,)
    ).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return RedirectResponse(url=row["full_url"], status_code=307)