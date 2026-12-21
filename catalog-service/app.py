"""Catalog service: owns products and stock. Other services reserve stock through it."""
import hashlib
import os

from flask import Flask, abort, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_client import CollectorRegistry
from sqlalchemy.exc import IntegrityError
from prometheus_flask_exporter import PrometheusMetrics

db = SQLAlchemy()

SEED = [
    # name, description, price (PKR), stock, motif, dye colours
    ("Classic ajrak shawl", "Two and a half metres of cotton, printed on both sides with indigo and madder.", 4800, 40, "rosette", "#1F2A5C,#9E2B1E,#FFFFFF"),
    ("Cushion covers, pair", "Square 18-inch covers with a trellis print and a plain madder back.", 2200, 60, "trellis", "#9E2B1E,#1F2A5C,#FFFFFF"),
    ("Table runner", "Long runner with a double border, made for a six-seat table.", 1900, 35, "dots", "#000000,#9E2B1E,#FFFFFF"),
    ("Indigo dupatta", "Lightweight lawn dupatta, dyed twice in indigo for a deep finish.", 3400, 25, "trellis", "#1F2A5C,#FFFFFF,#9E2B1E"),
    ("Printed tote bag", "Canvas tote lined with offcuts from the shawl workshop.", 1500, 80, "dots", "#9E2B1E,#FFFFFF,#000000"),
    ("Bedsheet set", "King-size sheet and two pillow covers in madder red.", 8900, 15, "rosette", "#9E2B1E,#000000,#FFFFFF"),
    ("Black and white scarf", "Resist-printed scarf with no indigo, for people who want it plain.", 2600, 30, "rosette", "#000000,#FFFFFF,#9E2B1E"),
    ("Unstitched kurta fabric", "Three metres of block-printed cotton with a matching border.", 3900, 45, "trellis", "#1F2A5C,#9E2B1E,#000000"),
]


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.String(400), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    stock = db.Column(db.Integer, nullable=False)
    motif = db.Column(db.String(20), nullable=False)
    colours = db.Column(db.String(40), nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "description": self.description, "price": self.price,
                "stock": self.stock, "motif": self.motif, "colours": self.colours.split(","),
                "version": catalog_version(self)}


def catalog_version(p):
    # Signed version string the frontend uses as a cache key. The key stretching gives every
    # catalog request a real CPU cost, which is what the HPA scales on during the load test.
    # ponytail: fixed rounds from SIGN_ROUNDS; 0 switches it off.
    rounds = int(os.getenv("SIGN_ROUNDS", "3000"))
    if not rounds:
        return str(p.stock)
    return hashlib.pbkdf2_hmac("sha256", f"{p.id}:{p.stock}".encode(), b"ajrak", rounds).hex()[:12]


def create_app(db_url=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url or os.getenv("DATABASE_URL", "sqlite:///catalog.db")
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    db.init_app(app)
    PrometheusMetrics(app, registry=CollectorRegistry(), group_by="url_rule", default_labels={"service": "catalog"})

    with app.app_context():
        db.create_all()
        if not Product.query.first():
            db.session.add_all(Product(name=n, description=d, price=p, stock=s, motif=m, colours=c)
                               for n, d, p, s, m, c in SEED)
            try:
                db.session.commit()
            except IntegrityError:  # another replica seeded first
                db.session.rollback()

    @app.get("/healthz")
    def healthz():
        db.session.execute(db.text("select 1"))
        return {"status": "ok", "service": "catalog", "pod": os.getenv("HOSTNAME", "local")}

    @app.get("/products")
    def products():
        return jsonify([p.to_dict() for p in Product.query.order_by(Product.id)])

    @app.get("/products/<int:pid>")
    def product(pid):
        return db.get_or_404(Product, pid).to_dict()

    @app.post("/products/<int:pid>/reserve")
    def reserve(pid):
        qty = (request.get_json(silent=True) or {}).get("quantity")
        if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
            abort(400, "quantity must be a positive integer")
        # Atomic conditional decrement: never oversells, even with several replicas.
        updated = (Product.query.filter(Product.id == pid, Product.stock >= qty)
                   .update({Product.stock: Product.stock - qty}))
        db.session.commit()
        if not updated:
            if not db.session.get(Product, pid):
                abort(404)
            return {"error": "Not enough stock"}, 409
        p = db.session.get(Product, pid)
        return {"id": p.id, "name": p.name, "price": p.price, "stock": p.stock}

    @app.post("/products/<int:pid>/release")
    def release(pid):
        qty = (request.get_json(silent=True) or {}).get("quantity")
        if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
            abort(400, "quantity must be a positive integer")
        if not Product.query.filter_by(id=pid).update({Product.stock: Product.stock + qty}):
            abort(404)
        db.session.commit()
        return {"id": pid, "released": qty}

    return app
