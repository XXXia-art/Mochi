# 同片对照用普通话视频

来源为安徽大学 Jian Zhou 的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，授权为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[采集论文](https://doi.org/10.1088/1742-6596/1237/2/022106)介绍了普通发声和耳语录制条件。本对照只选普通发声的 normal 分组，原始视频中说话人确实出声。即使模型只接收画面，测试也不能代表图书馆无声默念的表现。

## 重现方法

在当前目录使用已安装 requests 的 Python 3.10 以上环境。命令行需能运行 ffmpeg 和 ffprobe。

```sh
python fetch.py
python audit.py > audit.json
```

脚本按 Zenodo 记录固定的十个 ZIP 文件名排序，使用 Python 的 `random.Random(202505).sample(range(104, 204), 60)` 将 60 个不同短句编号依次分配给 10 名说话人，每人 6 句。抽样计划保存在 plan.csv，已成功提取的视频依照计划顺序写入 manifest.csv。video 列是相对本目录的路径。额外使用 `--debug` 可获取 Mlt_104 用于接口调试，该片段不纳入主测，和主测 Mdyf_104 的原句相同。

- 通过 HTTP Range 读取 ZIP 目录及所选 AVI 项，校验文件名、大小与 CRC。原 AVI 可能含音轨，脚本通过内存管道交给 FFmpeg，只保存第一条视频流，丢弃音频和其他流，不重编码或裁剪。
- 获取中断后可再次执行 fetch.py，已存在的文件经视频流检查后复用。audit.py 读取本地清单，用 ffprobe 核对帧时间戳、视频流数量、样本顺序和重复文件。完整批次应有 60 段，报告中的 complete 为 true。
- 原题文本以同一 Zenodo 记录中的 corpus.docx 为准，父目录的 labels.py 可解析编号及汉字。题面未逐段听写复核。时间戳检查按 30 帧/秒计算，部分 AVI 的有效视频包数少于时间轴标称帧数。
- 不将 inputs、运行日志、ZIP 索引缓存或任何人物视频打包。引用本对照结果时保留数据作者、来源、授权条款和上述处理说明。
