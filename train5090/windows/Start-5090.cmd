@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title Mochi - RTX 5090
set "job="
set "dest="
set "opts=-o StrictHostKeyChecking=yes -o ForwardAgent=no -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=6"
set "interactive=yes"
if /i "%~1"=="--batch" set "interactive=no"
if "%interactive%"=="no" set "opts=%opts% -o BatchMode=yes"
set "expected=ba50a22ce59b7c239f43ed499ace000a120aca898fc217af60af371629f3fc5b"
set "runner=7c16cbc2e3844272ed2f6a5d10d2ba864782efe73938be7b787f881bf40c9d72"
set "sshbin=%SystemRoot%\System32\OpenSSH\ssh.exe"
set "scpbin=%SystemRoot%\System32\OpenSSH\scp.exe"
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%sshbin%" for %%I in (ssh.exe) do set "sshbin=%%~$PATH:I"
if not exist "%scpbin%" for %%I in (scp.exe) do set "scpbin=%%~$PATH:I"
if not exist "%sshbin%" goto noTools
if not exist "%scpbin%" goto noTools
if not exist "%ps%" goto noTools
pushd "%~dp0" || goto noFolder
echo [1/4] Verify  检查训练包和启动脚本
if not exist "payload.tar.gz" goto broken
if not exist "remote.sh" goto broken
"%ps%" -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-FileHash -Algorithm SHA256 -LiteralPath 'payload.tar.gz').Hash -ne $env:expected -or (Get-FileHash -Algorithm SHA256 -LiteralPath 'remote.sh').Hash -ne $env:runner) {exit 1}"
if not "%errorlevel%"=="0" goto broken
set "uid="
for /f "delims=" %%G in ('%ps% -NoLogo -NoProfile -NonInteractive -Command "[Guid]::NewGuid().ToString('N')"') do set "uid=%%G"
if not defined uid goto localFail
set "job=mochi-5090-%uid%"
mkdir "%job%"
if not "%errorlevel%"=="0" goto localFail
echo [2/4] SSH + GPU  通过 Windows 已配置的 gpu5090 检查显卡，创建独立目录
"%sshbin%" -T %opts% gpu5090 "set -e; cd ~; umask 077; nvidia-smi -L; nvidia-smi --query-gpu=name --format=csv,noheader | grep -F 'RTX 5090'; mkdir -m 700 '%job%'; touch '%job%/.mochi-job'"
if not "%errorlevel%"=="0" goto noServer
set "dest=gpu5090:%job%"
echo 服务器目录为 %dest%
> "%job%\recovery.txt" echo scp.exe -r %dest%/output .
echo [3/4] Upload + train  上传公开训练数据和代码，训练完成前请保持网络连接并关闭自动休眠
"%scpbin%" %opts% payload.tar.gz "%dest%/payload.tar.gz"
if not "%errorlevel%"=="0" goto uploadFail
"%sshbin%" -T %opts% gpu5090 "bash -s -- %job% %expected%" < "remote.sh"
if not "%errorlevel%"=="0" goto runFail
echo [4/4] Download  下载模型和逐句结果
"%scpbin%" %opts% -r "%dest%/output" "%job%"
if not "%errorlevel%"=="0" goto downloadFail
if not exist "%job%\output\results.json" goto downloadFail
if not exist "%job%\output\paired.csv" goto downloadFail
if not exist "%job%\output\candidate.pt" goto downloadFail
echo 已完成。实验结果保存在
echo "%CD%\%job%\output"
echo 请查看 results.json 和 paired.csv。候选参数未自动部署。
echo 租用设备请留意计费，本程序不会关闭服务器。
popd
if "%interactive%"=="yes" pause
exit /b 0

:noTools
echo 未找到 Windows OpenSSH 或 Windows PowerShell。请检查系统可选功能及终端环境。
if "%interactive%"=="yes" pause
exit /b 1
:noFolder
echo 请先将完整的 ZIP 解压至可写目录。
if "%interactive%"=="yes" pause
exit /b 1
:broken
echo 校验未通过。请重新解压完整的下载包，保留同一目录下的文件。
goto failed
:localFail
echo 无法创建本地任务目录。请检查可写权限与 PowerShell。
goto failed
:noServer
echo 连接、显卡检查或任务目录创建失败，尚未上传训练包。
echo 请在 Windows 终端运行 ssh gpu5090 nvidia-smi 验证现有连接及设备。
goto failed
:uploadFail
echo 上传没有完成。请核查上面的 SCP 报错。
goto failed
:runFail
echo 远端任务报错或连接中断。请先查看服务器上的 train.log，避免重复启动。
goto failed
:downloadFail
echo 结果回传未完成。请检查服务器输出及本地剩余磁盘空间。
goto failed
:failed
if defined dest echo 任务目录为 %dest%
if defined dest echo 远端完成后，可在该任务的本地文件夹中按 recovery.txt 取回结果。
popd
if "%interactive%"=="yes" pause
exit /b 1
