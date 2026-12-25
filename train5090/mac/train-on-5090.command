#!/bin/bash
# macOS Bash 3.2. 使用本机 OpenSSH 已配置的 gpu5090，私钥始终由 SSH 管理。
set -euo pipefail
umask 077
cd -P "$(dirname "$0")"
if [ ! -f payload.tar.gz ]; then cd ../windows; fi
job=''
report_failure() {
    if [ "$1" -ne 0 ]; then
        echo '启动、训练或回传未完成，请查看上方出错的步骤。' >&2
        if [ -n "$job" ]; then
            printf '服务器上的任务目录为 gpu5090:~/%s，请先检查运行状态再决定是否重试。\n' "$job" >&2
        fi
    fi
}
trap 'report_failure "$?"' EXIT

echo '1/4  核对本地训练包'
expected=$(awk 'NR==1 {print $1}' payload.sha256)
digest=$(shasum -a 256 payload.tar.gz)
if ! [[ "$expected" =~ ^[0-9a-f]{64}$ ]] || [ "${digest%% *}" != "$expected" ]; then
    echo '本地训练包校验失败，已停止。请重新解压完整的原包。' >&2
    exit 1
fi

echo '2/4  通过本机 SSH 检查 gpu5090'
# 仅在 GPU 确认后创建全新目录。保留服务商已有的 CUDA 设备分配。
response=$(ssh gpu5090 'bash -s' <<'REMOTE'
set -euo pipefail
umask 077
cd "$HOME"
cards=$(nvidia-smi --query-gpu=uuid,name,memory.free --format=csv,noheader,nounits)
printf '%s\n' "$cards" >&2
device=$(printf '%s\n' "$cards" | awk -F', *' '
    $1 ~ /^GPU-[A-Fa-f0-9-]+$/ && $2 ~ /RTX 5090/ && $3+0 > best {
        pick=$1
        best=$3+0
    }
    END {print pick}')
if [ -z "$device" ]; then
    echo '没有检测到具备空闲显存的 RTX 5090，已停止。' >&2
    exit 1
fi
dir=$(mktemp -d mochi-5090.XXXXXXXXXX)
printf '%s\n' "$device" > "$dir/.device-uuid"
printf '%s\n' "$dir"
REMOTE
)
name=${response##*$'\n'}
if ! [[ "$name" =~ ^mochi-5090\.[a-zA-Z0-9]{10}$ ]]; then
    echo '服务器没有返回有效任务目录，已停止。' >&2
    exit 1
fi
job=$name
printf '3/4  上传至 gpu5090:~/%s，复核后开始训练。训练完成前请保持终端和网络连接。\n' "$job"
scp payload.tar.gz "gpu5090:$job/payload.tar.gz"
ssh gpu5090 "bash -s -- '$job' '$expected'" <<'REMOTE'
set -euo pipefail
umask 077
cd "$HOME/$1"
printf '%s  payload.tar.gz\n' "$2" | sha256sum --check -
if [ "${CUDA_VISIBLE_DEVICES+x}" != 'x' ]; then
    CUDA_VISIBLE_DEVICES=$(cat .device-uuid)
    export CUDA_VISIBLE_DEVICES
fi
tar --no-same-owner -xzf payload.tar.gz
bash train.sh </dev/null
if [ ! -d output ] || [ -L output ]; then
    echo '训练脚本结束，但没有生成有效的 output 目录。' >&2
    exit 1
fi
REMOTE

echo '4/4  回传本次训练结果'
result=$(mktemp -d "$HOME/Mochi-Results.XXXXXXXXXX")
scp -r "gpu5090:$job/output" "$result/"
test -d "$result/output"
printf '本机结果保存至 %s/output\n服务器任务保留在 gpu5090:~/%s\n' "$result" "$job"
