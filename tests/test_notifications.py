from conftest import load

svc = load("notification_service", "notification-service", "service.py")


def make_service(providers, **kwargs):
    kwargs.setdefault("sleep", lambda _seconds: None)  # no real waiting in tests
    return svc.NotificationService(providers, **kwargs)


def test_enqueue_and_deliver():
    providers = svc.default_providers()
    service = make_service(providers)
    service.enqueue("email", "a@b.com", "hello", subject="Hi")
    delivered, dead = service.process_all()
    assert (delivered, dead) == (1, 0)
    assert providers["email"].log == ["[email] -> a@b.com: Hi hello"]


def test_retry_then_success():
    flaky = svc.LogProvider("sms", fail_times=2)
    service = make_service({"sms": flaky}, max_attempts=3)
    message = service.enqueue("sms", "+1-555", "code 1234")
    delivered, dead = service.process_all()
    assert (delivered, dead) == (1, 0)
    assert message.attempts == 3
    assert flaky.log == ["[sms] -> +1-555: code 1234"]


def test_dead_letter_after_max_attempts():
    down = svc.LogProvider("push", fail_times=99)
    service = make_service({"push": down}, max_attempts=3)
    message = service.enqueue("push", "device-1", "ping")
    delivered, dead = service.process_all()
    assert (delivered, dead) == (0, 1)
    assert service.dead_letters == [message]
    assert message.attempts == 3
    assert down.log == []


def test_backoff_delays_grow():
    delays = []
    down = svc.LogProvider("email", fail_times=99)
    service = svc.NotificationService(
        {"email": down}, max_attempts=4, base_delay=0.5, sleep=delays.append
    )
    service.enqueue("email", "a@b.com", "x")
    service.process_all()
    assert delays == [0.5, 1.0, 2.0]


def test_unknown_channel_rejected():
    service = make_service(svc.default_providers())
    try:
        service.enqueue("pigeon", "coop", "coo")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError for unknown channel")
