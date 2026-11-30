"""Put the kit's scripts on the import path for the tests."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "dino-ai"
SCRIPTS = PLUGIN / "scripts"
SKILLS = PLUGIN / "skills"

for path in (SCRIPTS, SCRIPTS / "router"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
