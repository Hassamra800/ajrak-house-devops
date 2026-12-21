import pytest

from app import create_app

CATALOG = {1: {"name": "Classic ajrak shawl", "price": 4800, "stock": 5},
           2: {"name": "Printed tote bag", "price": 1500, "stock": 1}}


class FakeResponse:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._body


class FakeCatalog:
    """Stands in for the catalog service so the orders service is tested on its own."""

    def __init__(self):
        self.stock = {k: v["stock"] for k, v in CATALOG.items()}
        self.calls = []

    def post(self, url, json, timeout):
        pid, action = int(url.split("/")[-2]), url.split("/")[-1]
        self.calls.append((action, pid, json["quantity"]))
        if pid not in CATALOG:
            return FakeResponse(404, {"error": "Not found"})
        if action == "release":
            self.stock[pid] += json["quantity"]
            return FakeResponse(200, {})
        if self.stock[pid] < json["quantity"]:
            return FakeResponse(409, {"error": "Not enough stock"})
        self.stock[pid] -= json["quantity"]
        return FakeResponse(200, {"id": pid, **CATALOG[pid], "stock": self.stock[pid]})


@pytest.fixture
def catalog():
    return FakeCatalog()


@pytest.fixture
def client(catalog):
    return create_app("sqlite://", "http://catalog", http=catalog).test_client()


def order(client, items, email="Hassam@Example.com"):
    return client.post("/orders", json={"customer": "Hassam", "email": email, "items": items})


def test_places_order_and_totals_from_catalog_prices(client, catalog):
    r = order(client, [{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 1}])
    assert r.status_code == 201
    body = r.get_json()
    assert body["total"] == 2 * 4800 + 1500
    assert body["email"] == "hassam@example.com"
    assert [i["name"] for i in body["items"]] == ["Classic ajrak shawl", "Printed tote bag"]
    assert catalog.stock == {1: 3, 2: 0}


def test_failed_item_releases_earlier_reservations(client, catalog):
    r = order(client, [{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 5}])
    assert r.status_code == 409
    assert r.get_json()["product_id"] == 2
    assert catalog.stock == {1: 5, 2: 1}
    assert ("release", 1, 2) in catalog.calls
    assert client.get("/orders?email=hassam@example.com").get_json() == []


def test_unknown_product_is_a_bad_request(client):
    assert order(client, [{"product_id": 99, "quantity": 1}]).status_code == 400


@pytest.mark.parametrize("payload", [
    {"customer": "", "email": "a@b.c", "items": [{"product_id": 1, "quantity": 1}]},
    {"customer": "A", "email": "not-an-email", "items": [{"product_id": 1, "quantity": 1}]},
    {"customer": "A", "email": "a@b.c", "items": []},
    {"customer": "A", "email": "a@b.c"},
    {"customer": "A", "email": "a@b.c", "items": [{"product_id": "1/../../x", "quantity": 1}]},
    {"customer": "A", "email": "a@b.c", "items": [{"product_id": 1, "quantity": True}]},
    {"customer": "A", "email": "a@b.c", "items": ["oops"]},
])
def test_validation(client, payload):
    assert client.post("/orders", json=payload).status_code == 400


def test_list_filters_by_email_newest_first(client):
    order(client, [{"product_id": 1, "quantity": 1}], "one@example.com")
    order(client, [{"product_id": 1, "quantity": 1}], "two@example.com")
    order(client, [{"product_id": 1, "quantity": 1}], "one@example.com")
    mine = client.get("/orders?email=ONE@example.com").get_json()
    assert [o["id"] for o in mine] == [3, 1]
    assert client.get("/orders").status_code == 400


def test_health(client):
    assert client.get("/healthz").get_json()["service"] == "orders"


def test_bad_line_reserves_nothing(client, catalog):
    order(client, [{"product_id": 1, "quantity": 1}, {"product_id": "2/release", "quantity": 1}])
    assert catalog.calls == []


def test_stock_released_when_database_write_fails(client, catalog, monkeypatch):
    from app import db
    def boom():
        raise RuntimeError("db down")
    monkeypatch.setattr(db.session, "commit", boom)
    try:
        order(client, [{"product_id": 1, "quantity": 2}])
    except RuntimeError:
        pass
    assert catalog.stock[1] == 5
    assert ("release", 1, 2) in catalog.calls
