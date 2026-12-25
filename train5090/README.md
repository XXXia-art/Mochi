# 默词 · RTX 5090 小样本训练

在 Windows PowerShell 中确认现有的 `ssh gpu5090 nvidia-smi` 能看到目标 RTX 5090，随后双击 `windows/Start-5090.cmd`。保留整个 Windows 子目录，保持电脑唤醒且连接正常。只通过系统 OpenSSH 使用本机配置，不需要将私钥放入项目。脚本新建服务器任务目录、校验上传内容、训练并回传结果。启动和故障排查见 [Windows 说明](windows/说明.txt)。Mac 可运行 `bash mac/train-on-5090.command`，共用 windows 下的载荷。任务结束不自动关机，请留意计费。

训练包包含 130 段公开的灰度嘴部视频和所需代码。服务器首次运行需下载约 1.14 GB 的 CNVSRC2025 权重和字表，依赖缺失时还会在独立环境安装 PyTorch 等组件。服务器需要 Linux、Python 3.10 至 3.13、兼容的 NVIDIA 驱动和足够磁盘空间。不会启动本地语言模型。

Windows 结果在 `windows/mochi-5090-任务编号/output/`。检查 `results.json` 中的设备、验证是否通过、回归集和未见说话人的字错误率，再看 `paired.csv`。候选适配层为 `candidate.pt`，不会自动部署。

## 现有结果

[pilot 同片报告](pilot/Mochi-free-speech.html) 和 [适配层](pilot/candidate.pt) 来自云端 CPU。原版、默词现版、适配后在 60 句上的字错误率分别为 45.81%、43.10%、37.19%。未参与训练和验证的两位说话人共 12 句，在适配前后均为 37.50%。未在真实 Windows 或远端 5090 验证。协议、样本归属和限制见 [protocol.md](protocol.md)。

## 修改和复核

在项目根目录使用 PowerShell。前两条只需 Python 标准库。第一条校验载荷与源文件，第二条在修改代码后重建 windows 下的载荷、校验文件和启动脚本。修改 Windows 启动流程应编辑 `windows/start.in`，重新生成后的 `Start-5090.cmd` 会覆盖旧文件。追加 `--export` 可导出两个独立启动包至 `train5090/dist`。

```powershell
py -3.12 train5090\bundle.py --check
py -3.12 train5090\bundle.py
```

本机准备好主程序环境和模型后，可选择复算 CPU 试验的历史报告或在新目录进行新一轮训练。报告程序使用 pilot 数据和 compare25 的官方逐句记录，会重新生成 pilot 的三版对照表、汇总和 HTML。训练程序不覆盖已有输出。

```powershell
.\mochi_zh\.venv\Scripts\python.exe train5090\report.py
.\mochi_zh\.venv\Scripts\python.exe train5090\train.py --device cpu --offline --out train5090\output-new
```

已打包的 `sets` 可直接用于训练。若需要从源视频重制，先参考 compare25 的说明生成回归组 ROI，另在装有 requests、FFmpeg、ffprobe、OpenCV 和 MediaPipe 的环境中依次运行 `corpus/fetch_new.py`、`corpus/crop_new.py` 和 `prepare.py`。重制数据写入 `reconstructed`，不会改动已分发的样本。

## 数据与许可

Jian Zhou (2025), [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。取 normal 组，移除声音、裁剪口部、转为灰度并重采样至每秒 25 帧和 96×96。题面提取汉字。表现不代表完全不发声的默念。模型限个人学习和非商业对照研究，详见主程序 NOTICE.md 和 CNVSRC-LICENSE.txt。
