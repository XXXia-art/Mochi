"""Small optional calibrator trained on the user's own corrected clips.
The backbone is always frozen. This module takes cached feature sequences,
never video, as training input.
"""

import itertools
import random

import torch
from torch import nn
from torch.nn import functional as F


class Residual(nn.Module):
    def __init__(self, width=96, drop=0.22):
        super().__init__()
        self.down = nn.Linear(768, width)
        self.up = nn.Linear(width, 768)
        self.drop = nn.Dropout(drop)
        nn.init.zeros_(self.up.weight)
        nn.init.zeros_(self.up.bias)

    def forward(self, x):
        z = self.drop(F.layer_norm(x, (768,)))
        h = F.silu(self.down(z))
        return x + self.up(self.drop(h))

    def save(self, path):
        torch.save({"width": self.down.out_features, "weights": self.state_dict()}, path)

    @classmethod
    def load(cls, path, device="cpu"):
        data = torch.load(path, weights_only=True, map_location="cpu")
        if not isinstance(data["width"], int) or not 1 <= data["width"] <= 1024:
            raise ValueError("校准层宽度无效")
        op = cls(data["width"])
        op.load_state_dict(data["weights"], strict=True)
        return op.to(device).eval()


def fit(net, examples, epochs=5, batch=6, lr=0.002, width=96, seed=43, aux=0.0, callback=None):
    """Each example is (T x D hidden, reference string)."""
    if not examples:
        raise ValueError("需要带有原文的个人样本")
    if not 1 <= epochs <= 100:
        raise ValueError("训练轮数范围为 1 到 100")
    if not 1 <= batch <= 32:
        raise ValueError("批量范围为 1 到 32")
    if torch.is_inference_mode_enabled():
        raise RuntimeError("需要梯度模式")
    torch.manual_seed(seed)
    randomizer = random.Random(seed)
    device = net.device
    data = []
    for h, text in examples:
        ids = net.labels(text)
        if not ids or len(h) < len(ids) + sum(i == j for i, j in itertools.pairwise(ids)):
            raise ValueError("文字长度与画面不符")
        data.append((h.to(device).clone().detach(), ids))
    model = Residual(width).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.03)
    for epoch in range(1, epochs + 1):
        randomizer.shuffle(data)
        model.train()
        total = 0.0
        for pos in range(0, len(data), batch):
            part = data[pos : pos + batch]
            hiddens, targets = zip(*part)
            lengths = [len(h) for h in hiddens]
            merged = torch.cat(hiddens)
            new = model(merged)
            log_probs = net.ctc(new).log_softmax(-1)
            padded = nn.utils.rnn.pad_sequence(log_probs.split(lengths))
            y = torch.tensor([c for seq in targets for c in seq], device=device, dtype=torch.long)
            base = F.ctc_loss(
                padded,
                y,
                torch.tensor(lengths),
                torch.tensor([len(y) for y in targets]),
                blank=0,
                reduction="mean",
            )
            loss = base + 0.15 * (new - merged).square().mean()
            if aux:
                dloss = 0
                for h, seq in zip(new.split(lengths), targets):
                    dec = net.decoder(h[None])
                    dloss = dloss - dec.score([seq])[0] / (1 + len(seq))
                loss = loss + aux * dloss / len(targets)
            if not torch.isfinite(loss):
                raise RuntimeError("校准损失非有限，原模型未被修改")
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 3.0)
            opt.step()
            total += base.item() * len(part)
        if callback:
            callback(epoch, model.eval(), total / len(data))
    return model.eval()
