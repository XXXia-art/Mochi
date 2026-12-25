# 默词项目交接

在本项目中用中文协作。目标是让用户在图书馆等安静场景用普通摄像头只动嘴输入中文，优先优化未登记过的任意新句。用户希望低 CPU 占用，明确不要本地大语言模型纠错。主线使用 CNVSRC2025 纯视觉模型，默认 1 个 PyTorch 计算线程。摄像头在用户开启后才采集，不使用麦克风。

## 从这里开始

- 先读根目录 README.md 和 train5090/protocol.md。用 Windows PowerShell 运行 `py -3.12 -X utf8 check_project.py` 即可离线检查数据和实验结果。它会读取已保存的预测，不执行新推理。
- 最新网页用 trial/server.py、trial/main.mjs、trial/cameras.mjs、trial/capture.mjs。修改前端源文件后按 trial/README.md 重建 app.js。个人采集和校准实验台另在 mochi_zh。默认模型放在 mochi_zh/models，Python 环境在 mochi_zh/.venv。
- 视觉编码、解码、校准分别看 mochi_zh/mochi/network.py、search.py 与 recognize.py、adapt.py。推理逻辑与训练包共用。不要误改 history 或只改编译产物。
- 用户的 Windows OpenSSH 别名为 gpu5090。曾经在另一台云端 Linux 连接被拒绝。用户表示在 Windows 能登录。尚无实际 5090 训练结果。当前交接不要求启动远程任务。要运行时使用本机已有的 SSH 配置，勿将凭据写进代码或打包。
- 远端实验包是生成文件。修改训练代码或相关视觉代码后，在根目录运行 `py -3.12 -X utf8 train5090/bundle.py`，再运行带 `--check` 的同一命令。编辑 windows/start.in 后也要重建。保留 remote.sh 的 LF 换行。
- 旧 Qwen3 实验、CNVSRC2023 和历史研究在 history 中，仅用于查证。单独运行旧脚本前查看相应 README，部分旧程序依赖当时的 Linux 环境、外部授权语料和相对目录。原版复现见 compare25。不要在根目录递归执行所有历史脚本。

## 如何评价修改

固定回归集包含 10 人、60 段、406 字，所有人均为正常讲话后去掉声音。官方原始解码 186 次编辑错误，默词现版 175 次，CPU 小样本试验 151 次。试验层没有上线。两位未参与训练或选轮次的说话人共 12 句，试验前后均为 30/80 个编辑错误。没有可靠的完全不发声准确率。

训练、选模和测试要分开。若优化自由听写，优先准备新说话人与新句的独立评估，报告 CER、整句全对数和逐句退步情况。不要把口令候选表、试题原文或音轨交给自由解码。原有 60 句用于回归，不能反复调参后当作盲测。新的试验请另存结果，便于回溯。

主程序测试在 mochi_zh 目录运行 `.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v`。设置环境变量 MOCHI_TEST_MODELS 指向已校验的模型目录，可启用真实权重检查。涉及视频时使用同意参与的样本，遵守各项语料许可。模型研究和商业化授权边界见 mochi_zh/NOTICE.md。
