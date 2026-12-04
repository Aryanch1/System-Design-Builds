# System Design Builds

Four small, real implementations of classic system design problems, in one
repository. Each build runs standalone, offline, with zero external
services: Python + Flask + SQLite where a store is needed, and stubs where a
real deployment would plug in a vendor.

| Build | Demonstrates |
| --- | --- |
| [url-shortener](url-shortener/) | Short code generation, redirects, click counting, validation |
| [notification-service](notification-service/) | Queues, pluggable providers, retry with backoff, dead letters |
| [job-queue](job-queue/) | Persistent background jobs, state machine, retries, worker recovery |
| [rate-limiter](rate-limiter/) | Token bucket algorithm, per client buckets, middleware style integration |

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the tests

```bash
python -m pytest tests/ -q
# 30 passed
```

The suite covers short code uniqueness and redirect counting, notification
retry then success and the dead letter path, job queue state transitions
and retries, and the rate limiter allowing under the limit and blocking
over it.

---

## 1. URL Shortener

**Run it**

```bash
cd url-shortener
python app.py        # http://127.0.0.1:5000
```

**Architecture notes**

- One SQLite table: `code` (primary key), `url`, `clicks`, `created_at`.
- Codes are 6 characters from a 62 symbol alphabet (about 56 billion
  combinations), generated with `secrets` and checked against the table so
  a code is never issued twice.
- Redirects are 302s, and the click counter increments in the same request,
  so `/stats/<code>` always reflects real traffic.
- URLs are validated before storage: only absolute `http`/`https` URLs with
  a host are accepted, everything else gets a 400.
- Scaling thought: the code check and insert would move behind a unique
  index with retry on collision, and click counts would be incremented
  asynchronously so redirects never wait on a write.

**Demo output** (via the Flask test client, database in a temp file)

```text
POST /shorten -> 201 {'code': 'oftsLJ', 'short_url': '/oftsLJ', 'url': 'https://example.com/a/very/long/path'}
GET /oftsLJ -> 302 Location: https://example.com/a/very/long/path
GET /stats/oftsLJ -> 200 {'clicks': 2, 'code': 'oftsLJ', 'created_at': '2026-12-04T20:53:37+00:00', 'url': 'https://example.com/a/very/long/path'}
POST /shorten (bad url) -> 400 {'error': "a valid http(s) 'url' is required"}
```

## 2. Notification Service

**Run it**

```bash
cd notification-service
python demo.py
```

**Architecture notes**

- Producers enqueue `email` / `sms` / `push` messages; a worker drains the
  queue and delivers through the provider registered for the channel.
- Providers are pluggable: the stubs here log deliveries, and a real
  deployment swaps in an SDK client (an email API, an SMS gateway) without
  touching the queue or the retry logic.
- Failed deliveries retry with exponential backoff
  (`base_delay * 2 ** attempt`). After 3 attempts a message moves to the
  dead letter list for inspection instead of looping forever.

**Demo output** (the sms provider fails twice then recovers; push never does)

```text
Queued 4 messages. Worker starting...

DELIVERED [email] -> aryan@example.com: Report Your weekly report is ready
DELIVERED [email] -> team@example.com: CI Deploy finished successfully
DELIVERED [sms] -> +1-555-0100: Your code is 481516

DEAD LETTER [push] -> device-42: You have a new follower (after 3 attempts)

Summary: 3 delivered, 1 dead lettered, 5 attempts spent on delivered messages
```

## 3. Job Queue

**Run it**

```bash
cd job-queue
python cli.py enqueue send_email '{"to": "a@b.com", "subject": "Hi"}'
python cli.py work
python cli.py list
```

**Architecture notes**

- Jobs are rows in SQLite: `name`, JSON `payload`, `state`, `attempts`,
  `max_retries`, `last_error`. Persistence means jobs survive a restart and
  a fresh worker picks up queued work.
- State machine: `queued -> running -> done`, with `running -> failed`
  when retries run out. A failed attempt waits with exponential backoff
  before the next try.
- Handlers are registered by name (`send_email`, `resize_image`, `flaky`
  in the CLI); an unknown name fails the job cleanly with the reason stored
  on the row instead of crashing the worker.

**Demo output**

```text
enqueued aaf5bb8ae885 (send_email)
enqueued f2ed8b991c5d (resize_image)
enqueued 8f7ba023ecaf (flaky)
  [send_email] to=a@b.com subject=Hi
  [resize_image] cat.png -> width 800
worker finished: 3 job(s) handled
aaf5bb8ae885  done    attempts=1  send_email  {"to": "a@b.com", "subject": "Hi"}
f2ed8b991c5d  done    attempts=1  resize_image  {"path": "cat.png", "width": 800}
8f7ba023ecaf  failed  attempts=3  flaky  {}  error=simulated downstream failure
```

## 4. Rate Limiter

**Run it**

```bash
cd rate-limiter
python demo.py       # fires requests at the demo app and prints status codes
python app.py        # or serve it yourself on http://127.0.0.1:5001
```

**Architecture notes**

- Token bucket: each client gets a bucket of `capacity` tokens that refills
  at a fixed rate. A request costs one token; an empty bucket means 429.
  Bursts up to the bucket size are allowed, the sustained rate is not.
- The limiter is a standalone, thread safe class keyed by any string
  (user id, IP, API key). The Flask demo keys by client header or IP and
  shows the middleware pattern: check `allow(key)`, reject or proceed.
- Time comes from an injectable clock, which is what makes the refill
  behaviour unit testable without sleeping.

**Demo output** (budget of 5 on `/limited`, no limit on `/open`)

```text
GET /limited x8 (budget: 5):
  request 1: HTTP 200
  request 2: HTTP 200
  request 3: HTTP 200
  request 4: HTTP 200
  request 5: HTTP 200
  request 6: HTTP 429
  request 7: HTTP 429
  request 8: HTTP 429
GET /open x3 (no limit):
  request 1: HTTP 200
  request 2: HTTP 200
  request 3: HTTP 200
GET /limited from a different client (own bucket):
  request 1: HTTP 200
```

---

## Project structure

```text
system-design-builds/
├── README.md
├── requirements.txt
├── LICENSE
├── url-shortener/
│   ├── app.py            # Flask service: shorten, redirect, stats
│   └── README.md
├── notification-service/
│   ├── service.py        # queue, worker, providers, retry + dead letter
│   ├── demo.py           # enqueue and process demo
│   └── README.md
├── job-queue/
│   ├── jobqueue.py       # persistent queue + worker
│   ├── cli.py            # enqueue / work / list
│   └── README.md
├── rate-limiter/
│   ├── rate_limiter.py   # reusable token bucket limiter
│   ├── app.py            # Flask demo: /limited and /open
│   ├── demo.py           # fires requests until 429
│   └── README.md
└── tests/
    ├── conftest.py
    ├── test_url_shortener.py
    ├── test_notifications.py
    ├── test_job_queue.py
    └── test_rate_limiter.py
```

## License

MIT, Copyright (c) 2026 Aryanmouli Cherupalli
