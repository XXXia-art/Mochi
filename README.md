# 默词 Mochi · Windows 版 Codex 项目

默词尝试用普通摄像头把中文口型转为文字。默认网页支持选择摄像头、导入视频、回放裁剪后的嘴部画面、自由听写和限定口令。识别发生在采集结束后，仍需人工核对。尚未接入 Windows 系统输入法或 Codex 的语音接口。

## 在 Windows 接着开发

1. 右键压缩包，选择「全部解压」。建议把项目放在较短的可写路径，例如 `D:\Mochi`。不要在 ZIP 预览窗口里运行。
2. 打开 Windows 上的 Codex，使用「打开文件夹」或「添加项目」，选择同时含有本文件、[AGENTS.md](AGENTS.md) 和 `Start-Mochi.cmd` 的 **Mochi** 根目录。无需先创建 GitHub 仓库。
3. 在新会话中发送下面这段话。项目内已经写入实验记录，新的 Codex 会话不需要之前的聊天内容。

> 请先阅读 README.md、AGENTS.md 和 train5090/protocol.md，运行 check_project.py 做离线核验，确认 Windows 开发环境和网页可用。接下来重点提高陌生用户、未登记新句的中文自由唇读能力。保留低 CPU 的纯视觉默认配置。先汇报基线和现状，暂不启动远程训练。

## 先体验

| 想做什么 | 入口 |
|---|---|
| 直接看对比结果，无需安装 | [60 句自由识别逐句报告](train5090/pilot/Mochi-free-speech.html) |
| 只录一句，离线裁出嘴部 | 双击 [单句采集页](trial/offline/Mochi-Capture.html)，识别导出的 ZIP 见 [网页说明](trial/README.md) |
| 试用最新网页 | 在文件资源管理器双击 `Start-Mochi.cmd`，保留命令窗口，浏览器会打开本机网址 |
| 做个人校准或新句自测 | 双击 `mochi_zh\start-windows.cmd`。也可以用 [26 句采集页](mochi_zh/Mochi-Silent.html) 录制，详见 [实验台文档](mochi_zh/README.md) |
| 从 Windows 手动发起 5090 训练 | [先读训练说明](train5090/README.md)，确认目标服务器和计费后使用 `train5090\windows\Start-5090.cmd` |

本机识别需要 **64 位 Python 3.12 或 3.11**。首次启动联网安装 CPU 版 PyTorch、OpenCV、MediaPipe 等，下载并核验约 1.14 GB 的 CNVSRC2025 模型资源。建议预留 6 GB 以上磁盘空间。无需安装本地大语言模型、CUDA 或 Node.js。摄像头使用 Edge 或 Chrome。若没有弹出浏览器，复制终端显示的本机地址。可先点公开示例测试。若误连手机，刷新设备列表，选择集成摄像头。按 Ctrl+C 结束服务。

双击入口会自动选取空闲端口。若需固定到 3000 端口，可在根目录开 PowerShell 执行以下命令。第二次运行可跳过第一条。使用 3.11 时将 `-3.12` 换成 `-3.11`。

```powershell
py -3.12 -X utf8 mochi_zh\start.py --prepare-only
.\mochi_zh\.venv\Scripts\python.exe -X utf8 trial\server.py --port 3000 --open
```

如果下载失败，先检查 Hugging Face、GitHub、PyPI 和 PyTorch 下载源的连通性。模型文件名、固定地址和校验值在 [resources.py](mochi_zh/mochi/resources.py)。也可以把同版本的权重以 `cn25.pth` 文件名放入 `mochi_zh\models`，把字表命名为 `char_units.txt`，再运行准备命令。附带的浏览器原型里已有经校验的人脸定位模型，主启动器会自动复用。

## 项目结构

- [trial](trial/README.md) 是最新网页，包含相机选择、浏览器裁剪、后端和测试。[mochi_zh](mochi_zh/README.md) 是纯视觉中文识别核心和个人校准实验台。网页服务只监听本机回环地址。
- [train5090](train5090/README.md) 包含预处理、样本清单及裁片、训练与评估源码、已生成的启动包和 CPU 试验结果。Windows 使用你已配置的 `ssh gpu5090`。训练与打开项目互相独立。
- [compare25](compare25/README.md) 是 CNVSRC2025 官方解码与默词同片复现。上游工程通过脚本按固定版本获取，原版复现建议另用 Linux 环境。[low_cpu](low_cpu/README.md) 保存线程和耗时对照。
- [silent48](silent48/README.md) 是另一套 48 句默读采集流程，包含 59 条公开研究标签、口令校验和申请草稿。各采集工具的 ZIP 格式与用途见对应说明。
- [prototype](prototype/README.md) 保存早期的个性化短语匹配及文本交接原型。[history](history/README.md) 保存 CNVSRC2023、Qwen3 纠错和早期研究。旧实现不会被默认调用。
- [无声数据调研](docs/Mochi-Silent-ZH-Sources.html)、[竞品调研](docs/Mochi-competitors.html)、[Chinese-LiPS 核查](docs/Chinese-LiPS-Mochi.md) 和 [早期评测报告](mochi_zh/REPORT.md) 可离线查看。

## 哪些结果已经验证

同一批正常发声去音轨的视频，10 人共 60 句、406 个参考字。没有候选句表或外部语言模型。CER 是替换、删除、插入总数除以参考总字数，越低越好。

| 路径 | CER | 整句全对 |
|---|---:|---:|
| 官方 predict.py | 45.81% | 9 / 60 |
| 默词默认解码 | 43.10% | 11 / 60 |
| CPU 实验适配层 | 37.19% | 15 / 60 |

CPU 试验冻结主模型，另用 60 段训练、10 段验证。测试中仅两位说话人未参与训练或验证，这两人的 12 句在适配前后 CER 均为 37.50%。试验文件 [candidate.pt](train5090/pilot/candidate.pt) 不会自动生效。**真正完全不发声时的自由听写准确率仍未知。** 尚无这台 Windows 笔记本或真实 5090 上的训练实测结果。

## 在 Codex 终端验收

第一条只使用 Python 标准库，校验公开样本、训练包、已保存的预测和试验参数，不下载模型或连接服务器。后续命令需已完成本机模型准备。样例文件是已对齐、无音轨的公开裁片。

```powershell
py -3.12 -X utf8 check_project.py
.\mochi_zh\.venv\Scripts\python.exe -X utf8 mochi_zh\run.py check
.\mochi_zh\.venv\Scripts\python.exe -X utf8 mochi_zh\run.py read train5090\sets\benchmark\Fhy_139.avi --aligned
.\mochi_zh\.venv\Scripts\python.exe -X utf8 mochi_zh\run.py read train5090\sets\benchmark\Fhy_139.avi --aligned --adapter train5090\pilot\candidate.pt
```

网页的前端构建方法见 [trial/README.md](trial/README.md)。修改识别器或训练源码后，按 [训练包说明](train5090/README.md) 重建载荷。原始交接文件的 SHA-256 清单在 `SHA256SUMS.txt`，开发修改后相应文件的校验值自然会改变。

## 使用边界

不含私人 SSH 密钥、登录凭据、受限 Chinese-LiPS 原始数据、用户录音录像、虚拟环境、下载缓存或大型外部权重。公开嘴部裁片来自 Jian Zhou (2025) 的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅选 normal 组，移除声音、对齐、转灰度并重采样。仅在参与者同意的前提下处理个人口型。个人样本、校准文件和私钥留在自己的受信任设备上。模型和上游代码限个人学习、非商业对照研究，详见 [声明](mochi_zh/NOTICE.md) 及 [原始许可](mochi_zh/CNVSRC-LICENSE.txt)。
