"""Run the offline experiment after downloading the separately licensed resources."""

from pathlib import Path
import os
import subprocess as sp
import json
import sys

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
VSR = "e5c4454016ba4eef9e586e77dd58e8981bb5c3e1"
env = dict(os.environ)
env.update(
    PYTHONPATH=os.pathsep.join(
        [
            str(HERE / "official/VSR"),
            str(HERE.parent / "mochi_zh"),
            env.get("PYTHONPATH", ""),
        ]
    ),
    PYTHONDONTWRITEBYTECODE="1",
    OMP_NUM_THREADS="2",
    MKL_NUM_THREADS="2",
    OPENBLAS_NUM_THREADS="1",
)


def run(*args, **kw):
    sp.run([sys.executable, "-u", *args], env=env, check=True, **kw)


def validate():
    if (
        sp.check_output(
            ["git", "-C", "official", "rev-parse", "HEAD"], text=True
        ).strip()
        != VSR
    ):
        raise ValueError("Wrong upstream version")
    sp.run(
        ["git", "-C", "official", "diff", "--exit-code", "HEAD", "--", "VSR"],
        check=True,
    )
    if Path("corpus/plan.csv").read_bytes() != Path("corpus/manifest.csv").read_bytes():
        raise ValueError("Missing clips. Finish python corpus/fetch.py first.")
    with Path("corpus/audit.json").open("w") as fp:
        run("corpus/audit.py", stdout=fp)
    if not json.loads(Path("corpus/audit.json").read_text(encoding="utf-8"))["complete"]:
        raise ValueError("Incomplete data, see audit.json")
    run("-c", "from mochi.resources import check; check('../mochi_zh/models')")


def main():
    validate()
    if len(sys.argv) > 1 and sys.argv[1:] == ["--check-only"]:
        return
    if Path("work").exists():
        raise SystemExit("Archive or rename the old work directory before a full run.")
    run("stream.py", "crop")
    if list(Path("work/roi").glob("*.failed")):
        raise RuntimeError("Tracking failed. No clips will be silently dropped.")
    run("stream.py", "official")
    run("compare.py")
    run("geometry.py")
    run("score.py")
    run("report.py")
    print("Finished. Open results/report.html")


if __name__ == "__main__":
    main()
