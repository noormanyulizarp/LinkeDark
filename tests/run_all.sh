#!/usr/bin/env bash
# LinkeDark — menjalankan seluruh rangkaian uji (5 lapis).
#
# Prasyarat:
#   python3 -m pip install -r tests/requirements.txt
#   python3 -m playwright install chromium
#   Node.js >= 18 (untuk unit test dan pemeriksaan sintaks)
set -u
cd "$(dirname "$0")/.."

FAILED=0
run() {
  # run <nomor> <nama> <perintah...>
  local num="$1"; shift
  local name="$1"; shift
  echo
  echo "===== [$num/5] $name ====="
  "$@" || FAILED=1
}

run 1 "Validasi statis"         python3 tests/static.test.py
run 2 "Unit test (Node)"        node    tests/unit/shared.test.js
run 3 "Integrasi mock"          python3 tests/integration.test.py
run 4 "Audit gaya glass"        python3 tests/glass.test.py
run 5 "E2E extension asli"      python3 tests/e2e.test.py

echo
if [ "$FAILED" -eq 0 ]; then
  echo "SEMUA LAPISAN UJI LULUS"
else
  echo "ADA LAPISAN YANG GAGAL — periksa output di atas."
fi
exit $FAILED
