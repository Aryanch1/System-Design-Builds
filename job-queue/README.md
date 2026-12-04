# Job Queue

A persistent background job queue backed by SQLite, with retries and
exponential backoff.

```bash
python cli.py enqueue send_email '{"to": "a@b.com", "subject": "Hi"}'
python cli.py work
python cli.py list [--state queued|running|done|failed]
```

- Job states: `queued -> running -> done`, or `failed` once retries are
  exhausted. Attempts and the last error are stored on the job row.
- State lives in SQLite (`jobs.db`, override with `JOB_QUEUE_DB`), so
  jobs survive restarts.
- In code: `JobQueue(db)`, `queue.register(name, handler)`,
  `queue.enqueue(name, payload)`, `queue.work_all()`.

See the root README for architecture notes and demo output.
