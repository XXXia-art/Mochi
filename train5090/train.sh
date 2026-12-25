#!/usr/bin/env bash
set -euo pipefail
umask 077
cd -P "$(dirname "$0")"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1
unset PYTHONPATH
if [[ -e output ]]; then
  echo '本目录已存在 output，停止以保留已有结果。请使用新任务目录。' >&2
  exit 1
fi
if ! command -v nvidia-smi >/dev/null || ! nvidia-smi --query-gpu=name --format=csv,noheader | grep -q 'RTX 5090'; then
  echo '服务器未检测到 RTX 5090，未安装依赖或开始训练。' >&2
  exit 1
fi
base=${MOCHI_PYTHON:-python3}
"$base" -c 'import sys
if not (3,10) <= sys.version_info[:2] <= (3,13):
    raise SystemExit("需要 Linux Python 3.10 至 3.13。可用 MOCHI_PYTHON 指定解释器。")'
cuda_check() {
  "$1" - <<'PY'
import torch
if not torch.cuda.is_available() or "RTX 5090" not in torch.cuda.get_device_name(0):
    raise SystemExit("当前环境的第一块可见设备需为可用的 RTX 5090。")
a = torch.ones((16,16), device="cuda", requires_grad=True)
(a @ a).sum().backward()
torch.cuda.synchronize()
if not (a.grad == 32).all().item():
    raise SystemExit("CUDA 运算检查失败")
print("GPU 自检通过", torch.cuda.get_device_name(0), torch.cuda.get_device_capability(0),
      "PyTorch", torch.__version__, "CUDA", torch.version.cuda)
PY
}
py="$base"
if ! cuda_check "$py"; then
  echo '当前 Python 的 CUDA 自检未通过，将在新任务的虚拟环境中安装 CUDA 12.8 版 PyTorch。'
  "$base" -m venv .venv
  py="$PWD/.venv/bin/python"
  "$py" -m pip install --index-url https://download.pytorch.org/whl/cu128 'torch==2.7.1'
  cuda_check "$py"
fi
if ! "$py" -c 'import cv2, numpy, certifi'; then
  if [[ "$py" == "$base" ]]; then
    "$base" -m venv --system-site-packages .venv
    py="$PWD/.venv/bin/python"
    # venv 不能继承部分已有的虚拟环境，必要时单独安装 PyTorch。
    if ! cuda_check "$py"; then
      "$py" -m pip install --index-url https://download.pytorch.org/whl/cu128 'torch==2.7.1'
    fi
  fi
  "$py" -m pip install 'numpy>=1.26,<2.3' 'opencv-python-headless==4.11.0.86' certifi
fi
cuda_check "$py"
"$py" -c 'import cv2,numpy'
models=${MOCHI_MODELS:-"$PWD/models"}
"$py" -u train.py --device cuda --models "$models" \
  ${MOCHI_MODELS:+"--offline"} 2>&1 | tee train.log
test -s output/paired.csv
test -s output/candidate.pt
test -s output/results.json
cp train.log output/train.log
