# Notification Service

A queue and worker that deliver email, sms, and push style messages
through pluggable providers.

```bash
python demo.py
```

- Producers call `enqueue(channel, recipient, body)`; the worker drains
  the queue with `process_all()`.
- Providers are stubs that log deliveries (`LogProvider`); give one
  `fail_times=N` to simulate a flaky vendor.
- Failures retry with exponential backoff; after `max_attempts` a message
  lands in `service.dead_letters` instead of retrying forever.

See the root README for architecture notes and demo output.
