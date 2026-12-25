# 默词 · CNVSRC2023 摄像头前端

适用范围为 Phase 1 和 Phase 2 的前半段。基线仓库、官方中文权重、相机定位、嘴部对齐、自动切段及张量检查均可独立运行。代码沿用上游视觉网络，未从零训练。现阶段看到的输出是嘴部片段和模型维度，尚无中文转写、语言模型纠错或个人微调。

请先阅读 [NOTICE.md](NOTICE.md)。本次测试详情见 [CHECKS.md](CHECKS.md)。上游基线限定为个人学习、非商业比较及基准研究。训练时说话人正常发声。模型运行时只输入画面，真实无声默念的效果需要另测。

## 一、快速运行

先安装 Git 和 64 位 Python 3.11 或 3.12。解压后在包含 bootstrap.py 的目录运行命令。默认 CPU，建议首次安装留出 5 GB 磁盘和 6 GB 可用内存。无需下载 CN-CVS 原始数据。首次配置需要访问 Python 包源、GitHub、ModelScope 和 Google 模型存储。安装后可离线使用。

### macOS 或 Linux

使用 Python 3.12 的示例，3.11 也可以。macOS 建议使用 Apple Silicon。Debian 或 Ubuntu 精简系统若缺少运行库，可先运行下方的系统依赖安装命令。

```bash
sudo apt-get update
sudo apt-get install -y git python3-venv libgl1 libegl1 libgles2 libglib2.0-0 libportaudio2
```

```bash
python3.12 bootstrap.py
.venv/bin/python camera.py --camera 0
```

### Windows PowerShell

```powershell
py -3.12 bootstrap.py
.\.venv\Scripts\python.exe camera.py --camera 0
```

### 试录第一段

1. 只让自己出现在画面中，保持正脸，光线照向嘴部。等画面显示 Ready，再无声做出“帮我整理笔记”的口型，随后自然停顿约一秒。ACTIVE 表示检测到嘴部运动。咀嚼和表情也可能触发。
2. 默认只预览，关闭窗口不会留下视频。按 Q 正常结束当前片段，Esc 取消未完成片段并退出。已保存的片段不会被删除。
3. 如果需要保存，退出预览后执行下面的命令。指定 `--out` 后每段单独保存，终端会打印具体路径。下列命令使用 macOS 和 Linux 路径，Windows 将 `.venv/bin/python` 换成 `.\.venv\Scripts\python.exe`。

```bash
.venv/bin/python camera.py --camera 0 --out clips
```

拿到第一段之后，将下列文件名换成程序打印的实际路径。该命令只验证输入与预训练权重能否跑通，输出类别分布的形状，不生成识别文字。

```bash
.venv/bin/python verify.py --clip clips/mouth-实际编号.npz
```

没有摄像头，或在云端无显示环境，可以用已获授权的本地视频回放。视频按时间戳处理，回放速度取决于设备。相机运行使用单调时钟。无窗口直接采集相机时，须显式指定总时长。

```bash
.venv/bin/python camera.py --video example.mp4 --headless --out clips
.venv/bin/python camera.py --camera 0 --headless --seconds 20 --out clips
```

### 可选 NVIDIA 环境

如有合适的 NVIDIA 显卡与驱动，可在安装时选择 PyTorch CUDA 构建。可用选项为 cpu、cu118、cu126、cu128。安装自检使用 CPU，GPU 检查需单独执行。前端的 MediaPipe 和 OpenCV 默认用 CPU。未实测显存下限。

```bash
python3.12 bootstrap.py --build cu126
.venv/bin/python verify.py --device cuda
```

## 二、目录与分步安装

```text
Mochi-CNVSRC2023/
├── bootstrap.py             一键安装，建立项目独立的 .venv
├── requirements.txt         相机、魔搭和基线模块的依赖
├── assets.py                固定 Git 提交，拉取并校验模型
├── camera.py                摄像头或本地视频入口
├── mouth.py                 MediaPipe 网格映射与官方嘴部对齐
├── timing.py                25 FPS 时间轴及 Visual-VAD
├── clips.py                 本地片段读写与官方预测输入转换
├── verify.py                严格加载权重、编码器和 CTC 检查
├── tests/test_frontend.py   无需实体摄像头的测试
├── NOTICE.md                来源、研究使用范围、隐私
├── vendor/CNVSRC2023Baseline/   安装时拉取
├── models/                      安装时生成
│   ├── face_landmarker.task
│   └── model_avg_last10_cncvs_4s_30s.pth
└── clips/                       仅在指定 --out clips 且成功切段后生成
```

一键安装与以下分步流程等价。若已执行过一键安装，可直接跳至离线校验。脚本不会替换已有但版本不匹配的仓库或权重。

```bash
python3.12 bootstrap.py --install-only
.venv/bin/python assets.py --only repo
.venv/bin/python assets.py --only face
.venv/bin/python assets.py --only weights
.venv/bin/python verify.py
```

手动在 Linux x86-64 或 Windows x64 建立 CPU 环境时，也可按下面的展开命令运行。Git 命令在空的 vendor 目录下创建基线，已由脚本拉取时不要重复克隆。上游默认分支若有更新，可让 `assets.py --only repo` 自动取固定提交。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install torch==2.7.1+cpu torchvision==0.22.1+cpu torchaudio==2.7.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip check
git clone --no-recurse-submodules https://github.com/DataoceanAI/CNVSRC2023Baseline.git vendor/CNVSRC2023Baseline
git -C vendor/CNVSRC2023Baseline checkout --detach 91f85db4dcb8f7036d662e1538ce7c8a9c8a7804
.venv/bin/python assets.py
.venv/bin/python verify.py
```

本阶段直接导入上游 VideoProcess、VideoTransform、TextTransform、E2E 和训练配置中的 visual_backbone。MediaPipe 承担关键点估计，跳过原生 RetinaFace、FAN 和训练框架的子模块。上游 datamodule.transforms 导入 torchaudio，因此需要安装与 PyTorch 匹配的 torchaudio 包。采集不使用麦克风。此环境不包含上游全量训练、Lightning 及 fairseq 工具链。

### 模型和核验

- [GitHub 基线](https://github.com/DataoceanAI/CNVSRC2023Baseline/tree/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804)固定在 91f85db4dcb8f7036d662e1538ce7c8a9c8a7804。
- [魔搭指定权重](https://modelscope.cn/models/speechoceanadmin/CNVSRC2023Baseline)文件为 model_avg_last10_cncvs_4s_30s.pth，大小 1,009,798,600 字节。assets.py 的 fetch_weights 使用 ModelScope SDK 的 model_file_download，仅请求这一个 .pth。当前 SDK 校验分支名，因此用 master 获取，文件内容按 SHA-256 锁定。预期值为 `356e3f31cf49f10c78e181524c2920f16cea9aefa09ea86342fbd3d072a4788a`。不符时拒绝使用。
- 权重对应完整 CN-CVS 的预训练版本。模型名里的 4s 和 30s 描述训练阶段，短于 4 秒的片段可以输入。官方表格中 48.60% 和 58.37% 属于另外两个微调模型。
- verify.py 先校验权重，再用 `torch.load(..., weights_only=True)` 和 `load_state_dict(..., strict=True)` 加载。默认使用 12 帧测试图案，`--clip` 可使用本工具生成的真实片段。输出中的 finite 为 true 代表张量数值有限，不表示转写正确。

```bash
python3.12 bootstrap.py --offline
.venv/bin/python -m unittest discover -s tests -v
```

## 三、前端与基线输入契约

| 阶段 | 实现 |
|---|---|
| 图像采集 | OpenCV 获取 BGR 画面，转 RGB。按真实采集时间重采样到每秒 25 帧。原始相机无需强制 25 FPS。 |
| 人脸网格 | MediaPipe Face Landmarker，VIDEO 模式。检测到零人、多人、明显跳变或跟踪中断时丢弃未完成片段。 |
| 稳定与裁剪 | 上游 20words_mean_face.npy 模板，8 个稳定点，LMEDS 估计部分仿射，双线性插值到 256×256，边界补零。按 20 个唇点均值裁 96×96。 |
| 保存 | 本地 .npz 中的 roi_rgb 为 uint8，形状 [T,96,96,3]，范围 0 到 255。保留 RGB 便于后续使用上游训练增强。 |
| 推理 | 变为 [T,3,96,96]，除以 255，中心裁剪到 88×88，转单通道灰度，再做 `(gray - 0.421) / 0.165`。加批维后为 float32 [1,T,1,88,88]。 |
| 输出检查 | 视觉编码器 [1,T,768]，CTC 对数概率 [1,T,5906]。不执行文本解码。 |

[官方提取入口](https://github.com/DataoceanAI/CNVSRC2023Baseline/blob/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804/preparation/crop_lip_video.py#L11-L51)显式使用 `convert_gray=False, window_margin=1`。不要套用 VideoProcess 默认的 12 帧平滑和灰度设置。[几何实现](https://github.com/DataoceanAI/CNVSRC2023Baseline/blob/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804/preparation/video_process.py#L151-L221)与[推理实现](https://github.com/DataoceanAI/CNVSRC2023Baseline/blob/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804/predict.py#L36-L41)可分别核对。

MediaPipe 与原版 RetinaFace + FAN 的点位定义不同。这里用 195、2、33、133、362、263、61、291 对应原版 28、33、36、39、42、45、48、54，完整唇点映射见 mouth.py。映射是近似值。给定相同关键点时可以验证裁剪一致，检测器间的误差仍需真实样本评估。上游离线流程会插值缺失关键点，本工具在实时跟踪失败时中断当前片段。

## 四、切段与保存

- Visual-VAD 用上下唇距离、嘴宽和两侧开口相对眼距的变化判定运动，减少平移、旋转和远近变化的影响。默认最近 6 个时间点的变化幅度去掉单个极值后，连续 2 次超过 0.030 才开始。最多回看 8 帧，降低漏掉起始口型的风险。
- 默认运动幅度连续约 480 毫秒低于启动阈值的 55% 时结束，保留 4 帧尾部。若口型很轻可试 `--threshold 0.020`。若静止时误触可试 `--threshold 0.045`。停顿容易被切断时可试 `--quiet-ms 720`。这些是工程起点，未在无声普通话上标定。
- 保留至少 8 帧的片段。单段最长 749 帧，以兼容[训练数据读取器](https://github.com/DataoceanAI/CNVSRC2023Baseline/blob/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804/datamodule/av_dataset.py#L65-L84)的严格小于 750 帧条件。采集间隔超过 160 毫秒时中断并重新等待。低帧率下重复最近帧并复用定位结果，不会补出缺失的口型细节。
- 文件还包括 fps、start_tick、stop_tick、ended_by 和 source。起点包含、终点不包含，两个时间点都相对本次输入开头，除以 25 可得秒数。没有文字标签。下游使用 `from clips import load_clip, model_input`，再调用 `model_input(load_clip(path))`。请勿重复归一化。
- Linux 若提示缺失 libGLESv2.so.2，请检查 libgles2。远程终端没有显示时用 --headless。相机打开失败先检查操作系统权限和占用，必要时换成 --camera 1。下载中断可重新运行相同的安装命令。若本地文件校验失败，先把报错中列出的文件移走再重试。
