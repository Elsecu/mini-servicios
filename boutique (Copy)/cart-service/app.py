"""
Cart Service — con Redis
"""
import os
import json
import redis
from flask import Flask, jsonify, request

app = Flask(__name__)

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
CART_TTL   = 60 * 60 * 24 * 7   # 7 días en segundos

# Una sola instancia de cliente Redis (thread-safe)
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

CART_KEY = "cart:{session_id}"   # patrón de clave


def get_cart(session_id):
    """Lee el carrito desde Redis. Retorna dict { product_id: quantity }."""
    data = r.get(CART_KEY.format(session_id=session_id))
    return json.loads(data) if data else {}


def save_cart(session_id, cart):
    """Guarda el carrito en Redis con TTL."""
    key = CART_KEY.format(session_id=session_id)
    if cart:
        r.set(key, json.dumps(cart), ex=CART_TTL)
    else:
        r.delete(key)   # no guardar carritos vacíos


@app.route("/health")
def health():
    try:
        r.ping()
        return jsonify({"status": "ok", "service": "cart-service", "redis": "connected"})
    except redis.ConnectionError as e:
        return jsonify({"status": "error", "redis": str(e)}), 503


@app.route("/cart/<session_id>", methods=["GET"])
def get_cart_route(session_id):
    cart = get_cart(session_id)
    items = [{"product_id": pid, "quantity": qty} for pid, qty in cart.items()]
    return jsonify({"session_id": session_id, "items": items})


@app.route("/cart/<session_id>/add", methods=["POST"])
def add_to_cart(session_id):
    data = request.get_json()
    product_id = data.get("product_id")
    quantity   = int(data.get("quantity", 1))
    if not product_id:
        return jsonify({"error": "product_id requerido"}), 400
    cart = get_cart(session_id)
    cart[product_id] = cart.get(product_id, 0) + quantity
    save_cart(session_id, cart)
    return jsonify({"message": "Agregado", "cart": cart})


@app.route("/cart/<session_id>/remove", methods=["POST"])
def remove_from_cart(session_id):
    data = request.get_json()
    product_id = data.get("product_id")
    cart = get_cart(session_id)
    cart.pop(product_id, None)
    save_cart(session_id, cart)
    return jsonify({"message": "Eliminado", "cart": cart})


@app.route("/cart/<session_id>/update", methods=["POST"])
def update_quantity(session_id):
    data = request.get_json()
    product_id = data.get("product_id")
    quantity   = int(data.get("quantity", 1))
    cart = get_cart(session_id)
    if quantity <= 0:
        cart.pop(product_id, None)
    else:
        cart[product_id] = quantity
    save_cart(session_id, cart)
    return jsonify({"message": "Actualizado", "cart": cart})


@app.route("/cart/<session_id>/clear", methods=["POST"])
def clear_cart(session_id):
    r.delete(CART_KEY.format(session_id=session_id))
    return jsonify({"message": "Carrito vaciado"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8002, debug=True)