#!/usr/bin/env bash
# Find a Python 3 interpreter and run the given script with it, once.
# The probes read from /dev/null so the hook's stdin reaches the script intact.
is_python3() {
  "$@" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' </dev/null >/dev/null 2>&1
}

if is_python3 python3; then exec python3 -u "$@"; fi
if is_python3 python; then exec python -u "$@"; fi
for candidate in python3.13 python3.12 python3.11; do
  if is_python3 "$candidate"; then exec "$candidate" -u "$@"; fi
done
if command -v py >/dev/null 2>&1 && is_python3 py -3; then exec py -3 -u "$@"; fi

echo "The Paradime DinoAI Kit needs Python 3.11 or later on PATH (python3, python, python3.11 to python3.13, or py -3 on Windows)." >&2
exit 127
