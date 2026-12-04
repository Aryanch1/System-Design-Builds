import pytest

from conftest import load

jq = load("jobqueue", "job-queue", "jobqueue.py")


@pytest.fixture()
def queue(tmp_path):
    return jq.JobQueue(str(tmp_path / "jobs.db"), sleep=lambda _s: None)


def test_enqueue_starts_queued(queue):
    job_id = queue.enqueue("email", {"to": "a@b.com"})
    job = queue.get(job_id)
    assert job["state"] == "queued"
    assert job["payload"] == {"to": "a@b.com"}
    assert job["attempts"] == 0


def test_successful_job_ends_done(queue):
    seen = []
    queue.register("email", lambda payload: seen.append(payload))
    job_id = queue.enqueue("email", {"to": "a@b.com"})
    assert queue.work_all() == 1
    job = queue.get(job_id)
    assert job["state"] == "done"
    assert job["attempts"] == 1
    assert seen == [{"to": "a@b.com"}]


def test_flaky_job_retries_then_succeeds(queue):
    calls = {"n": 0}

    def flaky(_payload):
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("boom")

    queue.register("flaky", flaky)
    job_id = queue.enqueue("flaky", {}, max_retries=3)
    queue.work_all()
    job = queue.get(job_id)
    assert job["state"] == "done"
    assert job["attempts"] == 3
    assert calls["n"] == 3


def test_job_fails_after_retries_exhausted(queue):
    def always_fail(_payload):
        raise RuntimeError("always")

    queue.register("bad", always_fail)
    job_id = queue.enqueue("bad", {}, max_retries=2)
    queue.work_all()
    job = queue.get(job_id)
    assert job["state"] == "failed"
    assert job["attempts"] == 3  # first try + 2 retries
    assert job["last_error"] == "always"


def test_unregistered_job_name_fails_cleanly(queue):
    job_id = queue.enqueue("ghost", {}, max_retries=0)
    queue.work_all()
    assert queue.get(job_id)["state"] == "failed"


def test_jobs_survive_a_restart(tmp_path):
    db = str(tmp_path / "jobs.db")
    first = jq.JobQueue(db, sleep=lambda _s: None)
    job_id = first.enqueue("email", {"to": "x@y.com"})
    second = jq.JobQueue(db, sleep=lambda _s: None)
    assert second.get(job_id)["state"] == "queued"
    done = []
    second.register("email", lambda payload: done.append(payload))
    second.work_all()
    assert second.get(job_id)["state"] == "done"
    assert done == [{"to": "x@y.com"}]


def test_list_filters_by_state(queue):
    queue.register("ok", lambda _p: None)
    queue.enqueue("ok", {})
    queue.enqueue("ok", {})
    queue.work_all()
    assert len(queue.list_jobs()) == 2
    assert len(queue.list_jobs(state="done")) == 2
    assert queue.list_jobs(state="failed") == []
