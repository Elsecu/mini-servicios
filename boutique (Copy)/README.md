# BOUTIQUE — Microservices Demo (Simplified)

Versión simplificada del [Online Boutique de Google](https://github.com/GoogleCloudPlatform/microservices-demo).
Solo Python (Flask) + HTML/JS vanilla. Sin contenedores, sin YAML, sin gRPC.
Ideal para entender la arquitectura antes de agregar infraestructura.

---

## Arquitectura

```
Browser
  │
  │  HTTP (solo conoce el puerto 8000)
  ▼
┌─────────────────────┐
│  frontend :8000     │  ← API Gateway + sirve el HTML
│  (Flask + HTML/JS)  │
└──────────┬──────────┘
           │ HTTP interno (el browser nunca llega aquí)
    ┌──────┼──────────────────────────────┐
    │      │                              │
    ▼      ▼                              ▼
┌────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────────┐
│product │ │  cart    │ │  order   │ │ recommendation   │
│catalog │ │ :8002    │ │ :8003    │ │ :8004            │
│ :8001  │ │          │ │          │ │                  │
└────────┘ └──────────┘ └──────────┘ └──────────────────┘
```

### Regla de oro

**El browser NUNCA habla directamente con los servicios internos.**
Todo pasa por el `frontend` (API Gateway) en `/api/*`.

---

## Servicios

| Servicio | Puerto | Responsabilidad | Store |
|---|---|---|---|
| `frontend` | 8000 | Sirve la UI, API Gateway | — |
| `product-catalog-service` | 8001 | Catálogo de productos, búsqueda | En memoria (→ Postgres) |
| `cart-service` | 8002 | Carrito por session_id | En memoria (→ Redis) |
| `order-service` | 8003 | Checkout, orquesta el flujo | En memoria (→ Postgres) |
| `recommendation-service` | 8004 | Sugerencias por categoría | Consulta a catalog |

---

## Cómo correr

### Prerrequisitos
- Python 3.9+
- pip

### Instalación y arranque

```bash
# Clonar / descomprimir el proyecto
cd boutique

# Dar permisos al script
chmod +x start.sh

# Arrancar todos los servicios
./start.sh
```

Luego abre **http://localhost:8000** en tu browser.

### Arrancar servicios individualmente (para debugging)

```bash
cd product-catalog-service
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python app.py

# En otra terminal:
cd cart-service && ...
```

---

## Endpoints de cada servicio

### product-catalog-service (:8001)
```
GET  /products              → lista todos los productos
GET  /products?category=X   → filtra por categoría
GET  /products/{id}         → un producto
GET  /products/search?q=X   → búsqueda por texto
GET  /health
```

### cart-service (:8002)
```
GET  /cart/{session_id}         → obtiene el carrito
POST /cart/{session_id}/add     → agrega item { product_id, quantity }
POST /cart/{session_id}/remove  → elimina item { product_id }
POST /cart/{session_id}/update  → actualiza cantidad { product_id, quantity }
POST /cart/{session_id}/clear   → vacía el carrito
GET  /health
```

### order-service (:8003)
```
POST /checkout          → procesa el checkout
GET  /orders/{id}       → consulta una orden
GET  /orders            → lista todas las órdenes (debug)
GET  /health
```

### recommendation-service (:8004)
```
GET  /recommendations?product_ids=id1,id2&limit=4
GET  /health
```

### frontend (:8000) — API Gateway
```
GET  /                        → sirve el HTML
GET  /api/products            → proxea a product-catalog
GET  /api/products/{id}       → proxea a product-catalog
GET  /api/cart                → proxea a cart-service
POST /api/cart/add            → proxea a cart-service
POST /api/cart/remove         → proxea a cart-service
POST /api/cart/update         → proxea a cart-service
POST /api/checkout            → proxea a order-service
GET  /api/orders/{id}         → proxea a order-service
GET  /api/recommendations     → proxea a recommendation-service
```

---

## Próximos pasos (para agregar después)

### Redis para cart-service
```python
import redis
r = redis.Redis(host='localhost', port=6379)
# Reemplazar el dict CARTS por operaciones HSET/HGET de Redis
```

### PostgreSQL para product-catalog y order-service
```python
import psycopg2
# Reemplazar las listas en memoria por queries SQL
```

### Dockerizar cada servicio
Cada servicio ya tiene todo lo necesario para su propio `Dockerfile`.

### Comunicación async (opcional)
Agregar RabbitMQ o Kafka para que order-service publique eventos
y otros servicios reaccionen (ej: enviar email de confirmación).

---

## Estructura del proyecto

```
boutique/
├── start.sh
├── README.md
├── frontend/
│   ├── app.py
│   ├── requirements.txt
│   └── templates/
│       └── index.html
├── product-catalog-service/
│   ├── app.py
│   └── requirements.txt
├── cart-service/
│   ├── app.py
│   └── requirements.txt
├── order-service/
│   ├── app.py
│   └── requirements.txt
└── recommendation-service/
    ├── app.py
    └── requirements.txt
```
# mini-servicios
# mini-servicios
