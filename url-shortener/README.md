# URL Shortener

A Flask + SQLite URL shortener.

```bash
python app.py    # http://127.0.0.1:5000
```

- `POST /shorten` with `{"url": "https://example.com/long"}` returns a
  6 character code (201), or 400 for anything that is not a valid
  http(s) URL.
- `GET /<code>` returns a 302 redirect to the original URL and counts
  the click.
- `GET /stats/<code>` returns the URL, click count, and creation time.

Set `URL_SHORTENER_DB` to choose the database file. See the root README
for architecture notes and demo output.
