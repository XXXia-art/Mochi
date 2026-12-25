# 来源、隐私与使用范围

本目录供个人学习、非商业研究和基准对照。它与已有默词版本分开，未改动原来的 CNVSRC2025 环境或模型。

- [CNVSRC2023Baseline](https://github.com/DataoceanAI/CNVSRC2023Baseline/tree/91f85db4dcb8f7036d662e1538ce7c8a9c8a7804) 的代码通过 Git 按固定提交拉取。上游版权及许可全文见 [LICENSE-CNVSRC2023.txt](LICENSE-CNVSRC2023.txt)。上游 README 和许可证对商业开发、训练及用途有限制。将其用于商业输入法前，应先获得相应权利方的书面许可。
- [ModelScope 模型页](https://modelscope.cn/models/speechoceanadmin/CNVSRC2023Baseline) 列出的权重许可与代码许可分别适用。下载器仅请求 model_avg_last10_cncvs_4s_30s.pth，并核对文件长度和 SHA-256。权重、原仓库和训练数据不随工具包分发。
- [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python) 使用官方 [float16 v1 模型](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)。依赖由安装器获取，分别适用各自许可证。
- 回放测试使用已有的[视觉语音开源项目演示](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/blob/master/doc/vsr_1.gif)生成的本地测试片段，用来检查软件行为。演示帧、测试片段和处理输出均不随包分发。测试不代表真实无声中文的识别效果。

## 本地采集

只让知情同意的本人入镜。程序在内存中处理相机画面，不请求麦克风，不进行身份识别，不上传画面。安装阶段访问依赖仓库和模型托管站。预览默认不写盘，显式指定 `--out` 后保存嘴部及其附近的图像、采样时间范围、来源类别和分段原因。保存内容没有音轨和整张人脸帧，仍可能通过牙齿、下巴等特征辨认个人。文件没有加密，请妥善保管，不要将采样目录同步到公共仓库。只加载自己生成的可信本地文件。

单人检测、突变检查都可能漏检，不会判断是否同一人或是否真正发声。换人时请结束进程并重新开始。系统没有自动听写、上传、发送或执行指令的功能。
