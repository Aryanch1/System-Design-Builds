import pytest

from conftest import load

rl = load("rate_limiter", "rate-limiter", "rate_limiter.py")
rl_app = load("rate_limiter_app", "rate-limiter", "app.py")


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def test_allows_up_to_capacity_then_blocks():
    limiter = rl.RateLimiter(capacity=3, refill_rate=1.0, clock=FakeClock())
    assert [limiter.allow("user") for _ in range(4)] == [True, True, True, False]


def test_tokens_refill_over_time():
    clock = FakeClock()
    limiter = rl.RateLimiter(capacity=2, refill_rate=1.0, clock=clock)
    assert limiter.allow("user") and limiter.allow("user")
    assert not limiter.allow("user")
    clock.advance(1.0)
    assert limiter.allow("user")
    assert not limiter.allow("user")


def test_refill_never_exceeds_capacity():
    clock = FakeClock()
    limiter = rl.RateLimiter(capacity=2, refill_rate=10.0, clock=clock)
    clock.advance(60)
    assert [limiter.allow("user") for _ in range(3)] == [True, True, False]


def test_keys_have_separate_buckets():
    limiter = rl.RateLimiter(capacity=1, refill_rate=1.0, clock=FakeClock())
    assert limiter.allow("alice")
    assert not limiter.allow("alice")
    assert limiter.allow("bob")


def test_invalid_configuration_rejected():
    with pytest.raises(ValueError):
        rl.TokenBucket(capacity=0, refill_rate=1.0)
    with pytest.raises(ValueError):
        rl.TokenBucket(capacity=1, refill_rate=0)


@pytest.fixture()
def client():
    limiter = rl.RateLimiter(capacity=3, refill_rate=0.0001)
    app = rl_app.create_app(limiter=limiter)
    app.testing = True
    return app.test_client()


def test_flask_limited_route_returns_429_when_exhausted(client):
    codes = [client.get("/limited").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_flask_open_route_is_never_limited(client):
    codes = [client.get("/open").status_code for _ in range(10)]
    assert codes == [200] * 10


def test_flask_clients_are_keyed_separately(client):
    for _ in range(3):
        assert client.get("/limited", headers={"X-Client-Id": "a"}).status_code == 200
    assert client.get("/limited", headers={"X-Client-Id": "a"}).status_code == 429
    assert client.get("/limited", headers={"X-Client-Id": "b"}).status_code == 200
