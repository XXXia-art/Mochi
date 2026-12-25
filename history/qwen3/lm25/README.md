# 默词 · 中文大语言模型纠错

先在本地浏览器打开 `report.html`，可以切换方案、筛选改动句和查看两种输出。如果只想核对分数，在本目录执行以下命令。只需要 Python 3.11 以上，不会下载模型或视频。

```sh
python audit.py ../compare25/results/pairs.csv predictions.jsonl
```

`comparison.csv` 逐句列出原文、视觉首选、三选一、直接生成、限制改动后的结果、每句编辑数、候选、保护规则和耗时。`summary.json` 保存配对统计和按说话人重采样的区间。题面的来源与测量设计见 [方案](protocol.md) 及 [语料说明](../compare25/corpus/README.md)。本批数据此前用于比较视觉识别器，不能视作全新独立测试集，也不能评价拍摄时从未发声的口型。

## 在自己电脑上使用

`mochi_zh` 为当前应用，`lm25` 为纠错评测。以下命令在解压后的 `lm25` 中执行。已在 Linux x86-64、Python 3.12、CPU 上验证逻辑。需要 curl、C/C++ 编译器和 Python 头文件。首次安装要联网，视觉模型约 1.14 GB，中文模型另约 2.50 GB。可以先只看报告。其他平台未实测。

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.7.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
python -m pip install -r ../mochi_zh/requirements.txt
CC=gcc CXX=g++ CMAKE_BUILD_PARALLEL_LEVEL=3 CMAKE_ARGS="-DGGML_NATIVE=ON -DLLAMA_CURL=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_TESTS=OFF" python -m pip install --no-binary=llama-cpp-python llama-cpp-python==0.3.19 diskcache==5.6.3
python ../mochi_zh/run.py --models ../models setup
python fetch_llm.py
LLM=../models/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
python ../mochi_zh/run.py --models ../models lab --llm "$LLM"
```

用浏览器打开终端所示本机地址。选择“自由听写”，结束采集后等待识别和本地纠错。首行保留视觉原文，下方显示千问选句和限制改写，两者相同时只显示一行。选句只能挑选已有候选，可能改变数字或否定词，使用前请核对。限定口令不会调用语言模型。个人校准统计仍使用原有视觉结果。退出按 Ctrl+C。

已有视频时，可用同一环境运行

```sh
python ../mochi_zh/run.py --models ../models read my-video.mp4 --llm "$LLM"
```

`text` 保留原始首选，`correction.after` 是限制改动后的建议，`correction.selected` 只能选择前三候选之一，`correction.generated` 是直接生成的规范化文字。若视频已裁好嘴部并满足 96 × 96、25 fps 约定，可加 `--aligned`。默认不传 `--llm` 时关闭纠错。不向外部服务发送视频、候选或原文。不自动替换、发送或执行识别结果。请只使用可信来源的本地模型。

## 复跑与审查

- 已附 `visual.jsonl`，每行是从当次 60 段视频重跑的视觉输出，不含参考句。固定使用视觉默认 beam 6、前三候选，未加载个人层。语言模型只接收候选和固定提示，保护规则还检查视觉支持较强的字。抽样编号和视频散列只用于对账，程序不把它们送入提示词。
- 使用上面准备好的环境，在副本内执行下列命令。预测和汇总文件会被新的结果覆盖。若只想检查旧结果，运行本页首个 audit 命令即可。不同 CPU 和推理库的浮点差异可能导致候选变化。
- `lock.sha256` 固定了测量前的提示、脚本和原始输入。为节省空间，包中不含人物视频或模型参数。电脑上的下载缓存及试验输出需要自行妥善保存。

```sh
export PYTHONPATH="$PWD/../mochi_zh"
sha256sum -c lock.sha256
python predict.py
python score.py
python report.py
```

如果要从公开语料复跑视觉阶段，另需 ffmpeg、ffprobe、requests 依赖和相应 Linux 图形库。按原始清单取 60 条普通发音视频，再执行相同的 MediaPipe 裁剪。大约 200 MB 视频流，另需在线索引。只在全部原始文件齐备后启动裁剪。评测器会拒绝与上一轮首选文本不一致的输入。直接使用附带的视觉输出可以避免下载任何视频。

```sh
python -m pip install requests
export PYTHONPATH="$PWD/../mochi_zh"
python ../compare25/corpus/fetch.py
python ../compare25/corpus/audit.py > ../compare25/corpus/audit.json
python make_crops.py
python extract.py
python predict.py
python score.py
python report.py
```

## 来源和用途

- 语言模型采用 [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) 的 [Unsloth Q4_K_M 量化版](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9)，文件 SHA-256 为 `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`，使用 llama-cpp-python 0.3.19 在本地推理。未进行微调。对比用途遵循 [CNVSRC2025 许可](../mochi_zh/CNVSRC-LICENSE.txt) 和 [研究用途说明](../mochi_zh/NOTICE.md)。
- 语料来自 Jian Zhou（2025）的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。只用 normal 组，去掉音频、裁剪、重采样。题面按编号提取汉字并去除标点及拼音，未听取音频复核。
