# 运行检查记录

2026 年 12 月 25 日，Linux x86-64，Python 3.12.14，PyTorch 2.7.1+cpu，torchvision 0.22.1+cpu，torchaudio 2.7.1+cpu，MediaPipe 0.10.35，OpenCV 4.12.0.88，ModelScope 1.33.0。无可用物理摄像头及 NVIDIA GPU。测试使用 CPU、本地视频回放和合成输入。

## 前端

- 18 项自动测试通过。代码位于 tests/test_frontend.py。给定相同关键点，裁剪结果与上游 VideoProcess 的离线调用逐像素一致。对纯色、边框和随机画面，模型输入与 predict.py 定义的处理顺序逐元素一致。
- 回放原有的 25 FPS 软件测试片段，39 帧均成功定位。活动检测保留其中 38 帧。未使用音轨。
- 另将一段 39 帧的口型动作重复两遍，中间插入 40 帧停顿，在两端增加静止画面，再转为不同帧率，检查能否自动切出两段。静止对照使用同一帧重复 80 次。结果如下。

| 回放输入 | 输入帧数 | 25 FPS 时间点 | 实际定位调用 | 自动切段 |
|---|---:|---:|---:|---:|
| 25 FPS 静止 | 80 | 80 | 80 | 0 |
| 15 FPS 双动作 | 110 | 184 | 110 | 2 |
| 30 FPS 双动作 | 220 | 184 | 184 | 2 |
| 60 FPS 双动作 | 439 | 183 | 183 | 2 |

转码取整使输入的实际时长略有差别。15 FPS 的重复画面复用定位结果。另用模拟的 10 FPS 来源确认限时 1 秒时正好覆盖 25 个时间点。上述检查说明测试输入能通过前端流程。它们不能反映真实无声中文准确率、真人误触率、现场延迟或显存需求。

## 可复查命令

在解压目录完成安装后执行。Windows 的 Python 路径见 README.md。

```bash
python3.12 bootstrap.py --offline
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python camera.py --video example.mp4 --headless --out clips
.venv/bin/python verify.py --clip clips/mouth-实际编号.npz
```

后两条需使用本人有权使用的本地视频和实际生成的文件名。安装包不含测试画面。

## 预训练权重与前向验证

- 基线提交为 91f85db4dcb8f7036d662e1538ce7c8a9c8a7804。通过 Git 在空目录拉取并复核。
- 通过魔搭 SDK 取得 model_avg_last10_cncvs_4s_30s.pth，实际大小 1,009,798,600 字节，SHA-256 为 `356e3f31cf49f10c78e181524c2920f16cea9aefa09ea86342fbd3d072a4788a`。
- 使用官方视觉网络和字表加载，strict=True 通过，参数量 252,359,652。12 帧合成输入和 38 帧嘴部回放均完成 CPU 前向。后者进入视觉模型时为 [1,38,1,88,88]，编码器输出 [1,38,768]，CTC 对数概率 [1,38,5906]，所有值均有限。没有运行汉字解码或训练。
