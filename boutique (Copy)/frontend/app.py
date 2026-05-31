"""
Frontend Service
Puerto: 8000
Responsabilidad:
  1. Servir los archivos estáticos (HTML/JS)
  2. Actuar como API Gateway — el browser NUNCA habla directo a los otros servicios
  3. Generar y mantener session_id por usuario via cookie

El browser solo conoce este servicio en el puerto 8000.
"""

import os
import uuid

import requests
from flask import Flask, jsonify, make_response, render_template, request

app = Flask(__name__, template_folder="templates", static_folder="static")

# URLs internas de los microservicios
PRODUCT_CATALOG_URL = os.getenv("PRODUCT_CATALOG_URL", "http://localhost:8001")
CART_SERVICE_URL = os.getenv("CART_SERVICE_URL", "http://localhost:8002")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://localhost:8003")
RECOMMENDATION_SERVICE_URL = os.getenv("RECOMMENDATION_SERVICE_URL", "http://localhost:8004")

SESSION_COOKIE = "boutique_session"


def get_session_id():
    """Obtiene o crea un session_id desde la cookie."""
    return request.cookies.get(SESSION_COOKIE)


def set_session_cookie(response, session_id):
    """Aplica la cookie de sesión en la respuesta."""
    response.set_cookie(SESSION_COOKIE, session_id, max_age=60 * 60 * 24 * 7)
    return response


# ──────────────────────────────────────────────
# Rutas de UI
# ──────────────────────────────────────────────

@app.route("/")
def index():
    """Página principal — sirve el HTML de la SPA."""
    response = make_response(render_template("index.html"))
    if not get_session_id():
        response = set_session_cookie(response, str(uuid.uuid4()))
    return response


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "frontend"})


# ──────────────────────────────────────────────
# API Gateway — Productos
# ──────────────────────────────────────────────

@app.route("/api/products")
def api_products():
    """Proxea al product-catalog-service."""
    params = {}
    if request.args.get("category"):
        params["category"] = request.args.get("category")
    try:
        resp = requests.get(f"{PRODUCT_CATALOG_URL}/products", params=params, timeout=5)
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/products/<product_id>")
def api_product_detail(product_id):
    try:
        resp = requests.get(f"{PRODUCT_CATALOG_URL}/products/{product_id}", timeout=5)
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/products/search")
def api_search():
    q = request.args.get("q", "")
    try:
        resp = requests.get(f"{PRODUCT_CATALOG_URL}/products/search", params={"q": q}, timeout=5)
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


# ──────────────────────────────────────────────
# API Gateway — Carrito
# ──────────────────────────────────────────────

@app.route("/api/cart", methods=["GET"])
def api_get_cart():
    session_id = get_session_id()
    if not session_id:
        return jsonify({"session_id": None, "items": []}), 200
    try:
        resp = requests.get(f"{CART_SERVICE_URL}/cart/{session_id}", timeout=5)
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/cart/add", methods=["POST"])
def api_add_to_cart():
    session_id = get_session_id()
    new_session = False
    if not session_id:
        session_id = str(uuid.uuid4())
        new_session = True

    data = request.get_json()
    try:
        resp = requests.post(
            f"{CART_SERVICE_URL}/cart/{session_id}/add",
            json=data,
            timeout=5,
        )
        response = make_response(jsonify(resp.json()), resp.status_code)
        if new_session:
            set_session_cookie(response, session_id)
        return response
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/cart/remove", methods=["POST"])
def api_remove_from_cart():
    session_id = get_session_id()
    if not session_id:
        return jsonify({"error": "Sin sesión activa"}), 400
    data = request.get_json()
    try:
        resp = requests.post(
            f"{CART_SERVICE_URL}/cart/{session_id}/remove",
            json=data,
            timeout=5,
        )
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/cart/update", methods=["POST"])
def api_update_cart():
    session_id = get_session_id()
    if not session_id:
        return jsonify({"error": "Sin sesión activa"}), 400
    data = request.get_json()
    try:
        resp = requests.post(
            f"{CART_SERVICE_URL}/cart/{session_id}/update",
            json=data,
            timeout=5,
        )
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


# ──────────────────────────────────────────────
# API Gateway — Checkout
# ──────────────────────────────────────────────

@app.route("/api/checkout", methods=["POST"])
def api_checkout():
    session_id = get_session_id()
    if not session_id:
        return jsonify({"error": "Sin sesión activa"}), 400

    data = request.get_json()
    data["session_id"] = session_id  # Inyectar session_id del gateway

    try:
        resp = requests.post(
            f"{ORDER_SERVICE_URL}/checkout",
            json=data,
            timeout=10,
        )
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


@app.route("/api/orders/<order_id>")
def api_get_order(order_id):
    try:
        resp = requests.get(f"{ORDER_SERVICE_URL}/orders/{order_id}", timeout=5)
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


# ──────────────────────────────────────────────
# API Gateway — Recomendaciones
# ──────────────────────────────────────────────

@app.route("/api/recommendations")
def api_recommendations():
    product_ids = request.args.get("product_ids", "")
    try:
        resp = requests.get(
            f"{RECOMMENDATION_SERVICE_URL}/recommendations",
            params={"product_ids": product_ids, "limit": 4},
            timeout=5,
        )
        return jsonify(resp.json()), resp.status_code
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
