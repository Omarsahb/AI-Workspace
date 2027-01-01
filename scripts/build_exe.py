#!/usr/bin/env python
"""Build a standalone WB AI executable with PyInstaller."""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build WB AI standalone executable")
    parser.add_argument("--onedir", action="store_true", help="build folder distribution")
    parser.add_argument("--name", default="WB AI")
    args = parser.parse_args()

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller is not installed. Run: pip install pyinstaller")

    out = ROOT / "dist"
    if out.exists():
        shutil.rmtree(out)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name", args.name,
        "--distpath", str(out),
        "--specpath", str(ROOT / "pyinstaller"),
        str(ROOT / "wb_ai" / "__main__.py"),
    ]
    if args.onedir:
        cmd.append("--onedir")
    else:
        cmd.append("--onefile")

    print("Running:", " ".join(cmd))
    raise SystemExit(subprocess.call(cmd, cwd=ROOT))


if __name__ == "__main__":
    main()
