import pytest

from conftest import load

shortener = load("shortener_app", "url-shortener", "app.py")


@pytest.fixture()
def client(tmp_path):
    app = shortener.create_app(db_path=str(tmp_path / "urls.db"))
    app.testing = True
    return app.test_client()


def _shorten(client, url="https://example.com/some/long/path"):
    resp = client.post("/shorten", json={"url": url})
    assert resp.status_code == 201
    return resp.get_json()["code"]


def test_shorten_returns_a_code(client):
    code = _shorten(client)
    assert len(code) == shortener.CODE_LENGTH


def test_codes_are_unique(client):
    codes = {_shorten(client, f"https://example.com/page/{i}") for i in range(25)}
    assert len(codes) == 25


def test_redirect_points_at_original_url(client):
    code = _shorten(client, "https://example.com/target")
    resp = client.get(f"/{code}")
    assert resp.status_code == 302
    assert resp.headers["Location"] == "https://example.com/target"


def test_clicks_are_counted(client):
    code = _shorten(client)
    for _ in range(3):
        client.get(f"/{code}")
    stats = client.get(f"/stats/{code}").get_json()
    assert stats["clicks"] == 3
    assert stats["url"] == "https://example.com/some/long/path"


def test_unknown_code_is_404(client):
    assert client.get("/doesnotexist").status_code == 404
    assert client.get("/stats/doesnotexist").status_code == 404


@pytest.mark.parametrize("bad", ["", "not-a-url", "ftp://example.com/x", "https://", None])
def test_invalid_urls_are_rejected(client, bad):
    resp = client.post("/shorten", json={"url": bad})
    assert resp.status_code == 400
