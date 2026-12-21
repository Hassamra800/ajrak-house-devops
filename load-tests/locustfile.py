"""Shopper traffic for Ajrak House: mostly browsing the catalog, sometimes checking orders or buying.

Normal load:    locust -f locustfile.py --headless -u 10  -r 2  -t 3m --host http://<frontend>
Increased load: locust -f locustfile.py --headless -u 80  -r 10 -t 5m --host http://<frontend>
"""
import random

from locust import HttpUser, between, task


class Shopper(HttpUser):
    wait_time = between(0.5, 2)

    def on_start(self):
        self.email = f"load-{random.randint(1, 10**9)}@example.com"

    @task(6)
    def browse_catalog(self):
        self.client.get("/api/products", name="GET /api/products")

    @task(2)
    def open_storefront(self):
        self.client.get("/", name="GET /")

    @task(1)
    def look_up_orders(self):
        self.client.get(f"/api/orders?email={self.email}", name="GET /api/orders")

    @task(1)
    def buy_something(self):
        # A sold-out item answers 409, which is correct behaviour, not a failure.
        with self.client.post("/api/orders", name="POST /api/orders", catch_response=True, json={
            "customer": "Load Tester", "email": self.email,
            "items": [{"product_id": random.randint(1, 8), "quantity": 1}],
        }) as r:
            if r.status_code in (201, 409):
                r.success()
