"""Write the backend OpenAPI schema to a file (used to generate @mp-scanner/shared-types).

    python3 infrastructure/scripts/export_openapi.py packages/shared-types/openapi.json

Runs the backend's own virtualenv (backend/.venv, created with `uv sync`).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
CODE = "import json, main; print(json.dumps(main.app.openapi(), indent=2, sort_keys=True))"


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json").resolve()
    python = BACKEND / ".venv" / "bin" / "python"
    env = {**os.environ, "MPS_LOG_LEVEL": "WARNING"}
    schema = subprocess.run(
        [str(python), "-c", CODE], cwd=BACKEND, env=env, check=True, capture_output=True, text=True
    ).stdout
    json.loads(schema)  # validate
    out.write_text(schema + "\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
