# 视觉模型的 CPU 占用

原实验的 old.json 使用 4 个线程，new.json 使用 1 个线程，idle.json 为相机预览超时测试。独立运行结果写入带 -rerun 的文件。详见 [主程序报告](../mochi_zh/README.md) 和 [逐条计时](../docs/Mochi-CPU-60.csv)。

从项目根目录打开 PowerShell，先在 mochi_zh/models 准备好主模型。用相同 60 段公开嘴部裁片可以复测两种视觉解码配置。旧版仅用视觉路径。

```powershell
.\mochi_zh\.venv\Scripts\python.exe -X utf8 low_cpu\profile_visual.py new
.\mochi_zh\.venv\Scripts\python.exe -X utf8 low_cpu\profile_visual.py old
```

可选的 check_idle.py 和 check_sampler.py 需要额外安装 Playwright、Chromium、psutil 和 FFmpeg，使用 compare25/corpus/fetch.py --debug 另取正常讲话的 Mlt_104.avi 作为模拟摄像头输入。这个步骤会联网下载对照实验素材。无需下载它们即可运行主程序。
