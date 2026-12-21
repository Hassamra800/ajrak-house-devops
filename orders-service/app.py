"""Orders service: takes an order, reserves stock in the catalog service, then stores the order."""
import os
from datetime import datetime, timezone

import requests
from flask import Flask, abort, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_client import CollectorRegistry
from prometheus_flask_exporter import PrometheusMetrics

db = SQLAlchemy()


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    total = db.Column(db.Integer, nullable=False)
    created = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    items = db.relationship("OrderItem", backref="order", cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "customer": self.customer, "email": self.email, "total": self.total,
                "created": self.created.isoformat(),
                "items": [{"product_id": i.product_id, "name": i.name, "price": i.price, "quantity": i.quantity}
                          for i in self.items]}


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)


def create_app(db_url=None, catalog_url=None, http=requests):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url or os.getenv("DATABASE_URL", "sqlite:///orders.db")
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    catalog = catalog_url or os.getenv("CATALOG_URL", "http://catalog-service:5001")
    db.init_app(app)
    PrometheusMetrics(app, registry=CollectorRegistry(), group_by="url_rule", default_labels={"service": "orders"})
    with app.app_context():
        db.create_all()

    @app.get("/healthz")
    def healthz():
        db.session.execute(db.text("select 1"))
        return {"status": "ok", "service": "orders", "pod": os.getenv("HOSTNAME", "local")}

    @app.get("/orders")
    def list_orders():
        email = request.args.get("email")
        q = Order.query.order_by(Order.id.desc())
        if email:
            q = q.filter_by(email=email.strip().lower())
        return jsonify([o.to_dict() for o in q.limit(50)])

    @app.post("/orders")
    def create_order():
        body = request.get_json(silent=True) or {}
        customer, email = str(body.get("customer", "")).strip(), str(body.get("email", "")).strip().lower()
        items = body.get("items")
        if not customer or "@" not in email:
            abort(400, "customer and a valid email are required")
        if not isinstance(items, list) or not items:
            abort(400, "items must be a non-empty list")

        reserved, lines = [], []
        for it in items:
            pid, qty = it.get("product_id"), it.get("quantity")
            r = http.post(f"{catalog}/products/{pid}/reserve", json={"quantity": qty}, timeout=5)
            if r.status_code != 200:
                # Give back what this order already took, so a failed order leaves stock unchanged.
                for p, q in reserved:
                    http.post(f"{catalog}/products/{p}/release", json={"quantity": q}, timeout=5)
                msg = "Not enough stock" if r.status_code == 409 else "Product unavailable"
                return {"error": msg, "product_id": pid}, 409 if r.status_code == 409 else 400
            reserved.append((pid, qty))
            p = r.json()
            lines.append(OrderItem(product_id=pid, name=p["name"], price=p["price"], quantity=qty))

        order = Order(customer=customer, email=email, items=lines, total=sum(l.price * l.quantity for l in lines))
        db.session.add(order)
        db.session.commit()
        return order.to_dict(), 201

    return app
