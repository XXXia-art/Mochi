"""Optional public GRID subset download, only for reproducing the benchmark."""

import subprocess
import sys
from pathlib import Path

target = Path(sys.argv[1])
target.mkdir(parents=True, exist_ok=True)
base = "https://huggingface.co/datasets/wissemkarous/lipreading/resolve/main/Data/data/"
for name in Path(__file__).with_name("grid-files.txt").read_text().splitlines():
    for rel in [f"alignments/s1/{name}.align", f"s1/{name}.mpg"]:
        out = target / Path(rel).name
        if not out.exists():
            tmp = out.with_suffix(".partial")
            subprocess.run(
                [
                    "curl",
                    "-fLsS",
                    "--retry",
                    "2",
                    "--max-time",
                    "30",
                    base + rel,
                    "-o",
                    str(tmp),
                ],
                check=True,
            )
            tmp.replace(out)
