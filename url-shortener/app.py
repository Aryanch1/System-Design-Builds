"""URL Shortener — a small Flask service backed by SQLite.

Endpoints:
    POST /shorten        {"url": "https://example.com/a/long/path"}
                         -> 201 {"code": "aB3xY9", "short_url": "/aB3xY9"}
    GET  /<code>         -> 302 redirect to the original URL (counts a click)
    GET  /stats/<code>   -> {"code", "url", "clicks", "created_at"}

Run it:
    python app.py            # serves on http://127.0.0.1:5000
    URL_SHORTENER_DB=/tmp/urls.db python app.py
"""

import os
import secrets
import sqlite3
import string
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import Flask, jsonify, redirect, request

ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 6

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code       TEXT PRIMARY KEY,
    url        TEXT NOT NULL,
    clicks     INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""


def _connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def _new_code(conn):
    """Generate a short code that is not already taken."""
    while True:
        code = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
        row = conn.execute("SELECT 1 FROM links WHERE code = ?", (code,)).fetchone()
        if row is None:
            return code


def _valid_url(url):
    if not isinstance(url, str) or not url.strip():
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get(
        "URL_SHORTENER_DB", os.path.join(os.path.dirname(__file__), "urls.db")
    )

    def db():
        return _connect(app.config["DB_PATH"])

    @app.post("/shorten")
    def shorten():
        payload = request.get_json(silent=True) or {}
        url = payload.get("url")
        if not _valid_url(url):
            return jsonify({"error": "a valid http(s) 'url' is required"}), 400
        url = url.strip()
        conn = db()
        try:
            code = _new_code(conn)
            created = datetime.now(timezone.utc).isoformat(timespec="seconds")
            conn.execute(
                "INSERT INTO links (code, url, clicks, created_at) VALUES (?, ?, 0, ?)",
                (code, url, created),
            )
            conn.commit()
        finally:
            conn.close()
        return jsonify({"code": code, "short_url": f"/{code}", "url": url}), 201

    @app.get("/<code>")
    def follow(code):
        conn = db()
        try:
            row = conn.execute(
                "SELECT url FROM links WHERE code = ?", (code,)
            ).fetchone()
            if row is None:
                return jsonify({"error": "unknown code"}), 404
            conn.execute("UPDATE links SET clicks = clicks + 1 WHERE code = ?", (code,))
            conn.commit()
            target = row["url"]
        finally:
            conn.close()
        return redirect(target, code=302)

    @app.get("/stats/<code>")
    def stats(code):
        conn = db()
        try:
            row = conn.execute(
                "SELECT code, url, clicks, created_at FROM links WHERE code = ?",
                (code,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return jsonify({"error": "unknown code"}), 404
        return jsonify(dict(row))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
