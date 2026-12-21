"""Frontend service: serves the storefront and forwards /api calls to the catalog and orders services."""
import os

import requests
from flask import Flask, Response, render_template, request
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics


def create_app(catalog_url=None, orders_url=None, http=requests):
    app = Flask(__name__)
    catalog = catalog_url or os.getenv("CATALOG_URL", "http://catalog-service:5001")
    orders = orders_url or os.getenv("ORDERS_URL", "http://orders-service:5002")
    PrometheusMetrics(app, registry=CollectorRegistry(), group_by="url_rule", default_labels={"service": "frontend"})

    def forward(url, method="GET", **kw):
        try:
            r = http.request(method, url, timeout=8, **kw)
        except requests.RequestException:
            return {"error": "The shop is not reachable right now. Try again in a moment."}, 503
        return Response(r.content, r.status_code, content_type=r.headers.get("content-type", "application/json"))

    @app.get("/")
    def index():
        return render_template("index.html", version=os.getenv("APP_VERSION", "dev"))

    @app.get("/healthz")
    def healthz():
        return {"status": "ok", "service": "frontend", "pod": os.getenv("HOSTNAME", "local"),
                "version": os.getenv("APP_VERSION", "dev")}

    @app.get("/api/products")
    def products():
        return forward(f"{catalog}/products")

    @app.get("/api/orders")
    def list_orders():
        return forward(f"{orders}/orders", params={"email": request.args.get("email", "")})

    @app.post("/api/orders")
    def create_order():
        return forward(f"{orders}/orders", "POST", json=request.get_json(silent=True))

    return app
