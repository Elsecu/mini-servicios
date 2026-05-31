"""
Recommendation Service
Puerto: 8004
Responsabilidad: Sugerir productos relacionados.
Lógica simple por ahora: productos de la misma categoría que los del carrito.
Luego esto podría ser un modelo ML o basarse en historial de compras.
"""

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)

PRODUCT_CATALOG_URL = "http://localhost:8001"


def fetch_all_products():
    resp = requests.get(f"{PRODUCT_CATALOG_URL}/products", timeout=5)
    resp.raise_for_status()
    return resp.json()


def fetch_product(product_id):
    resp = requests.get(f"{PRODUCT_CATALOG_URL}/products/{product_id}", timeout=5)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "recommendation-service"})


@app.route("/recommendations")
def get_recommendations():
    """
    Retorna productos recomendados.
    Params:
      - product_ids: lista separada por comas de IDs actuales (ej: prod-001,prod-003)
      - limit: cuántos retornar (default 4)
    
    Lógica: encuentra las categorías de los productos dados
    y retorna otros productos de esas categorías.
    """
    product_ids_param = request.args.get("product_ids", "")
    limit = int(request.args.get("limit", 4))

    # Obtener categorías de los productos actuales
    current_ids = [pid.strip() for pid in product_ids_param.split(",") if pid.strip()]
    current_categories = set()

    for pid in current_ids:
        product = fetch_product(pid)
        if product:
            current_categories.add(product["category"])

    # Obtener todos los productos y filtrar
    try:
        all_products = fetch_all_products()
    except requests.RequestException as e:
        return jsonify({"error": f"No se pudo conectar al catálogo: {str(e)}"}), 503

    # Si tenemos categorías, recomendar de esas categorías excluyendo los actuales
    if current_categories:
        recommendations = [
            p for p in all_products
            if p["category"] in current_categories and p["id"] not in current_ids
        ]
    else:
        # Sin contexto: retornar productos aleatorios
        recommendations = [p for p in all_products if p["id"] not in current_ids]

    # Limitar resultados
    return jsonify(recommendations[:limit])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8004, debug=True)
