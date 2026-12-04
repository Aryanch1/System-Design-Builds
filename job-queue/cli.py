"""Command line interface for the job queue.

    python cli.py enqueue send_email '{"to": "a@b.com", "subject": "Hi"}'
    python cli.py enqueue resize_image '{"path": "cat.png", "width": 800}'
    python cli.py work
    python cli.py list
    python cli.py list --state failed

The database defaults to ./jobs.db; override with JOB_QUEUE_DB.
"""

import argparse
import json
import os
import sys

from jobqueue import JobQueue

DB_PATH = os.environ.get("JOB_QUEUE_DB", os.path.join(os.path.dirname(__file__), "jobs.db"))


def build_queue():
    queue = JobQueue(DB_PATH)

    def send_email(payload):
        print(f"  [send_email] to={payload.get('to')} subject={payload.get('subject', '')}")

    def resize_image(payload):
        print(f"  [resize_image] {payload.get('path')} -> width {payload.get('width')}")

    def flaky(payload):
        raise RuntimeError("simulated downstream failure")

    queue.register("send_email", send_email)
    queue.register("resize_image", resize_image)
    queue.register("flaky", flaky)
    return queue


def main(argv=None):
    parser = argparse.ArgumentParser(description="Job queue CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_enqueue = sub.add_parser("enqueue", help="add a job")
    p_enqueue.add_argument("name")
    p_enqueue.add_argument("payload", nargs="?", default="{}", help="JSON payload")
    p_enqueue.add_argument("--retries", type=int, default=3)

    sub.add_parser("work", help="process all queued jobs")

    p_list = sub.add_parser("list", help="list jobs")
    p_list.add_argument("--state", choices=["queued", "running", "done", "failed"])

    args = parser.parse_args(argv)
    queue = build_queue()

    if args.command == "enqueue":
        try:
            payload = json.loads(args.payload)
        except json.JSONDecodeError as exc:
            print(f"invalid JSON payload: {exc}", file=sys.stderr)
            return 2
        job_id = queue.enqueue(args.name, payload, max_retries=args.retries)
        print(f"enqueued {job_id} ({args.name})")
    elif args.command == "work":
        handled = queue.work_all()
        print(f"worker finished: {handled} job(s) handled")
    elif args.command == "list":
        jobs = queue.list_jobs(state=args.state)
        if not jobs:
            print("no jobs")
        for job in jobs:
            print(f"{job['id']}  {job['state']:<7} attempts={job['attempts']}  "
                  f"{job['name']}  {json.dumps(job['payload'])}"
                  + (f"  error={job['last_error']}" if job["last_error"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
