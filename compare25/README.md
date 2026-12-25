# 默词和 CNVSRC2025 的同片对照

先打开 `results/report.html`。没有 Python 也可以筛选全部测试句。`results/pairs.csv` 是原始题面、各路径输出和每句编辑数，`results/scores.json` 包含汇总、分说话人成绩和差值区间。均不含人脸图像或音轨。

## 测试范围

本实验仅用于个人学习和非商业对照研究，见上级目录的 `mochi_zh/NOTICE.md` 及 `mochi_zh/CNVSRC-LICENSE.txt`。原始比赛结果和本次对照是两个不同问题。

- 使用 [CNVSRC2025 的 VSR 代码](https://github.com/liu12366262626/CNVSRC2025/tree/e5c4454016ba4eef9e586e77dd58e8981bb5c3e1/VSR) 和 [中文权重](https://huggingface.co/ReflectionL/CNVSRC2025Baseline/tree/b16f238d0df860da7e3b9834f959780b1d388f44)。`model_avg_cncvs_2_3_cnvsrc.pth` 在本地只重命名为 `cn25.pth`，SHA-256 为 `577cd9558eea111683a406bc25d69c7161cdb79534c2273fc0d0f044c356231c`。未训练或修改原参数。附带当前默词推理源文件的快照。
- 语料为 Jian Zhou（2025）的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。仅选 normal 组，移除音频、重采样、定位和提取嘴部。详见 [抽样与来源](corpus/README.md)。`labels.json` 是从题面文档提取的 100 句汉字，保留原写法，省略拼音和标点。只按预先选出的 60 个编号测试，未核听实际发音。没有按输出质量挑选视频。
- 不提供候选原句，不进行微调、个人校准、外部语言模型纠错或人工修正。参考文本只供脚本计算成绩。不能用这批结果推算完全不发声时的表现，或从两个不同数据集的分数中反推程序修改的因果效应。

## 从哪一步开始复现

原始 `VSR/predict.py` 从嘴部视频读取画面。两边共享默词的 MediaPipe 定位，按原视频标称 30 fps 的解码顺序取样，生成每秒 25 帧的 96 × 96 灰度嘴部序列。将三通道设为相同灰度值后存成 FFV1 无损视频，核对原数组、OpenCV 与 torchvision 读回值。没有使用参考文本切分视频。22 段带有时间戳缺口，附表单独统计时间轴完整的 38 段。

1. `upstream.py` 读取官方 `conf/test_cnvsrc-single.yaml`，覆盖设备为 CPU、路径、文件清单和本次指定权重。用 OmegaConf 传入配置，直接调用官方预测主函数的原始函数体，绕开 Hydra 的工作目录管理。`compat.py` 仅在缺少 fairseq 时禁用未使用的训练批次采样依赖，如有人调用训练采样会报错。未修改上游源码或替换其视频变换、E2E、ESPnet 搜索、打分和后处理。运行的是 `predict.py` 路径。上游另有不同的 Lightning 解码设置，官方模型表没有说明发布指标确切对应哪一条路径。
2. `compare.py` 对照默词 `Reader.recognize` 的实际默认输出，逐项验证 850 个权重及缓冲区张量相等。固定输入张量比较编码结果、CTC 原始分数和首选字元，另用同一份官方编码结果逐项替换解码步骤。
3. `geometry.py` 在原始视频上再次定位，核验重做的默词 ROI 与主测逐像素相同。固定关键点、灰度、时间网格与默词解码，只换用上游 `preparation/video_process.py` 的均值脸、仿射变换和嘴部中心裁切。用 MediaPipe 语义对应点填入所需的 68 点索引，采用上游的 window_margin=1。此额外实验没有使用 RetinaFace 或 FAN，不能评价这两种检测器。
4. `score.py` 核对每条 ID 和原文，先记录官方脚本汇总，再按相同的原始汉字重新评分。字错误率 CER 为替换、删除、插入次数之和除以参考总字数。原脚本将一个未收录的字扩展为五个 ASCII 字符，主表将未知输出按单个字处理。逐项差值按顺序计算，不能视为相互独立的效应。重采样以人为单位、有放回地选 10 人，共 20,000 轮，种子 202505。区间只描述此小批样本的不确定性。
5. `report.py` 创建本地 HTML。若要用测试发现调整解码参数，请拿新样本复验。

## 如何复跑

工作目录为本文件所在的 `compare25`。在 Linux x86-64、Python 3.12 和 PyTorch 2.7.1 CPU 上运行，系统需有 Git、FFmpeg、ffprobe 及 OpenGL、EGL 和 PortAudio 运行库。需要已有 Python 虚拟环境支持。首次需要联网，模型约 1.14 GB，视频流约 199 MB，另需下载索引、上游代码和 Python 依赖。不下载整套语料。

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.7.1+cpu torchvision==0.22.1+cpu torchaudio==2.7.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
python prepare.py
python corpus/fetch.py
python run_all.py --check-only
python run_all.py
```

完整调用保持单机串行，耗时取决于 CPU。工作区内的实际测量用同样的脚本并行处理已准备好的片段。原始脚本会打印文本，日志保存在本机即可。完整重跑需要没有既有 `work` 目录，以免误用旧结果。如需重新提取题面，下载 [原始文档](https://zenodo.org/records/17424107/files/corpus.docx?download=1) 后执行 `python labels.py corpus.docx`。平台、解码库或浮点实现差异可能改变少量候选排序。

## CSV 列和 JSON 路径

| 字段 | 设置 |
|---|---|
| official | 原始 predict.py，宽度 40，预选 60，CTC 0.3，正向注意力 0.7 |
| official6_60、official6_24 | 仍使用官方搜索，宽度 6，分别固定预选 60、24。两组均显式覆盖预选数 |
| forward6 | 默词搜索宽度 6，预选 24，CTC 0.3，仅正向打分。与上一行还存在结束符、候选裁剪、停止条件差异 |
| reverse6 | 对相同候选加入反向注意力，正反向比例为 75% 和 25% |
| ctc10 | 重排时 CTC 降到 0.1，搜索阶段仍为 0.3 |
| reranked6 | 再加入每字扣 0.5 的长度惩罚 |
| same_features | 将官方编码结果直接交给现版完整识别函数，包含空结果判断 |
| same_tensor | 固定官方归一化输入，使用现版编码器和现版识别函数 |
| current | 默词默认自由听写，含现版灰度处理 |
| greedy | 默词逐帧 CTC 贪心输出 |
| forward6_60、forward40_60、reranked40_60 | 补充核对，固定官方特征与预选 60，使用默词不同宽度、正向或重排打分 |
| geometry | 额外实验，保持默认默词识别流程，只换上游几何变换 |
| 字段后缀 _err | 对该句参考文字的编辑数 |

## 只复核计分

使用 Python 3.10 以上运行 `python verify.py` 即可从已附 CSV 独立重算各路径的编辑数和整句全对数，核对全部 60 条编号、参考句和总字数。该命令只用标准库，不下载任何内容。HTML 中相邻两行的箭头或差值均按后者减前者计算。
