"""Compatibility entry point to export both standalone packages."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "bundle.py"),
            "--export",
        ],
        check=True,
    )
