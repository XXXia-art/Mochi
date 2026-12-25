# 默词 · RTX 5090 中文唇读对照试验

这个实验检查一个小型适配层能否改善未登记句子的识别。实验用公开的普通讲话视频，只读唇部。没有采集你的摄像头、麦克风或个人口型，也不会训练或启动本地大语言模型。研究结果不能代表完全不发声时的体验。只用于个人学习和非商业对照研究。

## 从 Mac 启动

1. 把压缩包解压，保留里面的文件在同一目录。用 Mac 终端先运行 `ssh gpu5090 'nvidia-smi -L'`，确认连到自己的 RTX 5090。第一次连接时应通过服务器控制台核对主机指纹。脚本沿用本机已配置的 `gpu5090`，不要求提供或上传私钥。`Connection refused` 表示连接在认证前被拒绝，请检查实例、SSH 端口映射及访问控制。`Permission denied (publickey)` 则需检查本机 SSH 配置与服务器授权公钥。
2. 在 Finder 中选中解压后的文件夹，右键选择「服务」中的「新建位于文件夹位置的终端窗口」，运行下面的命令。

```sh
bash train-on-5090.command
```

3. 保持终端、网络和 Mac 唤醒。脚本新建远端目录并上传实验包，验证校验和，调用远端 Python 训练和评估。结果会复制回 Mac 的 `~/Mochi-Results.随机编号/output/`。如连接中断，远端进程可能停止。先检查终端打印的远端任务目录和 train.log，避免重复启动。如果远端已完成，可用 `scp -r gpu5090:mochi-5090.实际编号/output ./mochi-recovered` 取回。脚本不会清理远端目录或关机，租用设备请注意计费。

## 环境及下载

远端需支持 Linux、Bash、Python 3.10 至 3.13、nvidia-smi、NVIDIA RTX 5090 驱动、SSH 和 SCP。优先使用可运行 CUDA 的现有 PyTorch。缺少依赖时，在任务目录内用 venv 安装，需 pip 和虚拟环境支持。安装完整 CUDA 版 PyTorch 时需额外下载数 GB 并预留约 15 GB 空间。GPU 检查失败就停止。Mac 只负责启动和传输。

实验包只包含源代码、说明和 130 段无音轨的嘴部裁片，没有大模型权重。默认由服务器从 Hugging Face 下载固定版本的 CNVSRC2025 VSR 模型（约 1.14 GB），从 GitHub 下载字表，并校验 SHA-256。服务器访问受限时，可将已下载的两个文件放入远端同一目录，分别命名为 `cn25.pth` 和 `char_units.txt`。在已解开 payload.tar.gz 的新任务目录里运行 `MOCHI_MODELS=/绝对路径 bash train.sh`，会离线校验已有模型。此前需备齐 Python 依赖。可以用 `MOCHI_PYTHON` 指定服务器上的 Python。

## 看结果

- `results.json` 中的 before 是同一份 CNVSRC2025 权重加默词当前解码，candidate 采用相同解码并加入新适配层。二者都用 beam 6。与原仓库的 predict.py 对照请参阅单独的同片报告。cer_pct 越低越好，exact 是整句全对数，delta_cer_pp 为候选减去原版的字错误率百分点。unseen_speakers 只统计未参加训练或验证的 2 位说话人的 12 句。
- `paired.csv` 逐句记录同片原输出、新输出和编辑数。`progress.json` 记录训练及验证进度。`candidate.pt` 只保存约 14.8 万个适配层参数。passed_valid 为 false 时，候选未通过预先设定的验证条件。通过也需检查同片成绩和新说话人表现。无论结果如何，都不会更改现有模型或自动上线。
- 训练前固定的具体设置和评价方式见 protocol.md。GPU 和 CPU 的浮点运算与随机序列不同，可能得到不同分数。该包的实际 GPU 运行仍需在你的服务器上验证。

## 数据与许可

Jian Zhou (2025), [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。选取 normal 组，删除音频、定位并裁出嘴部、转换为灰度、重采样至每秒 25 帧和 96×96 像素，使用公开题面的汉字作为参考，未核听每段发音。部分源视频有时间戳缺口，按可解码帧顺序取样。回归集的「愕」不在模型字表中，仍按原文评分。源视频编号和内容校验值见 sets 内的清单。

模型源自 [CNVSRC2025 VSR](https://github.com/liu12366262626/CNVSRC2025/tree/e5c4454016ba4eef9e586e77dd58e8981bb5c3e1/VSR)，[模型权重](https://huggingface.co/ReflectionL/CNVSRC2025Baseline/tree/b16f238d0df860da7e3b9834f959780b1d388f44)。研究代码保留了上游声明和限制，请阅读 CNVSRC-LICENSE.txt。此处只打包训练所需的默词代码。原项目 NOTICE.md 中提及的网页、采集工具及其他语料均未包含。
