"""
Product Catalog Service — con PostgreSQL
"""
import os
import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request

app = Flask(__name__)

# Configuración desde variables de entorno (buena práctica desde ahora)
DB_CONFIG = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     os.getenv("DB_PORT", 5432),
    "dbname":   os.getenv("DB_NAME", "boutique"),
    "user":     os.getenv("DB_USER", "boutique_user"),
    "password": os.getenv("DB_PASS", "boutique_pass"),
}

def get_db():
    """Abre una conexión a Postgres. En producción usarías un pool (psycopg2.pool)."""
    return psycopg2.connect(**DB_CONFIG)

def row_to_dict(cursor, row):
    """Convierte una fila de psycopg2 a dict usando los nombres de columnas."""
    cols = [desc[0] for desc in cursor.description]
    return dict(zip(cols, row))


@app.route("/health")
def health():
    try:
        conn = get_db()
        conn.close()
        return jsonify({"status": "ok", "service": "product-catalog-service", "db": "connected"})
    except Exception as e:
        return jsonify({"status": "error", "db": str(e)}), 503


@app.route("/products")
def list_products():
    category = request.args.get("category")
    conn = get_db()
    cur = conn.cursor()
    if category:
        cur.execute("SELECT * FROM products WHERE category = %s ORDER BY name", (category,))
    else:
        cur.execute("SELECT * FROM products ORDER BY name")
    rows = cur.fetchall()
    result = [row_to_dict(cur, r) for r in rows]
    # Convertir Decimal a float para JSON
    for p in result:
        p["price"] = float(p["price"])
    cur.close(); conn.close()
    return jsonify(result)


@app.route("/products/<product_id>")
def get_product(product_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id = %s", (product_id,))
    row = cur.fetchone()
    cur.close(); conn.close()
    if not row:
        return jsonify({"error": "Producto no encontrado"}), 404
    product = row_to_dict(cur, row)
    product["price"] = float(product["price"])
    return jsonify(product)


@app.route("/products/search")
def search_products():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])
    conn = get_db()
    cur = conn.cursor()
    # ILIKE = case-insensitive LIKE en Postgres
    cur.execute(
        "SELECT * FROM products WHERE name ILIKE %s OR description ILIKE %s ORDER BY name",
        (f"%{query}%", f"%{query}%")
    )
    rows = cur.fetchall()
    result = [row_to_dict(cur, r) for r in rows]
    for p in result:
        p["price"] = float(p["price"])
    cur.close(); conn.close()
    return jsonify(result)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001, debug=True)