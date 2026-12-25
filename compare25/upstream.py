"""Run the original 2025 entrypoint. Hydra config composition is replaced by explicit paths."""

from pathlib import Path
import sys
from omegaconf import OmegaConf
from compat import predict
from mochi.resources import check


def config(run):
    root = Path("official/VSR").resolve()
    cfg = OmegaConf.load(root / "conf/test_cnvsrc-single.yaml")
    cfg.device = "cpu"
    cfg.code_root_dir = str(root)
    cfg.data_root_dir = str(Path("work").resolve()) + "/"
    cfg.filelist_csv = str(Path(f"work/{run}.csv").resolve())
    cfg.infer_ckpt_path = str(Path("../mochi_zh/models/cn25.pth").resolve())
    cfg.infer_path = str(Path(f"work/{run}.json").resolve())
    return cfg


if __name__ == "__main__":
    check("../mochi_zh/models")
    predict.main.__wrapped__(config(sys.argv[1]))
