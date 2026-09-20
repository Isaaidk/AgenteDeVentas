#!/usr/bin/env bash
#
# Verificacion base del repositorio AgenteDeVentas (fase 0).
#
# Ejecuta, en un solo comando:
#   1. Valida la composicion de Docker Compose.
#   2. Ejecuta `pytest` en cada servicio que tenga tests propios (`src/test_*.py`).
#
# Uso:
#   bash scripts/verificar.sh
#
# Codigo de salida: 0 si todo pasa; 1 si algo falla.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$RAIZ" || exit 1

fallos=0
servicios_con_tests=0

titulo() { printf '\n== %s ==\n' "$1"; }
ok()     { printf '  OK     %s\n' "$1"; }
fallo()  { printf '  FALLO  %s\n' "$1"; fallos=$((fallos + 1)); }

if [[ ! -f docker-compose.yml ]]; then
  printf 'No se encontro docker-compose.yml en %s\n' "$RAIZ" >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  printf 'AVISO: no hay .env. Los servicios con variables obligatorias (POSTGRES_PASSWORD, JWT_SECRET_KEY) fallaran.\n'
fi

titulo "1/2 Composicion de Docker Compose"
if docker compose config >/dev/null 2>&1; then
  ok "docker compose config"
else
  fallo "docker compose config"
  docker compose config 2>&1 | tail -n 20
fi

titulo "2/2 Tests por servicio"

# Se listan los servicios reales de la composicion y se ejecutan los tests de
# los que los tengan, sin listar servicios a mano.
servicios=()
mapfile -t servicios < <(docker compose config --services 2>/dev/null | sort)

for servicio in "${servicios[@]}"; do
  [[ -z "$servicio" ]] && continue

  if ! compgen -G "Servicios/$servicio/src/test_*.py" >/dev/null; then
    continue
  fi

  servicios_con_tests=$((servicios_con_tests + 1))
  # `--build` es obligatorio: sin el, `docker compose run` reutiliza la imagen
  # existente y se validaria codigo viejo (falso verde).
  printf '     $ docker compose run --rm --build --no-deps %s pytest -q\n' "$servicio"
  if docker compose run --rm --build --no-deps "$servicio" pytest -q; then
    ok "pytest en $servicio"
  else
    fallo "pytest en $servicio"
  fi
done

if [[ $servicios_con_tests -eq 0 ]]; then
  fallo "ningun servicio tiene tests en Servicios/<servicio>/src/test_*.py"
fi

titulo "Resumen"
printf '  Servicios con tests ejecutados: %d\n' "$servicios_con_tests"
printf '  Fallos: %d\n' "$fallos"

if [[ $fallos -eq 0 ]]; then
  printf '  Resultado: OK\n'
  exit 0
fi

printf '  Resultado: FALLO\n'
exit 1
