#!/bin/sh
set -u
CDPATH=''
cd -- "$(dirname -- "$0")" || exit 1
# Finder may not inherit the user's interactive PATH.
if [ "$(uname -s)" = Darwin ]; then
    PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/3.12/bin:/Library/Frameworks/Python.framework/Versions/3.11/bin:$PATH"
    export PATH
fi
for py in python3.12 python3.11 python3 python; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys;sys.exit(sys.version_info[:2] not in ((3,11),(3,12)) or sys.maxsize<2**32)' >/dev/null 2>&1; then
        "$py" -X utf8 launch.py "$@"
        rc=$?
        if [ "$rc" -ne 0 ] && [ -t 0 ]; then
            printf '启动失败，请检查上方信息。按回车键退出。\n'
            read -r line || :
        fi
        exit "$rc"
    fi
done
printf '需要 64 位 Python 3.11 或 3.12。请先安装，或在本目录使用对应版本运行 launch.py。\n'
if [ -t 0 ]; then
    printf '按回车键退出。\n'
    read -r line || :
fi
exit 2
