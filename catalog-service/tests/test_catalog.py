import pytest

from app import SEED, create_app


@pytest.fixture
def client():
    return create_app("sqlite://").test_client()


def test_seeds_the_catalog_once(client):
    data = client.get("/products").get_json()
    assert len(data) == len(SEED)
    first = data[0]
    assert first["name"] == "Classic ajrak shawl"
    assert first["colours"] == ["#1F2A5C", "#9E2B1E", "#FFFFFF"]
    assert len(first["version"]) == 12


def test_get_single_product_and_404(client):
    assert client.get("/products/2").get_json()["name"] == "Cushion covers, pair"
    assert client.get("/products/999").status_code == 404


def test_reserve_decrements_stock(client):
    before = client.get("/products/1").get_json()["stock"]
    r = client.post("/products/1/reserve", json={"quantity": 3})
    assert r.status_code == 200
    assert r.get_json()["stock"] == before - 3
    assert client.get("/products/1").get_json()["stock"] == before - 3


def test_reserve_more_than_stock_is_refused_and_stock_unchanged(client):
    before = client.get("/products/6").get_json()["stock"]
    r = client.post("/products/6/reserve", json={"quantity": before + 1})
    assert r.status_code == 409
    assert client.get("/products/6").get_json()["stock"] == before


@pytest.mark.parametrize("body", [{}, {"quantity": 0}, {"quantity": -2}, {"quantity": "3"}, {"quantity": True}])
def test_reserve_rejects_bad_quantity(client, body):
    assert client.post("/products/1/reserve", json=body).status_code == 400


def test_reserve_unknown_product(client):
    assert client.post("/products/999/reserve", json={"quantity": 1}).status_code == 404


def test_release_returns_stock(client):
    before = client.get("/products/3").get_json()["stock"]
    client.post("/products/3/reserve", json={"quantity": 5})
    assert client.post("/products/3/release", json={"quantity": 5}).status_code == 200
    assert client.get("/products/3").get_json()["stock"] == before


def test_version_changes_with_stock(client):
    v1 = client.get("/products/1").get_json()["version"]
    client.post("/products/1/reserve", json={"quantity": 1})
    assert client.get("/products/1").get_json()["version"] != v1


def test_health_and_metrics(client):
    assert client.get("/healthz").get_json()["status"] == "ok"
    client.get("/products")
    assert b"flask_http_request_total" in client.get("/metrics").data
