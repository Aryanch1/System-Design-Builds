"""Demo: hit the limited route until the limiter answers 429.

Starts the Flask app in a background thread (no network needed beyond
localhost), then fires requests at /limited and /open and prints the
status codes.

    python demo.py
"""

import threading
import urllib.request

from app import create_app

BASE = "http://127.0.0.1:5001"


def get(path, client="demo-client"):
    req = urllib.request.Request(BASE + path, headers={"X-Client-Id": client})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def main():
    server = threading.Thread(
        target=lambda: create_app().run(host="127.0.0.1", port=5001,
                                        debug=False, use_reloader=False),
        daemon=True,
    )
    server.start()

    # Wait until the server answers.
    for _ in range(50):
        try:
            get("/open")
            break
        except Exception:
            import time
            time.sleep(0.1)

    print("GET /limited x8 (budget: 5):")
    for i in range(1, 9):
        print(f"  request {i}: HTTP {get('/limited')}")

    print("GET /open x3 (no limit):")
    for i in range(1, 4):
        print(f"  request {i}: HTTP {get('/open')}")

    print("GET /limited from a different client (own bucket):")
    print(f"  request 1: HTTP {get('/limited', client='someone-else')}")


if __name__ == "__main__":
    main()
