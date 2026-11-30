#!/usr/bin/env bash
# Run the kit's tests (macOS, Linux, Git Bash). They use the Python standard
# library only, call no network, and need no Paradime account.
#
#   bash tests/run-tests.sh            run everything
#   bash tests/run-tests.sh --verbose  name each test
set -euo pipefail

cd "$(dirname "$0")"

PYTHON=""
for candidate in python3 python python3.13 python3.12 python3.11; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
    PYTHON="$candidate"
    break
  fi
done
if [[ -z "$PYTHON" ]]; then
  echo "Python 3.11 or later is required to run the tests." >&2
  exit 127
fi

ARGS=()
if [[ "${1:-}" == "--verbose" ]]; then ARGS+=(-v); fi

"$PYTHON" -m unittest discover -s . -p 'test_*.py' "${ARGS[@]+"${ARGS[@]}"}"

if command -v node >/dev/null 2>&1; then
  node --check ../bin/install.mjs
fi
bash -n ../install.sh
bash -n ../plugins/dino-ai/scripts/run_python.sh
echo "All checks passed."
