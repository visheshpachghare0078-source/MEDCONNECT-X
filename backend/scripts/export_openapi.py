"""Write or check the versioned FastAPI OpenAPI contract snapshot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if the committed contract snapshot differs from the current API",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "openapi.json",
    )
    args = parser.parse_args()

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.main import app

    fastapi_app = app.app
    rendered = json.dumps(fastapi_app.openapi(), indent=2, sort_keys=True) + "\n"
    if args.check:
        try:
            current = args.output.read_text(encoding="utf-8")
        except FileNotFoundError:
            print(f"OpenAPI snapshot is missing: {args.output}", file=sys.stderr)
            return 1
        if current != rendered:
            print(
                "OpenAPI snapshot is stale. Regenerate it with "
                "`python scripts/export_openapi.py` and review the diff.",
                file=sys.stderr,
            )
            return 1
        print(f"OpenAPI snapshot is current: {args.output}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote OpenAPI snapshot: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
