#!/bin/sh
# Re-run every saved query through Paradime and replace the files in data/.
#
# This uses the Paradime API route: each query is checked by the kit's SQL
# guard and run by a DinoAI agent, which uses warehouse compute. It reads the
# Paradime API credentials from the environment or ~/.paradime/credentials.
# Those credentials belong to whoever runs this script; they are never copied
# into the app.
#
#   KIT=/path/to/dino-ai-kit ./refresh_data.sh
set -eu

: "${KIT:?Set KIT to the DinoAI Kit root (the folder that holds scripts/dataset.py)}"
cd "$(dirname "$0")"

found=0
for file in queries/*.sql; do
  [ -e "$file" ] || continue
  found=1
  name="$(basename "$file" .sql)"
  echo "Fetching $name" >&2
  python3 "$KIT/scripts/dataset.py" --dir . fetch --name "$name" --sql-file "$file" --limit "${ROW_LIMIT:-1000}"
done

if [ "$found" -eq 0 ]; then
  echo "No queries/*.sql files found." >&2
  exit 1
fi
python3 "$KIT/scripts/dataset.py" --dir . list
echo "Data refreshed. Run: npm run build (or restart npm run dev) so the app picks up the new files." >&2
