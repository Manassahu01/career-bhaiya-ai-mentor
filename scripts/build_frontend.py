"""Build and verify the React 18 + TypeScript Vite frontend (frontend/dist/).

Usage:
    python scripts/build_frontend.py          # run tsc --noEmit && vite build
    python scripts/build_frontend.py --check  # verify Vite source, config, and entry files exist
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
REQUIRED_FILES = (
    FRONTEND_DIR / "package.json",
    FRONTEND_DIR / "vite.config.ts",
    FRONTEND_DIR / "tsconfig.json",
    FRONTEND_DIR / "index.html",
    FRONTEND_DIR / "src" / "main.tsx",
    FRONTEND_DIR / "src" / "app" / "App.tsx",
    FRONTEND_DIR / "src" / "styles" / "tokens.css",
    FRONTEND_DIR / "src" / "styles" / "layout.css",
    FRONTEND_DIR / "src" / "styles" / "components.css",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or verify the Vite React TypeScript frontend.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify that the Vite frontend configuration and source layout are intact.",
    )
    args = parser.parse_args()

    if args.check:
        missing = [str(p.relative_to(ROOT)) for p in REQUIRED_FILES if not p.is_file()]
        if missing:
            raise SystemExit(f"Missing required frontend files: {', '.join(missing)}")
        print("Vite frontend source layout verified.")
        return

    npm_bin = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_bin:
        raise SystemExit("npm is required to build the React TypeScript frontend.")

    res = subprocess.run([npm_bin, "run", "build"], cwd=FRONTEND_DIR, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.returncode != 0:
        if res.stderr:
            print(res.stderr.strip(), file=sys.stderr)
        raise SystemExit(res.returncode)


if __name__ == "__main__":
    main()
