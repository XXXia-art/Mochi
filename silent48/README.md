# 默词 · 普通话无声数据工具包

**先打开 [SOURCES.html](SOURCES.html)。** 这份可离线浏览的报告汇总了两项普通话无声口型研究，附来源、申请邮件草稿和标签。未取得两项研究的原始视频，包内不含任何参与者画面。没有代发申请，也没有用这些资料训练模型。原中文识别模型沿用之前版本，仍限个人学习与非商业研究。使用前请阅读 [NOTICE.md](NOTICE.md)。

## 文件速查

| 文件 | 用途 |
|---|---|
| [SOURCES.html](SOURCES.html) · [SOURCES.md](SOURCES.md) | 研究与获取条件核查。HTML 还内嵌两封可下载的草稿和 59 条公开文本。 |
| [sources/public-prompts-59.csv](sources/public-prompts-59.csv) | 清华论文图 4 的 44 条口令和 Beyond Voice 代码的 15 条原句，每行附出处。没有视频。 |
| [清华申请稿](sources/request-Lip-Interact.txt) · [Beyond Voice 申请稿](sources/request-Beyond-Voice.txt) | 中文和英文邮件，署名需如实补全。是否提供数据、能否用于微调或产品，以作者回复和协议为准。 |
| [Mochi-Silent-48.html](Mochi-Silent-48.html) · [自采文本](prompts-48.csv) | 48 句自采方案，含固定口令和否定句，和前述 59 条文字分开。 |
| [prepare_beyond.py](prepare_beyond.py) | 核对已获许可的 Beyond Voice 本地标注与嘴部片段，输出分组清单。 |
| [score_commands.py](score_commands.py) | 按固定的 16 句口令表检查自采测试集，单独报告否定句误判。 |

## 先用自己录的 8 句检查流程

1. 解压后用桌面版 Chrome 或 Edge 打开 Mochi-Silent-48.html，点击“开启摄像头”。只需相机权限，不需要联网或麦克风。若浏览器禁止本地文件访问相机，可在工具包目录执行 `python -m http.server 8080 --bind 127.0.0.1`，用同一台电脑打开 http://127.0.0.1:8080/Mochi-Silent-48.html，结束后用 Ctrl+C 关闭服务。
2. 只录自己，正对光源，用平常的口型默念提示文字，避免出声或耳语。录完核对嘴部回放，点“确认无声并继续”。页面按本人确认记录，无法自动验证是否真的无声。
3. 前 8 句包括 4 句学习、2 句验证、2 句测试，适合先验证流程。可随时导出，继续时重新开启相机。页面刷新后不能恢复进度。录完 48 句再导出完整包，评分时请使用最新导出的文件。
4. 将导出的 mochi-silent-48.zip 放在 start.py 旁边，不需要解压样本包。它包含 25 帧/秒的 96 × 96 灰度嘴部画面、文本和分组。文件未加密，可能识别个人。请保存在自己的受信任设备上。

### 怎样评分

以下命令在解压后的工具包目录执行。使用 64 位 Python 3.11 或 3.12。首次准备会联网安装依赖，并校验约 1.14 GB 的模型资源，建议预留 4 GB。已安装旧版的用户也可以用旧版独立环境运行本包的 score_commands.py，配合 `--root` 指向旧版根目录。模型参数不随包分发。

```sh
python start.py --prepare-only
python start.py --offline --commands mochi-silent-48.zip
```

口令测试只读取测试分组，固定使用 phrases.txt 的 16 条候选。它既不更新模型也不执行任何指令。完整包的 28 条测试句分为三类。

| 字段 | 数量 | 解读 |
|---|---:|---|
| command | 16 | correct 是准确命中的数量，wrong_candidate 是错误的唯一候选数。 |
| negated | 8 | false_candidate 是给出了任意单一口令的次数。opposite_candidate 统计把否定句识别成被否定命令的次数。opposite_in_options 还包含歧义候选中出现该命令的情况。 |
| other | 4 | 词表外的普通句子。false_candidate 表示误认成某一口令的次数。 |

ambiguous 表示存在多个候选，unknown 表示拒识。两者都不能记为准确命中。分组较小，请优先看逐句错误。若 complete 为 false，以上分母按实际录制数计算。请勿据此推算人群准确率。

### 自由听写和个人校准

```sh
python start.py --offline --samples mochi-silent-48.zip
```

自由听写会在 16 句学习组上试验个人校准，4 句验证组选轮次，最后在未参与校准的 28 句上计算字错误率和整句全对数。这里不限定候选口令，也不把否定句当作应该拒绝的输入。可另加 `--out personal.pt`，仅在验证结果改善且路径未占用时保存个人校准文件。校准针对自由听写，不改变独立的口令评分器。测试集一旦用于调参，请换一组全新句子复测。

## 获得 Beyond Voice 许可后

仅需作者的 labels.csv 和已裁剪的 segments/mouth 目录。输入应符合 [make_labels.py](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/make_labels.py) 与 [crop_mouth.py](https://github.com/yc-li20/Beyond-Voice-EMG-Speech/blob/e1ec8e8190b9629648a90bd4bb9c12d360f086e7/crop_mouth.py) 的格式。默认不联网，也不会生成伪造的视频。只看标签可用标准 Python。

```sh
python prepare_beyond.py /path/to/labels.csv
```

同时核对视频需要 OpenCV。以下命令使用上面安装的环境，Windows 请将 `.venv/bin/python` 换成 `.venv\Scripts\python.exe`。替换路径并使用尚未存在的输出目录。

```sh
.venv/bin/python prepare_beyond.py /path/to/labels.csv --mouth /path/to/segments/mouth --out split-speaker
.venv/bin/python prepare_beyond.py /path/to/labels.csv --mouth /path/to/segments/mouth --out split-joint --protocol joint
```

- **speaker** 把 P01–P03 用于学习、P04 验证、P05 测试。只隔离人，允许原句重叠，适合固定词表对照。请勿将有重叠原句的清单交给默词个人校准器。
- **joint** 在隔离人的基础上隔离原句。情感任务按句子编号 1–3、4、5 分为三组，指令任务分别取 1–6、7–8、9 和 A。只保留人和句子属于同一分组的组合。若所有试次齐全，预计是 135、15、15 段。少量固定短句只能用于试验。
- 脚本用已标注的发声模式和三位编码交叉核对，检查普通话映射、文件编号、路径、可解码性、帧率、画面尺寸、静止和完全相同的灰度帧序列。输出仅含清单及统计，不复制视频。未提供某一分组时不生成对应 CSV。它无法核实参与者当时是否真的发声，也不能自动判断裁剪是否准确或所有镜像与近重复片段。先人工抽检，并确认人和原片没有跨组。
- 在协议允许的情况下，可用 `.venv/bin/python run.py evaluate split-joint/test.csv --aligned` 对原始模型做独立听写评估。请先确认 test.csv 存在。若作者提供的实际格式有变化，先按对方说明修订映射，不能把未通过检查的样本强行归入无声组。

## 验证与重建

本包在 Linux、Chromium 和 Python 3.12 上完成模拟摄像头 48 句采集、导出、样本读取、固定口令评分流程测试。未测真实无声准确率，未用模拟画面调整识别参数。数据检查单元测试仅使用临时生成的标签和几何图案。

```sh
.venv/bin/python -m unittest discover -s tests -v
cd collector
npm ci
npm test
node build.mjs ../models/face_landmarker.task ../Mochi-Silent-48.html
```

构建页使用 Node.js 22.12 或更高版本。通过安装器取得定位模型后，在 collector 目录运行最后一行即可重建。如果只用成品页面采样，可跳过以上安装及重建步骤。
