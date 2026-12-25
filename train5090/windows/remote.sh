#!/usr/bin/env bash
# Linux 端从标准输入运行。任务目录由客户端预先建立，脚本不会重用已启动的任务。
set -euo pipefail
umask 077

fail() {
    printf '默词启动失败。%s\n' "$1" >&2
    exit 1
}

[[ $# == 2 && $1 =~ ^mochi-5090-[0-9a-f]{32}$ && $2 =~ ^[0-9a-fA-F]{64}$ ]] || fail '任务名或校验值格式不正确。'
[[ -n ${HOME:-} && $HOME == /* ]] || fail '找不到服务器用户的主目录。'
[[ -d "$HOME/$1" && ! -L "$HOME/$1" && -O "$HOME/$1" ]] || fail '找不到本次任务目录。'
cd -P -- "$HOME/$1" || fail '无法进入任务目录。'
[[ -f .mochi-job && ! -L .mochi-job && ! -s .mochi-job && -O .mochi-job ]] || fail '任务标记无效。'
[[ -f payload.tar.gz && ! -L payload.tar.gz && -s payload.tar.gz ]] || fail '训练包未上传或不完整。'
[[ ! -e output && ! -L output ]] || fail '已有输出，请使用新的任务目录。'

printf '正在校验 %s 下的训练包。\n' "$PWD"
printf '%s  payload.tar.gz\n' "$2" | sha256sum --check - || fail '校验失败，请重新上传原包。'

cards=$(nvidia-smi --query-gpu=uuid,name,memory.free --format=csv,noheader,nounits) || fail '无法查询 NVIDIA 显卡，请检查驱动。'
device=$(printf '%s\n' "$cards" | awk -F', *' '
    $1 ~ /^GPU-[A-Fa-f0-9-]+$/ && $2 ~ /RTX 5090/ && $3+0 > best {
        pick=$1
        best=$3+0
    }
    END {print pick}')
[[ -n "$device" ]] || fail '未检测到有空闲显存的 RTX 5090。'
if [[ ${CUDA_VISIBLE_DEVICES+x} == x ]]; then
    [[ -n "$CUDA_VISIBLE_DEVICES" && "$CUDA_VISIBLE_DEVICES" != -1 ]] || fail '服务器当前未分配可见的 CUDA 设备。'
    echo '保留服务器分配的可见 GPU，训练脚本将检查第一块可见设备。'
else
    export CUDA_VISIBLE_DEVICES="$device"
    echo '已选择空闲显存最多的 RTX 5090。'
fi

# 不删除任务锁，防止重复执行及意外覆盖以前的输出。
mkdir -m 700 .mochi-started || fail '无法独占此任务，请检查任务是否已经启动。'
tar --no-same-owner --no-same-permissions --keep-old-files -xzf payload.tar.gz || fail '解压失败，请使用新的空目录和完整训练包。'
[[ -f train.sh && ! -L train.sh ]] || fail '训练脚本缺失。'
echo '开始训练。请保持终端与网络连接。'
bash train.sh </dev/null || fail '训练未完成，请检查上方错误和本任务的 train.log。'
[[ -d output && ! -L output ]] || fail '未找到有效的 output 目录。'
printf '训练结束，远端结果位于 %s/output\n' "$PWD"
