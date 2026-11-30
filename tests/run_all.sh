#!/usr/bin/env bash
# LinkeDark — run the full test suite (5 layers).
#
# Prerequisites:
#   python3 -m pip install -r tests/requirements.txt
#   python3 -m playwright install chromium
#   Node.js >= 18 (for the unit tests and syntax checks)
set -u
cd "$(dirname "$0")/.."

FAILED=0
run() {
  # run <number> <name> <command...>
  local num="$1"; shift
  local name="$1"; shift
  echo
  echo "===== [$num/5] $name ====="
  "$@" || FAILED=1
}

run 1 "Static validation"      python3 tests/static.test.py
run 2 "Unit tests (Node)"      node    tests/unit/shared.test.js
run 3 "Integration (mock)"     python3 tests/integration.test.py
run 4 "Glass style audit"      python3 tests/glass.test.py
run 5 "E2E (real extension)"   python3 tests/e2e.test.py

echo
if [ "$FAILED" -eq 0 ]; then
  echo "ALL TEST LAYERS PASSED"
else
  echo "SOME TEST LAYERS FAILED — check the output above."
fi
exit $FAILED
