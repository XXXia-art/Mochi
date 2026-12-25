# 用途、来源与数据边界

本包用于个人学习与非商业视觉语音识别研究。请在使用前阅读下列原始条款。只录入自己，或已明确同意用于该项实验的参与者。实验结果需要人工核对。请勿使用这些研究资源开展商业训练、产品部署、身份识别或在未获同意的情况下读取他人唇语。

## 中文模型

- 网络结构和参数命名参考 [CNVSRC 2025 的 VSR 官方工程](https://github.com/liu12366262626/CNVSRC2025/tree/e5c4454016ba4eef9e586e77dd58e8981bb5c3e1/VSR)，其中说明了与 Auto-AVSR 和 CNVSRC 2024 的关系。保留其 [许可及限制](https://github.com/liu12366262626/CNVSRC2025/blob/e5c4454016ba4eef9e586e77dd58e8981bb5c3e1/VSR/LICENSE)，见同目录的 CNVSRC-LICENSE.txt。Copyright 2023 Pingchuan Ma。此处按其个人研究、私下学习及比较原型用途运行。
- 中文识别参数取自 [ReflectionL/CNVSRC2025Baseline 的固定版本](https://huggingface.co/ReflectionL/CNVSRC2025Baseline/tree/b16f238d0df860da7e3b9834f959780b1d388f44)。启动脚本按需下载该模型与官方工程的字表，均不随本包再分发。公开下载不意味着取得商业授权。请分别核对原作者对模型、字表和训练材料的许可。
- 推理、搜索、口令匹配、本机学习层、对照实验及界面在本包中实现。个人校准会生成新的参数文件，含来自个人样本的信息。仅在自己的受信任设备上保存和使用。不要加载来源不明的参数。

## 浏览器与依赖

- 离线采样页内置 [MediaPipe Tasks Vision](https://www.npmjs.com/package/@mediapipe/tasks-vision/v/0.10.22-rc.20250304) 的浏览器运行时和 [Face Landmarker](https://huggingface.co/litert-community/MediaPipe-FaceLandmarker)。定位模型来自 [Google 模型存储](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task)，按 SHA-256 校验。许可见 Apache-2.0.txt。网页中的相机控制、裁剪、采样及导出逻辑是本项目编写的代码。
- 采样页使用 [fflate 0.8.2](https://github.com/101arrowz/fflate) 写入 ZIP，MIT 许可见 fflate-LICENSE.txt。两项许可也嵌入采样页。构建时使用 esbuild。
- Python 依赖由安装器另行安装，包括 PyTorch、NumPy、OpenCV、MediaPipe、pypinyin 和证书库，各自按原始许可使用。推理过程不会加载远程仓库的 Python 脚本。

## 评测资料

- [BAAI/Chinese-LiPS](https://huggingface.co/datasets/BAAI/Chinese-LiPS) 仅用于离线对照研究。请阅读数据卡的全部附加条款。研究者需单独取得使用权，遵守非商业研究、保护参与者隐私、不重新识别、撤回和限制再分发等要求。本包仅提供通用评估逻辑及汇总统计，不含语料、逐条参考原文、人物资料、图像、提取特征或用该语料拟合的模型。
- 引用 Jinghua Zhao, Yuhang Jia, Shiyao Wang, Jiaming Zhou, Hui Wang, Yong Qin. [Chinese-LiPS: A Chinese audio-visual speech recognition dataset with Lip-reading and Presentation Slides](https://arxiv.org/abs/2504.15066). arXiv:2504.15066, 2025.
- 浏览器流程测试使用 [多语言唇读工程公开演示片段](https://github.com/mpc001/Visual_Speech_Recognition_for_Multiple_Languages/blob/master/doc/vsr_1.gif) 作为模拟摄像头。片段与输出样本未包含在交付物中。功能测试不计入识别准确度。

## 这次新增的中文无声资料

- Lip-Interact 口令名称依据 Ke Sun、Chun Yu、Weinan Shi、Lan Liu、Yuanchun Shi 的 [UIST 2018 论文图 4](https://doi.org/10.1145/3242587.3242599)整理。行号只表示图中位置。
- Beyond Voice 的 15 个中文文本和标签规则来自 [官方仓库固定版本](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/tree/e1ec8e8190b9629648a90bd4bb9c12d360f086e7) 的 common.py，原代码版权声明见 sources/Beyond-Voice-LICENSE.txt。该许可不覆盖原始语料。
- 本包的 48 句方案为独立编写的普通话采样文本。打包时未附任何研究参与者的唇部片段、原始录像、肌电数据或特征。主实验台保持原本的模型与推理逻辑，新增口令评分入口、采样页和数据检查代码。
