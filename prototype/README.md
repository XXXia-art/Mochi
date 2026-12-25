# 默词 Mochi

个人口型短语输入台。用摄像头录入自己无声做出的口型，然后手动确认要展开的提示词。适合短口令，暂不支持任意中文听写、系统全局输入或麦克风驱动。

## 开始使用

1. 下载单文件 `Mochi.html`，或解压完整包后找到 `dist/Mochi.html`。在电脑上用新版 Chrome 或 Edge 打开，无需安装依赖。不要在聊天内置预览器里测试摄像头。浏览器需支持 WebAssembly SIMD 和 WebGL 2。
2. 若本地文件无法获得相机权限，可在解压目录用 Python 3 运行 `python3 launch.py`，Windows 可用 `py launch.py`。打开 `http://127.0.0.1:17623/`，按 Ctrl+C 停止服务。它只在回环地址提供这一页，不接受摄像头数据。浏览器会分别保存本地文件和此地址下的短语，可用备份迁移。
3. 先选「继续」和「跑测试」两条。点击开启摄像头，确保只让自己入镜，保持正脸、光线充足。等到显示「已定位嘴唇」，自然闭嘴，按住空格，无声做出完整口型，再闭嘴松开。每条三遍，每遍不超过五秒。光在心里想，摄像头不会看到动作。
4. 不想敲键盘时可点击开始与结束，或开启「闭嘴收尾」。该选项仅对点击开始生效，停顿过久也可能结束。按 Esc 取消。切换到其他标签或隐藏页面会关闭相机，切到其他窗口时请留意摄像头指示灯。
5. 用「自测」检验自己的口令。切到「唇语输入」后再次默念，核对候选和展开文字，再点选写入草稿。点击列表左侧图标会直接插入文字，可用于比较哪种输入更快。
6. 点击「在 Codex 中打开」尝试预填桌面端新对话，确认工作区和文本后自行发送。若没有响应、使用已有对话或使用 Skydive，请点击「复制」，聚焦目标文本框，按 ⌘V 或 Ctrl+V。Skydive 示例位于「添加」弹窗。

## 使用与隐私

- 无需 API 密钥。视频在浏览器内处理，不录音、不上传视频。每次录入保存七维口型序列和时长，仍属于个人数据。浏览器本地存储及 JSON 备份没有额外加密。
- 通过铅笔编辑输出，保留原口令即可沿用模板。更改口令或重录会要求确认。点击「数据管理」导出、导入或恢复默认。恢复默认会清空已录入的口型和草稿，不会删除之前下载的备份。
- 草稿不写入本地存储。窗口刷新后草稿丢失。复制、打开协议链接后，剪贴板或其他应用可能保存文字。使用共享电脑后应主动清理个人数据。
- 单条口令、相似口型和陌生词会误匹配。不要让识别结果自动执行操作。数据与局限见 [调研和测试](RESEARCH.md)。

## 开发与复现

已提供构建成品。仅在需要修改源码时运行以下命令，建议 Node.js 22 或更新版本。

```sh
npm ci
npm test
npm run build
```

`web/camera.js` 管理摄像头和模型，`web/match.js` 负责特征与匹配，`web/app.js` 管理 UI、短语、自测和桌面链接。`build.js` 检查模型 SHA-256，再将脚本、WASM、模型和许可合并成独立 HTML。

可选浏览器测试使用 Python 3、Playwright 和 Chromium（python -m playwright install chromium）。交接测试用隔离的无桌面协议处理器环境，测试内容为固定示例。视频测试另需 FFmpeg。为避免分发他人视频，源码包仅附测试脚本、片段清单和汇总数据。

```sh
python3 tests/e2e.py
python3 tests/handoff.py
# 以下步骤会下载公开 GRID 子集，需网络、curl 及约 100 MB 空间
python3 tests/fetch_grid.py grid
python3 tests/extract.py grid
node tests/benchmark.js grid
python3 tests/replay.py grid
```

`tests/e2e.py` 可另传一段 Y4M 格式、连续清晰讲话的人脸视频作为相机。基准按字典序处理同一人的词组，原始计数见 `tests/results.txt`。top 表示首选正确，listed 表示出现在候选中，uncertain 表示需要区分接近的候选。回放测试只用两个片段模拟两种口令，遇到未录入题时刻意重放第一条以验证误匹配统计。回放不衡量泛化能力，实时测试也可能受机器负载影响。

## 第三方组件

- [MediaPipe Tasks Vision](https://www.npmjs.com/package/@mediapipe/tasks-vision) 0.10.22-rc.20250304 与 [Face Landmarker](https://huggingface.co/litert-community/MediaPipe-FaceLandmarker) 使用 Apache 2.0。模型来自 [Google 固定版本](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)，文件哈希与模型卡对应文件一致。见 assets/Apache-2.0.txt。
- [Lucide](https://lucide.dev/) 图标许可见 assets/lucide.txt。
- [多语言唇读示例视频](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/blob/master/doc/vsr_1.gif)仅用于本次摄像头回放检查。交付文件中不含示例、GRID 视频或他人口型数据。
