"""
Order Service — con PostgreSQL
"""
import os
import uuid
from datetime import datetime

import psycopg2
import psycopg2.extras
import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     os.getenv("DB_PORT", 5432),
    "dbname":   os.getenv("DB_NAME", "boutique"),
    "user":     os.getenv("DB_USER", "boutique_user"),
    "password": os.getenv("DB_PASS", "boutique_pass"),
}

CART_SERVICE_URL    = os.getenv("CART_SERVICE_URL",    "http://localhost:8002")
PRODUCT_CATALOG_URL = os.getenv("PRODUCT_CATALOG_URL", "http://localhost:8001")


def get_db():
    return psycopg2.connect(**DB_CONFIG)


@app.route("/health")
def health():
    try:
        conn = get_db(); conn.close()
        return jsonify({"status": "ok", "service": "order-service", "db": "connected"})
    except Exception as e:
        return jsonify({"status": "error", "db": str(e)}), 503


@app.route("/checkout", methods=["POST"])
def checkout():
    data             = request.get_json()
    session_id       = data.get("session_id")
    shipping_address = data.get("shipping_address", {})
    payment          = data.get("payment", {})

    if not session_id:
        return jsonify({"error": "session_id requerido"}), 400

    # 1. Obtener carrito
    try:
        cart_resp = requests.get(f"{CART_SERVICE_URL}/cart/{session_id}", timeout=5)
        cart_resp.raise_for_status()
    except requests.RequestException as e:
        return jsonify({"error": f"cart-service no disponible: {e}"}), 503

    cart_items = cart_resp.json().get("items", [])
    if not cart_items:
        return jsonify({"error": "Carrito vacío"}), 400

    # 2. Resolver productos y calcular total
    order_items = []
    total = 0.0
    for item in cart_items:
        try:
            prod_resp = requests.get(
                f"{PRODUCT_CATALOG_URL}/products/{item['product_id']}", timeout=5
            )
            prod_resp.raise_for_status()
            product = prod_resp.json()
        except requests.RequestException:
            return jsonify({"error": f"Producto {item['product_id']} no disponible"}), 503

        subtotal = product["price"] * item["quantity"]
        total += subtotal
        order_items.append({
            "product_id":   product["id"],
            "product_name": product["name"],
            "unit_price":   product["price"],
            "quantity":     item["quantity"],
            "subtotal":     round(subtotal, 2),
        })

    order_id      = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    shipping_cost = 9.99
    total_with_shipping = round(total + shipping_cost, 2)

    # 3. Persistir en Postgres (una transacción atómica)
    conn = get_db()
    try:
        with conn:   # commit automático al salir del bloque, rollback si hay excepción
            cur = conn.cursor()

            cur.execute("""
                INSERT INTO orders
                  (id, session_id, subtotal, shipping_cost, total,
                   payment_last4, status,
                   shipping_name, shipping_street, shipping_city, shipping_state)
                VALUES (%s,%s,%s,%s,%s,%s,'confirmed',%s,%s,%s,%s)
            """, (
                order_id, session_id,
                round(total, 2), shipping_cost, total_with_shipping,
                str(payment.get("card_number", "0000"))[-4:],
                shipping_address.get("name"),
                shipping_address.get("street"),
                shipping_address.get("city"),
                shipping_address.get("state"),
            ))

            for item in order_items:
                cur.execute("""
                    INSERT INTO order_items
                      (order_id, product_id, product_name, unit_price, quantity, subtotal)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (
                    order_id,
                    item["product_id"], item["product_name"],
                    item["unit_price"], item["quantity"], item["subtotal"],
                ))
    finally:
        conn.close()

    # 4. Limpiar carrito en Redis
    try:
        requests.post(f"{CART_SERVICE_URL}/cart/{session_id}/clear", timeout=5)
    except requests.RequestException:
        pass

    return jsonify({
        "order_id":       order_id,
        "items":          order_items,
        "subtotal":       round(total, 2),
        "shipping_cost":  shipping_cost,
        "total":          total_with_shipping,
        "shipping_address": shipping_address,
        "payment_last4":  str(payment.get("card_number", "0000"))[-4:],
        "status":         "confirmed",
        "created_at":     datetime.utcnow().isoformat() + "Z",
    }), 201


@app.route("/orders/<order_id>")
def get_order(order_id):
    conn = get_db()
    cur  = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
    order = cur.fetchone()
    if not order:
        cur.close(); conn.close()
        return jsonify({"error": "Orden no encontrada"}), 404

    cur.execute("SELECT * FROM order_items WHERE order_id = %s", (order_id,))
    items = cur.fetchall()
    cur.close(); conn.close()

    order = dict(order)
    order["items"] = [dict(i) for i in items]
    # Convertir Decimal a float
    for key in ("subtotal", "shipping_cost", "total"):
        if order.get(key) is not None:
            order[key] = float(order[key])
    for item in order["items"]:
        item["unit_price"] = float(item["unit_price"])
        item["subtotal"]   = float(item["subtotal"])
    order["created_at"] = order["created_at"].isoformat()

    return jsonify(order)


@app.route("/orders")
def list_orders():
    """Útil para debug — ver todas las órdenes en la DB."""
    conn = get_db()
    cur  = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 50")
    orders = [dict(r) for r in cur.fetchall()]
    for o in orders:
        o["total"]      = float(o["total"])
        o["created_at"] = o["created_at"].isoformat()
    cur.close(); conn.close()
    return jsonify(orders)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8003, debug=True)