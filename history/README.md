# 历史实验档案

当前项目的默认识别路径位于上级目录的 [mochi_zh](../mochi_zh/README.md)，只运行视觉模型。这里保留早期版本和实验依据，方便 Codex 查询和复核。打开项目不会下载历史模型、启动语言模型或执行旧脚本。

| 目录 | 保留的工作 | 使用建议 |
| --- | --- | --- |
| [cn23](cn23/README.md) | 2023 版摄像头前端、嘴部对齐、视觉切段、权重下载与校验、测试及[原始检查记录](cn23/CHECKS.md) | 仅用于回看早期方案。单独环境的安装命令在该目录的 README 中。上游代码与模型需另行获取。 |
| [qwen3](qwen3/lm25/README.md) | 历史纠错实现、配对预测、统计程序及[逐句对照报告](qwen3/lm25/report.html) | 打开 HTML 或离线复算即可。完整重跑另需 Linux 环境、专用依赖和约 2.5 GB 的语言模型。 |
| [research-notes](research-notes/locked.md) | 早期解码、限定短语、个人校准、保守标字、分组和反序视频对照等研究脚本与方案 | 先读[主评测报告](../mochi_zh/REPORT.md)及[许可](../mochi_zh/NOTICE.md)。旧脚本是实验记录，依赖当时的目录结构与数据。 |

## 不下载模型就能核对纠错实验

在项目根目录打开 Windows PowerShell，用 Python 3.11 或 3.12 运行以下命令。

```powershell
Push-Location .\history\qwen3\lm25
py -3.12 -X utf8 audit.py ..\compare25\results\pairs.csv predictions.jsonl
Pop-Location
```

当时在同一批 60 段普通发声去音轨的视频里，限制改动后的字错误率从 43.10% 降到 40.89%，整句全对从 11 句减为 10 句。两项指标的变化方向不同。这项实验没有验证真正无声的默读能力。语料来自 Jian Zhou (2025) 的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，遵循 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。详见[抽样与预处理](qwen3/compare25/corpus/README.md)。

`qwen3/mochi_zh` 是旧版独立快照。里面的“当前”“本版”等字样指当时的实验版本。旧版离线页已保留可构建的源文件，省去了内嵌定位模型和运行库的编译成品。若需重建，在 `qwen3/mochi_zh/collector` 内安装 Node.js 依赖后，运行 `node build.mjs <face_landmarker.task文件路径>`。旧快照校验清单已据此次归档更新，`lm25/lock.sha256` 仍保留原始实验锁定值。

## 早期研究的复用边界

- `research-notes` 保存了原始分组方案、部分历史源码快照与聚合计数。研究日志、模型、个人参数、受限语料 Chinese-LiPS 的视频、逐句文本、特征与预测均未附带。使用该语料需自行取得授权，遵守[数据卡](https://huggingface.co/datasets/BAAI/Chinese-LiPS)。
- 各个 `.lock`、`.sha256` 文件记录当时实验的版本。部分代码经历过多次迭代，旧记录中的相对路径和哈希对应各自版本，不能用来校验当前主项目。历史脚本原先依赖特定 Linux 工作目录、`models`、`data`、`runs` 与 `features` 等目录。有的脚本导入后即执行，有的会写入实验结果。网页回放还需 Playwright、Chromium 与自备的合法测试视频。
- 在 Windows 上继续开发请按主项目说明运行当前测试。若要复测 Chinese-LiPS，请使用 [benchmark.py](../mochi_zh/benchmark.py) 和获准使用的数据。早期试验仅供研究，勿将历史目录加入当前项目的 Python 导入路径。
