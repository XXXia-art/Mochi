# 普通话无声口型数据核查

核查日期为 2026 年 12 月 25 日。目标是让人在图书馆用普通前置摄像头默念中文。我们先查拍摄时是否只动嘴、不发声也不耳语，再查是否有逐句中文标注和明确的训练许可。

**本次确认了两项符合录制方式的研究。已整理 59 条公开文本标签，取得可用于训练的原视频 0 段。** 目前没有足够证据给出真实无声中文的识别率。两组标签中没有一句与默词现有的 16 条指令完全一致。

## 优先申请哪一份

| 项目 | 已确认的采集范围 | 获取状态 | 最适合回答的问题 |
|---|---|---|---|
| [清华 Lip-Interact](https://pi.cs.tsinghua.edu.cn/lab/papers/Lip_Interact_final.pdf#page=6) | 22 人，44 条口令，按方案约 24,200 次无声试次 | 论文、演示和口令表可查，未找到公开训练包或训练授权 | 换一个人对着前置摄像头做口型，短口令还能否认对 |
| [Beyond Voice](https://github.com/yc-li20/Beyond-Voice-EMG-Speech) | 5 名普通话参与者，15 种原句，按标注设计约 375 条中文无声片段 | 有处理代码、标签规则。语料另行授权，未找到原视频公开入口 | 同一个人说同一句话，发声、耳语和纯口型的识别差距有多大 |

### 清华 Lip-Interact

[论文第 3 页](https://pi.cs.tsinghua.edu.cn/lab/papers/Lip_Interact_final.pdf#page=3)明确把无声输入定义为仅做口型，不发声，并要求口型稍加夸张，让每个音节更清楚。[第 4 页图 4](https://pi.cs.tsinghua.edu.cn/lab/papers/Lip_Interact_final.pdf#page=4)给出全部 44 条指令。实验使用标准汉语，前置摄像头为 720p、每秒 30 帧。论文的嘴部裁剪尺寸为高 100、宽 80 像素。

[第 6 页 Study 1](https://pi.cs.tsinghua.edu.cn/lab/papers/Lip_Interact_final.pdf#page=6)说明每条指令做 28 次，先正常发声 3 次，再无声做口型 25 次。按方案计算，22 × 44 × 25 = 24,200。文中还报告了 48,335 个样本，该数字包含水平镜像扩增，不宜当作独立原片数。实际保留下来的无声原片数量有待作者确认。

**建议先联系[清华普适计算研究组](https://pi.cs.tsinghua.edu.cn/contact/)的[喻纯老师](https://pi.cs.tsinghua.edu.cn/people/)**，公开邮箱为 chunyu@tsinghua.edu.cn。优先索取经同意可共享的嘴部片段、文字、匿名参与者编号、发声条件和原片编号。若无法传出原片，可以询问能否提交模型在作者端评测。[实验室条目](https://pi.cs.tsinghua.edu.cn/?s=silent+speech)提供论文与演示，没有把演示当成训练材料。

### Beyond Voice

[项目说明](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/README.md)列出 5 位普通话和 5 位英语说话人，以及正常发声、耳语、无声三种模式。代码使用 MIT 许可，作者明确表示语料另有许可。[标签定义](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/common.py)和[标注生成脚本](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/make_labels.py)能用于核对标签，无法据此确认每一个视频都存在并可用。

- 情感表达任务有 5 条不同原句。按 5 人 × 9 场 × 5 句计算，预计有 225 条无声片段。
- 指令任务有 10 条不同原句。按 5 人 × 3 场 × 10 句计算，预计有 150 条无声片段。
- 只选 P01 至 P05、语言 ZH、模式 Silent，并核对编码第二位为 3。第三位是任务内的句子编号，不能用随机录制顺序推断文本。作者的[嘴部裁剪脚本](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/crop_mouth.py)输出 96 × 96 灰度视频。

可联系[项目维护者 Yuanchao Li](https://yc-li20.github.io/)，公开邮箱为 yuanchao.li@ed.ac.uk。优先请求已裁剪的普通话无声片段和 labels.csv 对应行。若能进一步取得同人的正常发声与耳语对照组，应当单独标注、分别报告结果。

## 其他线索与排除理由

| 资料 | 证据与判断 |
|---|---|
| [SpeeChin](https://news.cornell.edu/stories/2022/02/smart-necklace-recognizes-english-mandarin-commands) | 有 10 名普通话参与者、44 个中文词或短语。项链上的红外相机从下方拍摄下巴和颈部，和正面摄像头的画面差异很大。 |
| [ToneLipNet 相关研究](https://doi.org/10.1080/10447318.2025.2537784) | 研究中文无声输入与声调辅助，场景是虚拟现实。本次未确认能取得适合前置摄像头的带标注视频。 |
| [LipCN](https://github.com/BryceYuuu/LipCN) | 个人口型实验，仓库中未找到可复用且获授权的个人录制视频。 |
| [MCCSD](https://mccs-2023.github.io/) | 普通话手势辅助语音库，项目页提到音频标注，仅限高校和科研机构按协议申请。未核实存在单独无声组。 |
| [AVE-Speech](https://huggingface.co/datasets/MML-Group/AVE-Speech) · [论文](https://doi.org/10.1109/THMS.2025.3585165) | 采集同步声音、画面和肌电信号。朗读及静止对照不能直接当成默念，未核实独立标注的无声口型试次。 |
| [AISHELL6-Whisper](https://zutm.github.io/AISHELL6-Whisper/) | 正常讲话和耳语各 30 小时。耳语仍然有声音。 |
| [安徽大学中文视听耳语库](https://zenodo.org/records/17424107) | 核对了语料说明及一位参与者的压缩包目录。正常发声和耳语各 203 个视频，未见单独无声组。 |
| 数据堂 [202 人多角度普通话视频](https://modelscope.cn/datasets/DatatangBeijing/202People-Multi-angleLipMultimodalVideoData) · [155 小时唇形同步库](https://modelscope.cn/datasets/DatatangBeijing/155Hours-LipSyncMultimodalVideoData) | 前者为 13 个角度同步采集的音视频，后者录制语音及匹配视频。两份说明均未明确有无声默念分组，且正文标注为商用数据。 |
| [CMLR](https://www.vipazoo.cn/CMLR.html) · [Chinese-LiPS](https://huggingface.co/datasets/BAAI/Chinese-LiPS) | 主要来自新闻播报和演讲。可在各自使用条款允许时作发声视频对照，移除音轨不会改变录制时的动作。 |

## 取得数据后如何验证

1. **先看参与者同意和授权范围。** 明确本地评估、微调、权重分享、保存期限和商业应用是否分别允许。嘴部裁剪仍可能识别个人。以上邮箱都是公开联络渠道，无法保证原始数据仍可提供。
2. **先核对视频，再核对分组。** 请作者区分正常发声、耳语、真无声、静止与镜像。每人抽查开头、中段、末尾的片段，检查裁剪、帧率、口型起止和文本。镜像和同一原片不能分到不同组。
3. **短口令和自由听写分开评估。** 固定口令按人隔离，报告命中、错误候选、歧义和拒识。自由输入再隔离原句，报告字错误率及整句全对率。15 或 44 个固定文本不足以评价开放中文听写。
4. **在真实使用条件复测。** 优先加入自然幅度、不发声的普通话样本，另测否定句。若“先别跑测试”被建议为“跑测试”，应单独统计。不要让识别结果直接执行命令。

## 本次整理的内容

- 59 条有出处的标签包含清华论文图 4 的 44 个口令和 Beyond Voice 的 15 个文本。图中的 WiFi 保留原拼写，读音需要作者确认。标签没有关联到任何未获授权的视频。
- 配套工具提供申请邮件草稿、标签筛选器和一套独立设计的 48 句自采方案。自采句子尚未录制。页面不请求麦克风，以本人逐条确认为准。
- 核查范围包括论文、作者项目页、GitHub、Hugging Face、魔搭社区、Zenodo、DataCite、Edinburgh DataShare 等可访问来源。部分检索接口限流，结论仅覆盖本次可查资料。没有对外发送申请，没有使用研究演示或网页中的人物视频训练模型。
