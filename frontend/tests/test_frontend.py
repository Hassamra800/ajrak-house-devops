import pytest
import requests

from app import create_app


class FakeResponse:
    def __init__(self, status, content):
        self.status_code, self.content = status, content
        self.headers = {"content-type": "application/json"}


class FakeHttp:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, []

    def request(self, method, url, timeout, **kw):
        self.calls.append((method, url, kw))
        if self.fail:
            raise requests.ConnectionError("down")
        return FakeResponse(201 if method == "POST" else 200, b'[{"id": 1}]')


@pytest.fixture
def http():
    return FakeHttp()


@pytest.fixture
def client(http):
    return create_app("http://catalog", "http://orders", http=http).test_client()


def test_storefront_page(client):
    page = client.get("/").data
    assert b"<title>Ajrak House</title>" in page
    assert b"static/app.js" in page and b"static/app.css" in page


def test_products_are_forwarded_to_catalog(client, http):
    r = client.get("/api/products")
    assert r.status_code == 200 and r.get_json() == [{"id": 1}]
    assert http.calls[0][:2] == ("GET", "http://catalog/products")


def test_orders_are_forwarded_with_body_and_email(client, http):
    assert client.post("/api/orders", json={"customer": "A"}).status_code == 201
    assert http.calls[0] == ("POST", "http://orders/orders", {"json": {"customer": "A"}})
    client.get("/api/orders?email=a@b.c")
    assert http.calls[1][2] == {"params": {"email": "a@b.c"}}


def test_backend_down_gives_clear_503():
    c = create_app("http://catalog", "http://orders", http=FakeHttp(fail=True)).test_client()
    r = c.get("/api/products")
    assert r.status_code == 503
    assert "not reachable" in r.get_json()["error"]


def test_health_reports_version(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "build-7")
    assert client.get("/healthz").get_json()["version"] == "build-7"
