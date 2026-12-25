# 默词 Mochi · 普通话唇读实验包

本版研究从嘴部画面识别汉字。可以直接读没登记过的句子，也能在给定的中文口令表里选候选。自由听写的字错误率还很高，所有文字都要核对。**公开评测用的是正常讲话视频的画面。真正闭声默念的表现，要用你自己的样本测。** 分组和结果见 [评估报告](REPORT.md)。

此包跟旧版浏览器口型模板工具独立，不修改旧数据。只做本机识别与评估，不连接麦克风，不自动发送文字。使用前请阅读 [研究用途及许可](NOTICE.md)。

## 最快的起点

想先录样本，直接在电脑上用新版 Chrome 或 Edge 打开 `Mochi-Silent.html`。本页包含离线定位组件，不需要 Python，也不负责听写。浏览器若不允许从文件使用摄像头，可以在解压目录运行 `python collect.py`，按终端提示打开本机页面。这个备用入口只用 Python 标准库。

1. 选择光线均匀的位置，只让自己入镜。脸朝前，摄像头大致与眼睛等高。
2. 看清原句再开始采集，自然地动嘴，保持不发声。不要夸张口型。每句最多 7 秒，结束后核对灰度回放。念错、嘴唇出框或画面模糊时重录。
3. 前 8 句是快速检查，包括 4 句学习、2 句验证、2 句测试。完整 26 句包括 12 句学习、4 句验证、10 句测试。短测只有两句考试，不能据此判断长期效果。
4. 点击「导出样本包」。把 `mochi-silent.zip` 放到本目录，或在下面的命令里改成实际路径。只要页面没刷新，可以继续补齐 26 句并重新导出。样本留在本机即可。

## 在本机评分

准备 64 位 Python 3.11 或 3.12。在解压后的文件夹打开终端，运行下方命令。Windows 可将 `python` 换成 `py -3.12`，macOS 或 Linux 可用 `python3.12`。

```sh
python start.py --samples mochi-silent.zip --out personal.pt
```

首次启动会在本目录创建独立的 `.venv`，联网安装 CPU 依赖，下载约 1.14 GB 的公开模型资源并验证 SHA-256。建议留出 4 GB 以上磁盘空间。模型不会随这个 ZIP 重新分发。安装好后可以加 `--offline` 跳过安装和下载。

评分器先把测试画面保留在内存里。学习只用学习组，选轮次只用验证组，最后对同一批新句比较原模型和个人模型。命令行显示字错误率、全对句数、保守标字的覆盖数和对齐正确数。字错误率越低越好，出现插入错误时可能超过 100%。需要只含汇总的 JSON 时，先准备好环境，再运行 `python start.py --offline --samples mochi-silent.zip > scores.json`。画面和逐句文本不会写入这份汇总。

只有验证组的直接解码字错误数严格下降时，才会保存指定的个人参数。输出文件不得已存在。**验证改善不保证真实输入改善。** 看独立测试的字错误率和整句全对数，再决定是否使用个人文件。若没有生成文件，可直接使用原模型。不要用同一批测试句反复调参后再当作新题。

## 直接用摄像头识别

要同时试用本地千问的选句和改字建议，请按[纠错实验说明](../lm25/README.md)配置模型并运行 `run.py lab --llm 模型路径`。识别单个视频用 `run.py read 视频路径 --llm 模型路径`。纠错默认关闭，开启后仍保留视觉原文。

如只想试识别，可以跳过单独的采样页。

```sh
python start.py
```

浏览器打开终端显示的地址，默认是 `http://127.0.0.1:17624/`。实验台只监听本机。用完建议按 Ctrl+C 退出服务。以下命令分别用于加载已有个人文件，以及独立尝试较长校准。

```sh
python start.py --offline --adapter personal.pt
python start.py --offline --epochs 15
```

- **自由听写**直接预测汉字。看完整候选，再看「证据较强」一行。方框表示该处缺少足够支持，保留的字同样可能出错。模型可能漏掉整段文字，方框不能显示所有漏字。
- **限定口令**只在所填列表中匹配，一行一句。默认 16 句，可编辑。中英文混读和数字请改写为实际念出的汉字。遇到同音项会要求核对。建议选长度、唇形差别大的短语。此模式固定使用原模型，个人校准只用于自由听写。
- **个人校准**可选择「使用引导练习」。每句做完口型，确认实际默念和原句一致后再录入。验证阶段默认最多 5 轮，另可选 15 轮。校准后重新打开摄像头，完成新句测试。进入测试会锁定本轮训练，可以保存只含计数、错误率及标字统计的 JSON。也支持手动输入原句并分组。
- 点击「清空本轮数据」会移除本轮内存数据并恢复启动时的个人模型状态。已下载文件要在本机另行管理。再次校准从原始视觉模型重新拟合个人层，不在旧个人层上继续训练。

## 已经有视频

先运行 `python start.py --prepare-only`。下列命令在 macOS 或 Linux 上使用 `.venv/bin/python`，在 Windows 上改用 `.venv\Scripts\python.exe`。模型目录默认是解压目录下的 `models`。也可设置 `MOCHI_MODELS` 或在子命令前指定 `--models`。

```sh
.venv/bin/python run.py check
.venv/bin/python run.py read my-video.mp4
.venv/bin/python run.py read my-video.mp4 --phrases phrases.txt
.venv/bin/python run.py read my-video.mp4 --adapter personal.pt
.venv/bin/python run.py calibrate learn.csv valid.csv --out my-session.pt
.venv/bin/python run.py evaluate unseen.csv
.venv/bin/python run.py evaluate unseen.csv --adapter my-session.pt
```

默认输入是单人正脸视频，每段不超过 30 秒，建议每句 2 至 5 秒、稳定 25 或 30 帧。只读取视频画面。若已有对齐的 96 × 96 灰度嘴部视频，可在 `read`、`calibrate`、`evaluate` 后加 `--aligned`，这会跳过人脸跟踪与动作检查。不要将普通方形自拍视频当作已对齐的嘴部画面。

清单是 UTF-8 CSV。每行的 `video` 路径相对该清单文件，原句写在 `text`。例如

```csv
video,text
recordings/a.mp4,帮我检查这一行
recordings/b.mp4,先保存当前进度
```

学习、验证、独立测试应分别使用不同的录像和原句。程序会在校准时检查学习和验证间的重复。单独运行评估命令时，请自行使用没有参与学习和选轮次的清单。打不开或无法定位的测试片段计作整句漏字。

## 隐私与环境

采样页只在浏览器内处理画面。导出包是未加密的 ZIP，包含 96 × 96 嘴部灰度序列、分组、帧数与练习原文。嘴部、牙齿、鼻尖等细节可能识别个人。没有语音、整脸视频或自动上传。请妥善保存样本和个人参数，尽量只分享不含画面的汇总结果。

本机实验台会将采集的 JPEG 画面经回环地址传给同一台电脑上的 Python 服务。服务只在内存中保留当前特征和标签，个人层会暂存于临时目录，导出的个人文件另存。预览时不发送帧给识别服务。只应在个人可信设备上运行，避免在多人共用的账户、远程转发或公开网络上提供此服务。

已用 Linux x86-64、Python 3.12 和 Chromium 测试。macOS 建议 Apple Silicon 和 macOS 13 或更新系统，Windows 建议 x64，尚未在这两类机器上实测。Linux 精简环境可能要补齐系统 OpenGL、EGL、GLES 与 PortAudio 运行库。例如 Debian 或 Ubuntu 显示缺少 `libGLESv2.so.2` 时，对应的包名是 `libgles2`。如摄像头权限被拒绝，检查当前页面权限和相机占用。跟踪不连续时关闭占用较高的程序并重录。断网前先运行 `--prepare-only`。

## 验证与复现

```sh
.venv/bin/python -m unittest discover -s tests -v
MOCHI_TEST_MODELS=models .venv/bin/python -m unittest discover -s tests -v
```

第一行执行不需要真实权重的测试。第二行在 macOS 或 Linux 上另启用真实模型检查。Windows 可先在终端设置同名环境变量。独立数据评测方法见 [评估报告](REPORT.md)。源代码不包含学术语料。

要重建离线采样页，先准备好模型，使用 Node.js 22.12 或更新版本，在 `collector` 目录运行 `npm ci`、`npm test`、`npm run build`。构建不需要任何个人录像。
