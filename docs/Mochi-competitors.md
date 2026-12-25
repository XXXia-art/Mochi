# 中文唇语输入的竞品地图

2026 年 12 月 25 日 · 默词 Mochi · 桌面工具与系统输入法

**如果只看三款，先看 LipCN、Lippy 和 SilentInput Lab。** LipCN 最接近普通摄像头上的中文识别，Lippy 已把短口令做成可展开的提示词，SilentInput Lab 则把普通话唇读接进了 Mac 系统输入法。三者都值得研究，但目前没有足够证据说明，普通用户只用笔记本摄像头就能稳定地连续默念中文长句。

本次查阅产品官网、应用商店、项目文档及部分公开源码。下列功能和数据来自各项目，未独立安装横测。列出下载入口仅说明页面提供入口。上架、可下载与识别效果分开判断。链接可直接查看原始资料。

## 01　独立桌面应用

第一阶段的用户把光标放在 Codex、编辑器或聊天框，按快捷键，无声说一句，确认后写入。

| 产品与状态 | 已公开的能力 | 对默词的启发 |
| --- | --- | --- |
| [LipCN](https://github.com/BryceYuuu/LipCN) · 中文开源原型 | Apple 芯片 Mac 的摄像头识别普通话，右 Command 启停，最多三个候选，能改字并输入其他应用。支持个人口型训练。 | 优先比较普通话首选命中率与校准时间。作者未发布自己的适配参数，新用户需要自行训练。[中文安装条件](https://github.com/BryceYuuu/LipCN/tree/main/desktop/mandarin) |
| [Lippy](https://lippy.dev/) · Mac 下载版 | 按键默念，短口令可展开成预设长文。支持个人校准、双候选、点头确认、摇头取消，还可按应用改变文风。 | 最像“默念跑测试，填入完整提示词”。未核实中文唇读支持。[项目说明](https://github.com/farajgrow/lippy)要求自备 Claude API 密钥，视觉模型另有[非商业限制](https://github.com/farajgrow/lippy/blob/main/MODEL_LICENSE.md)。 |
| [lip-dictation](https://github.com/batanus/lip-dictation) · Claude Code 插件原型 | Mac 本地读取英语口型，支持个人训练。[插件代码](https://github.com/batanus/lip-dictation/blob/main/hooks/register.tsx)把识别内容插入 Claude Code 提示框，供发送前检查。 | 编程场景最接近。输入目标是 Claude Code，不能当作 Codex 原生集成。 |
| [Lipflow](https://github.com/amywork777/lipflow) · 跨平台开源工具 | Mac 有原生下载版，另有支持 Mac、Windows、Linux 的 Python 版。普通摄像头、按键录入、写入光标处。Python 版可训练个人口型，可选大模型纠错。 | [Codex CLI](https://github.com/amywork777/lipflow/blob/main/lipflow/cleanup.py)在这里用于纠错。Mac 原生版尚未包含个人训练。LipCN 从这个项目发展而来。 |
| [Comilla](https://comilla.app/) · Mac 下载版 | 下载版识别英语，支持边读边写、只匹配已保存的短句，以及离线运行。 | 最适合研究如何在“没把握就不输入”和“尽量猜一句”间取舍。[评测记录](https://github.com/IgnacioNavarro/comilla/blob/main/docs/evaluation.md)单列了词表外误匹配。 |
| [Kespora Silent Whisper](https://kespora.co/) · Windows 11 下载版 | 英语口型、实时草稿、个人词表，直接写入当前应用。 | 适合参考 Windows 体验。默认弱声增强会用麦克风，需要关闭 Faint Whisper Boost 才是纯视觉模式。 |

## 02　系统级 AI 输入法

第二阶段需要处理连续的陌生句子、上下文纠错与个人用词。能切换成系统键盘，只能证明已经接入输入框。

| 产品与状态 | 已公开的能力 | 主要限制 |
| --- | --- | --- |
| [SilentInput Lab](https://github.com/FerryCorleone/SilentInput) · 普通话系统输入法原型 | 在 macOS 添加输入源，iPhone TrueDepth 采集口型，Mac 本地识别。支持个人校准、整句候选重排、标点和拼音改字。 | 需要配套 iPhone 并自行编译。按停后整段提交，长段仍可能偏离原意。项目提示手机到 Mac 的传输未加密，限可信私网。 |
| [Voiceless](https://apps.apple.com/us/app/voiceless-silent-dictation/id6841209482) · 美区 iPhone 已上架 | 第三方键盘支持正常说话、轻声和无声三种方式，设备本地处理，记住改过的词。静默取景由配套应用与浮条完成。 | 商店明确只支持英语。改错记忆针对用词，不能据此判断视觉模型也在训练。[Mac 版](https://voiceless.cc/download/)标为测试版。 |
| [Silent Dictate](https://github.com/Ember2819/silent-dictate) · Android 开源键盘 | 键盘内切换打字和前摄唇读，识别在设备上运行，可选外部语言模型整理文本。 | 英语唇读。打开在线纠错后文字会发往外部服务。模型限研究和非商业用途。 |
| [LipLark 默鸣](https://github.com/dropxhq/liplark) · 普通话研究原型 | 研究摄像头连续唇读和分段字幕，目标接入 Rime。 | 项目明确写明 Rime 插件尚未实现，当前只适合作为技术观察对象。 |

## 03　用户可能直接选用的替代品

| 替代方案 | 用户能完成什么 | 竞争发生在哪里 |
| --- | --- | --- |
| [undervoice](https://undervoice.net/zh-cn/) · [中国区商店](https://apps.apple.com/cn/app/id6796285350) | 对贴近嘴边的 iPhone 小声说话，Mac 本地识别中文和技术术语，写入 Codex、Claude Code 等输入框。 | 咖啡馆、办公室的中文编程指令。仍需收音。 |
| [豆包输入法](https://apps.apple.com/cn/app/id6752316550) | 轻声说话、中英混输、上下文联想、智能文字整理，也可键盘输入。 | 用户是否愿意更换日常输入法。轻声语音仍需收音。 |
| [Wispr Flow](https://wisprflow.ai/) · [闪电说](https://shandianshuo.cn/) · [Typeless](https://www.typeless.com/) | 跨应用语音输入、个人词典、文字整理。闪电说还可结合屏幕上下文组织回复。 | 一旦环境允许说话，用户会直接比较稿件质量、延迟和修改次数。 |
| [Raycast Snippets](https://www.raycast.com/core-features/snippets) · [Espanso](https://espanso.org/) | 用缩写展开预设长文，完全无声，无需摄像头。 | 图书馆里的固定指令。默词要证明加入校准、等待和纠错后，仍能省时或减少手部操作。 |

## 04　如何判断识别效果

- **LipCN** 的作者用自己的 63 句训练，在固定 39 句上测得汉字错误率 42.2%，整句全对 4 句。同一组也用于挑选训练轮次，结果可能偏乐观。[训练日记](https://github.com/BryceYuuu/LipCN)
- **SilentInput Lab** 的单人 36 句真实无声补录中，加整句评分和深度网格校准后，汉字错误率 46.35%，首选整句全对 1 句。项目将这组数据标为开发诊断。[实验记录](https://github.com/FerryCorleone/SilentInput/blob/main/RESULTS.md)
- **Comilla** 用四人的 68 段无声英语素材测试固定短句，词表包含答案，43 段正确，20 段拒识，5 段超长。它还另测了移除答案后的误匹配。[评测记录](https://github.com/IgnacioNavarro/comilla/blob/main/docs/evaluation.md)
- **默词目前的证据** 来自正常发声视频，仅使用画面。给定 203 条候选时，205 段里有 193 段首选命中。另一项自由听写汇总中，个人校准最多 15 轮后，469 段有 17 段整句全对。两项任务不同，也都无法代表图书馆里的真实默念。

汉字错误率按替换、删除与插入总数除以参考字数计算。它与整句全对率是两个指标。上述项目的说话人、语言、词表及评测方法不同，不能据此排名。

## 05　建议优先验证的产品假设

**第一阶段**　普通笔记本摄像头、几分钟个人校准、中文口令、确认后填进 Codex。用相同任务对比键盘缩写，记录从开始到正确填入的总耗时、一次成功率、误触发率和改字数。特意测试“跑测试”和“别跑测试”，以及词表里没有的句子。

**第二阶段**　保留短句输入，单独测跨人、隔天、换光线的真实无声新句。分别报告字错误率、整句全对率、数字与否定词误改率。对同一段口型保留纠错前后两个版本，检查语言模型有没有把错意写得更通顺。

**商业发布前**　将代码、模型权重和训练数据分开核对授权。Mochi 当前中文基线为研究用途，不能默认直接商用。参见 [CNVSRC 相关许可](https://github.com/liu12366262626/CNVSRC2025/blob/e5c4454016ba4eef9e586e77dd58e8981bb5c3e1/VSR/LICENSE) 与 [Chinese-LiPS 数据卡](https://huggingface.co/datasets/BAAI/Chinese-LiPS)。
