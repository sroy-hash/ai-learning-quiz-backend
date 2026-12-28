"""Writes the OpenAPI file the frontend uses for its mock server and generated client.

Run on every merge to main:  JWT_SECRET=x python -m scripts.export_openapi [output_path]
"""

import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
    target.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n")
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
