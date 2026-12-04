# Rate Limiter

A token bucket rate limiter as a reusable class, plus a Flask demo.

```bash
python demo.py    # fires requests at /limited until it returns 429
python app.py     # serve on http://127.0.0.1:5001
```

- `RateLimiter(capacity, refill_rate)` keeps one bucket per key; call
  `allow(key)` before serving a request.
- The demo app limits `/limited` to 5 requests per client (refilling
  1 per second) and leaves `/open` unlimited. Clients are keyed by the
  `X-Client-Id` header or IP.
- The clock is injectable, so refill behaviour is testable without
  real waiting.

See the root README for architecture notes and demo output.
