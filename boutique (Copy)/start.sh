#!/bin/bash
# start.sh — Levanta todos los microservicios en procesos paralelos
# Uso: ./start.sh
# Para detener: Ctrl+C (mata todos los procesos hijos)

set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║         BOUTIQUE MICROSERVICES            ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# Verificar que Python está disponible
if ! command -v python3 &>/dev/null; then
  echo "ERROR: python3 no encontrado"
  exit 1
fi

# Instalar dependencias si no están instaladas
install_deps() {
  local dir=$1
  if [ ! -d "$ROOT/$dir/venv" ]; then
    echo "→ Instalando dependencias en $dir..."
    python3 -m venv "$ROOT/$dir/venv" &>/dev/null
    "$ROOT/$dir/venv/bin/pip" install -q -r "$ROOT/$dir/requirements.txt"
  fi
}

echo ""
echo "Iniciando servicios..."
echo ""

# Función para arrancar un servicio con color en el log
start_service() {
  local name=$1
  local dir=$2
  local port=$3
  local color=$4

  "$ROOT/$dir/venv/bin/python" "$ROOT/$dir/app.py" 2>&1 \
    | sed "s/^/\033[${color}m[${name}]\033[0m /" &

  echo -e "  \033[${color}m●\033[0m ${name} arrancando en http://localhost:${port}"
}

# Arrancar cada microservicio
start_service "product-catalog" "product-catalog-service" 8001 "33"   # amarillo
start_service "cart          " "cart-service"             8002 "36"   # cian
start_service "order         " "order-service"            8003 "35"   # magenta
start_service "recommendation" "recommendation-service"   8004 "34"   # azul
start_service "frontend      " "frontend"                 8000 "32"   # verde

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Abre http://localhost:8000 en tu browser"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Ctrl+C para detener todos los servicios"
echo ""

# Esperar a que todos los procesos hijos terminen (o Ctrl+C)
trap "echo ''; echo 'Deteniendo todos los servicios...'; kill 0" SIGINT SIGTERM
wait
