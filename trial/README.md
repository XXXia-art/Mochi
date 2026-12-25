# 默词本机体验网页

这个目录保存了带摄像头选择、视频导入、裁剪回放和中文候选的网页。它与主程序的个人校准实验台共享模型。摄像头默认关闭，采集只用视频。用户确认后，浏览器把 96 × 96 的灰度嘴部片段送到本机服务识别。模型使用 CPU 单线程配置，不加载语言模型。仅供个人学习和非商业对照研究。

## 启动

在项目根目录 Mochi 的 PowerShell 中执行。首次需要联网准备模型，已完成准备时跳过第一行。

```powershell
py -3.12 mochi_zh\start.py --prepare-only
.\mochi_zh\.venv\Scripts\python.exe trial\server.py
```

等终端打印网址后，用 Edge 或 Chrome 打开 http://127.0.0.1:3000/ 。保持终端运行，按 Ctrl+C 退出。端口被占用时给第二行追加 `--port 3010`，使用终端显示的新网址。也可加上 `--port 0 --open`，由系统分配空闲端口并打开默认浏览器。服务仅绑定本机，不需要配置云账户。启动时默认检查 mochi_zh/models，支持环境变量 MOCHI_MODELS。

先点击公开示例测试模型，再开启摄像头。若连接到手机，在权限提示中允许使用摄像头，点击「刷新」并从列表选择集成摄像头。只有自由听写模式允许任意新句。口令模式仅匹配有限短语。演示和测试数据的正常发声口型不代表真正无声口型的准确率。

## 离线录一句

双击 [离线采集页](offline/Mochi-Capture.html)，导出 mochi-mouth.zip。此页不运行识别、不自动上传。完成模型准备后，在项目根目录执行以下命令。

```powershell
.\mochi_zh\.venv\Scripts\python.exe trial\read_clip.py "$env:USERPROFILE\Downloads\mochi-mouth.zip"
```

此单句格式与主程序的多句校准包 mochi-silent.zip 不同。口型可包含个人特征，请保存在私人目录，不要提交到 Git。

## 开发

预先构建的 app.js 和离线页已随项目提供，直接运行服务不需要 npm。服务优先读取 mochi_zh/collector/node_modules 里的 MediaPipe 运行时，未安装时使用离线页内嵌的版本。修改前端后用 Node.js 22.12 或更新版本，在项目根执行下列命令，最后重启服务并刷新网页。

```powershell
npm ci --prefix mochi_zh\collector
node trial\build.mjs
node trial\offline\bundle.mjs
```

离线构建默认需要 mochi_zh/models/face_landmarker.task，模型放在别处时追加其绝对路径。浏览器模块位于 main.mjs、capture.mjs 和 cameras.mjs，后端入口为 server.py。

## 测试

服务运行时，在另一个 PowerShell 窗口的项目根目录运行 `py -3.12 trial\qa\test_api.py`。非默认端口可先设置 `$env:MOCHI_TRIAL_PORT="3010"`。可选的前端测试另需 Playwright 和 Chromium。

```powershell
py -3.12 -m pip install playwright
py -3.12 -m playwright install chromium
py -3.12 trial\qa\cameras.py
py -3.12 trial\qa\camera_extra.py
```

深度测试 `trial/qa/e2e.py`、`trial/qa/check_timing.py` 和 `trial/offline/test_offline.py` 还需 FFmpeg 在 PATH 中，并将 MOCHI_QA_VIDEO 设为已获授权的本地正脸视频绝对路径，用于模拟摄像头。建议选用 3 至 6 秒、正面自然说话、人物清晰的短视频。未附带任何整脸测试视频。设置 MOCHI_CHROMIUM 可指定已有浏览器可执行文件。截图默认关闭。

## 示例来源

demo/Mwq_126.avi 来自 Jian Zhou (2025) 的 [An Audio-Visual Whisper Database in Chinese](https://doi.org/10.5281/zenodo.17424107)，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。选用 normal 组，移除声音、对齐并裁剪嘴部灰度画面，重采样至每秒 25 帧。模型及依赖授权见 [主项目说明](../mochi_zh/NOTICE.md)。
