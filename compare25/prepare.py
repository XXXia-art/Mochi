"""Fetch the pinned VSR baseline and model resources. Does not retrieve videos."""

import sys
import subprocess as sp
from run_all import VSR, HERE

sys.path.insert(0, str(HERE.parent / "mochi_zh"))
from mochi.resources import setup

if __name__ == "__main__":
    repo = HERE / "official"
    if not repo.exists():
        sp.run(
            [
                "git",
                "clone",
                "--no-checkout",
                "https://github.com/liu12366262626/CNVSRC2025.git",
                str(repo),
            ],
            check=True,
        )
        sp.run(["git", "-C", str(repo), "checkout", "--detach", VSR], check=True)
    if (
        sp.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
        != VSR
    ):
        raise SystemExit(
            "Unexpected existing official/ checkout. Use a separate fresh directory."
        )
    setup(HERE.parent / "mochi_zh" / "models")
