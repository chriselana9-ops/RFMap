#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RFMAP_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Ensure user-local binaries (e.g., rtl_power_fftw) are on PATH
export PATH="$HOME/.local/bin:$PATH"

UI_PORT="${RFMAP_UI_PORT:-8080}"
API_PORT="${RFMAP_API_PORT:-9200}"
PIDS=()

cleanup() {
    for pid in "${PIDS[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
}
trap cleanup EXIT INT TERM

if [ -f "$RFMAP_DIR/data/rfmap.sqlite" ] && [ -f "$RFMAP_DIR/core/vendor/autoload.php" ]; then
    php "$RFMAP_DIR/core/rfmap.php" &
    PIDS+=($!)
else
    echo "Note: Skipping core/rfmap.php (run Composer install and Phinx migrate first to enable scanning)."
fi

if [ -f "$RFMAP_DIR/webservices/vendor/autoload.php" ] && [ -f "$RFMAP_DIR/phinx.yml" ]; then
    php -S "0.0.0.0:${API_PORT}" -t "$RFMAP_DIR/webservices" &
    PIDS+=($!)
else
    echo "Note: Skipping webservices on :${API_PORT} (run Composer install in webservices/ and copy phinx.yml.dist to phinx.yml)."
fi

php -S "0.0.0.0:${UI_PORT}" -t "$RFMAP_DIR/ui" &
PIDS+=($!)

URL="http://localhost:${UI_PORT}"
echo "RFMap UI running at $URL (press Ctrl+C to stop)"

sleep 1
if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 || true
elif command -v open >/dev/null 2>&1; then
    open "$URL" >/dev/null 2>&1 || true
fi

wait "${PIDS[@]}"
