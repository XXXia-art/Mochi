"""Inference-only implementation for the CNVSRC 2025 Mandarin VSR checkpoint.

This code reads a plain state dict. No Lightning, CUDA extensions, FFmpeg audio
decoding, network access or dynamically imported third-party model code.
"""

import math
from pathlib import Path

import torch
from torch.nn import functional as F

DIM, HEADS = 768, 12
SCALE = math.sqrt(DIM)


def sinusoids(position):
    rate = torch.exp(
        torch.arange(0, DIM, 2, dtype=torch.float32, device=position.device)
        * (-math.log(1e4) / DIM)
    )
    angles = position.float()[:, None] * rate
    return torch.stack((angles.sin(), angles.cos()), dim=-1).flatten(1)


def heads(x):
    return x.unflatten(-1, (HEADS, DIM // HEADS)).transpose(-3, -2)


def join(x):
    return x.transpose(-3, -2).flatten(-2)


class Network:
    def __init__(self, folder, device="cpu"):
        folder = Path(folder)
        self.device = torch.device(device)
        units = [
            s.split() for s in (folder / "char_units.txt").read_text(encoding="utf8").splitlines()
        ]
        if len(units) != 4468 or any(int(r[1]) != i for i, r in enumerate(units, 1)):
            raise ValueError("词表与模型不匹配")
        self.tokens = [""] + [r[0] for r in units] + [""]
        self.tokens[1] = "□"
        self.lookup = {ch: i for i, ch in enumerate(self.tokens) if i > 1 and ch}
        self.eos = len(self.tokens) - 1
        self.w = torch.load(folder / "cn25.pth", map_location="cpu", weights_only=True, mmap=True)
        if device != "cpu":
            self.w = {name: value.to(self.device) for name, value in self.w.items()}
        self.folded = {}
        self._prepare_cnn()

    def text(self, ids):
        return "".join(self.tokens[i] for i in ids)

    def labels(self, text):
        return [self.lookup.get(ch, 1) for ch in text]

    def _prepare_cnn(self):
        # Merge frozen batch normalization parameters, keep channel-last conv filters.
        base = "encoder.frontend."

        def fold(c, b):
            conv, norm = base + c, base + b + "."
            mult = self.w[norm + "weight"] * torch.rsqrt(self.w[norm + "running_var"] + 1e-5)
            bias = self.w[norm + "bias"] - mult * self.w[norm + "running_mean"]
            filt = self.w[conv + ".weight"]
            filt = filt * mult.view(-1, *([1] * (filt.ndim - 1)))
            fmt = torch.channels_last if filt.ndim == 4 else torch.channels_last_3d
            self.folded[c] = (filt.contiguous(memory_format=fmt), bias)

        fold("frontend3D.0", "frontend3D.1")
        for level in range(1, 5):
            for j in range(2):
                path = f"trunk.layer{level}.{j}."
                for k in ("1", "2"):
                    fold(path + "conv" + k, path + "bn" + k)
                if level > 1 and not j:
                    fold(path + "downsample.0", path + "downsample.1")

    def frontend(self, x):
        # x is a batch of normalized, gray 88x88 mouth crops, shape B,T,H,W.
        batch, time = x.shape[:2]
        stem = F.conv3d(
            x.unsqueeze(1), *self.folded["frontend3D.0"], stride=(1, 2, 2), padding=(2, 3, 3)
        )
        x = F.max_pool3d(F.silu(stem), (1, 3, 3), (1, 2, 2), (0, 1, 1))
        x = x.transpose(1, 2).flatten(0, 1).contiguous(memory_format=torch.channels_last)
        for level in range(1, 5):
            for j in (0, 1):
                path = f"trunk.layer{level}.{j}."
                stride = 2 if level > 1 and j == 0 else 1
                shortcut = (
                    F.conv2d(x, *self.folded[path + "downsample.0"], stride=2)
                    if stride == 2
                    else x
                )
                h = F.conv2d(x, *self.folded[path + "conv1"], stride=stride, padding=1)
                h = F.conv2d(F.silu(h), *self.folded[path + "conv2"], padding=1)
                x = F.silu(h + shortcut)
        return x.mean((2, 3)).reshape(batch, time, -1)

    def linear(self, x, p):
        return F.linear(x, self.w[p + ".weight"], self.w.get(p + ".bias"))

    def norm(self, x, p):
        return F.layer_norm(x, (DIM,), self.w[p + ".weight"], self.w[p + ".bias"], eps=1e-12)

    def feed(self, x, p):
        return self.linear(self.linear(x, p + ".w_1").relu(), p + ".w_2")

    def relative_attention(self, x, p, pos, index):
        q, k, v = (heads(self.linear(x, p + ".linear_" + c)) for c in "qkv")
        rel = heads(self.linear(pos, p + ".linear_pos"))
        local = (q + self.w[p + ".pos_bias_u"][:, None]) @ k.transpose(-1, -2)
        offsets = (q + self.w[p + ".pos_bias_v"][:, None]) @ rel.transpose(-1, -2)
        scores = local + offsets.gather(-1, index.expand_as(local))
        output = (scores / math.sqrt(DIM // HEADS)).softmax(-1) @ v
        return self.linear(join(output), p + ".linear_out")

    def conv(self, x, p):
        def point(z, key):
            return F.linear(z, self.w[p + key + ".weight"].squeeze(-1), self.w[p + key + ".bias"])

        x = F.glu(point(x, "pointwise_cov1"), dim=-1)
        x = F.conv1d(
            x.transpose(1, 2),
            self.w[p + "depthwise_conv.weight"],
            self.w[p + "depthwise_conv.bias"],
            padding=15,
            groups=DIM,
        )
        x = F.batch_norm(
            x,
            *(self.w[p + "norm." + k] for k in ("running_mean", "running_var", "weight", "bias")),
        )
        return point(F.silu(x).transpose(1, 2), "pointwise_cov2")

    def encode_features(self, features, return_layers=False):
        n = features.size(1)
        pos = sinusoids(torch.arange(n - 1, -n, -1, device=features.device))[None]
        ix = torch.arange(n, device=features.device)
        index = ix[None, :] - ix[:, None] + n - 1
        x = self.linear(features, "encoder.embed.0") * SCALE
        layers = []
        for i in range(12):
            p = f"encoder.encoders.{i}."
            x = x + 0.5 * self.feed(
                self.norm(x, p + "norm_ff_macaron"), p + "feed_forward_macaron"
            )
            x = x + self.relative_attention(
                self.norm(x, p + "norm_mha"), p + "self_attn", pos, index
            )
            x = x + self.conv(self.norm(x, p + "norm_conv"), p + "conv_module.")
            x = x + 0.5 * self.feed(self.norm(x, p + "norm_ff"), p + "feed_forward")
            x = self.norm(x, p + "norm_final")
            if return_layers and i in (5, 8, 10):
                layers.append(x)
        output = self.norm(x, "encoder.after_norm")
        return (output, layers) if return_layers else output

    def encode(self, images):
        return self.encode_features(self.frontend(images))

    def ctc(self, hidden):
        return self.linear(hidden, "ctc.ctc_lo")

    def greedy(self, logits):
        ids = logits.argmax(-1).unique_consecutive().tolist()
        return [i for i in ids if i not in (0, self.eos)]

    def decoder(self, hidden, reverse=False):
        return Decoder(self, hidden, reverse)


class Decoder:
    """Project video once; cache self-attention keys/values per active hypothesis."""

    def __init__(self, model, hidden, reverse):
        self.net = model
        self.prefix = "r_decoder." if reverse else "decoder."
        self.paths = [self.prefix + f"decoders.{i}." for i in range(3 if reverse else 6)]
        self.video = [self.kv(hidden, p + "src_attn.") for p in self.paths]
        self.positions = sinusoids(
            torch.arange(max(hidden.shape[1] + 2, 256), device=hidden.device)
        )

    def kv(self, x, p):
        return tuple(heads(self.net.linear(x, p + "linear_" + k)) for k in "kv")

    def attend(self, x, kv, p, causal=False):
        query = heads(self.net.linear(x, p + "linear_q"))
        values = F.scaled_dot_product_attention(query, *kv, is_causal=causal)
        return self.net.linear(join(values), p + "linear_out")

    def run(self, ids, history=None, offset=0):
        x = F.embedding(ids, self.net.w[self.prefix + "embed.0.weight"]) * SCALE
        x = x + self.positions[offset : offset + ids.size(1)]
        state = []
        for i, p in enumerate(self.paths):
            h = self.net.norm(x, p + "norm1")
            kv = self.kv(h, p + "self_attn.")
            if history is not None:
                kv = tuple(torch.cat((a, b), dim=2) for a, b in zip(history[i], kv))
            state.append(kv)
            x = x + self.attend(h, kv, p + "self_attn.", ids.size(1) > 1)
            x = x + self.attend(self.net.norm(x, p + "norm2"), self.video[i], p + "src_attn.")
            x = x + self.net.feed(self.net.norm(x, p + "norm3"), p + "feed_forward")
        out = self.net.linear(
            self.net.norm(x, self.prefix + "after_norm"), self.prefix + "output_layer"
        )
        return out.log_softmax(-1), state

    def score(self, hypotheses):
        end = self.net.eos
        lengths = torch.tensor([len(seq) + 1 for seq in hypotheses], device=self.positions.device)
        size = max(map(len, hypotheses)) + 1
        inputs = torch.tensor(
            [[end] + list(seq) + [end] * (size - len(seq) - 1) for seq in hypotheses],
            device=self.positions.device,
        )
        targets = inputs.roll(-1, 1)
        logits, _ = self.run(inputs)
        prob = logits.gather(-1, targets.unsqueeze(-1)).squeeze(-1)
        return (prob * (torch.arange(size, device=inputs.device)[None] < lengths[:, None])).sum(1)
