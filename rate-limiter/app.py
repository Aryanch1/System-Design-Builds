"""Flask demo: one rate limited route and one open route.

    GET /limited   at most 5 requests per client, refilling 1 per second
    GET /open      no limit

Clients are keyed by IP (X-Client-Id header when present, so the demo
script can simulate separate clients). Limited requests past the budget
get HTTP 429 with a JSON error.

    python app.py    # serves on http://127.0.0.1:5001
"""

from flask import Flask, jsonify, request

from rate_limiter import RateLimiter

LIMITER = RateLimiter(capacity=5, refill_rate=1.0)


def create_app(limiter=None):
    app = Flask(__name__)
    limiter = limiter or LIMITER

    def client_key():
        return request.headers.get("X-Client-Id") or request.remote_addr or "anonymous"

    @app.get("/limited")
    def limited():
        if not limiter.allow(client_key()):
            return jsonify({"error": "rate limit exceeded, slow down"}), 429
        return jsonify({"status": "ok", "route": "limited"})

    @app.get("/open")
    def open_route():
        return jsonify({"status": "ok", "route": "open"})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)
