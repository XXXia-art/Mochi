"""Mark characters with strong joint support without changing the transcription.

This veto can hide low-evidence characters. Its internal threshold is not an
accuracy estimate. All three scores come from one visual model.
"""

import math

import torch


def token_support(net, h, ids, logits=None):
    if len(ids) == 0:
        return []
    if logits is None:
        logits = net.ctc(h)[0]
    p = logits.log_softmax(-1)
    # Align a character path using Viterbi over interleaved blank states.
    table = torch.tensor([0] + [k for c in ids for k in (c, 0)], device=p.device)
    obs = p[:, table]
    n = obs.size(1)
    prev = p.new_full((n,), -1e15)
    prev[0] = 0
    allow = torch.zeros_like(prev, dtype=torch.bool)
    allow[2:] = (table[2:] != 0) & (table[2:] != table[:-2])
    history = []
    for x in obs:
        one = torch.nn.functional.pad(prev[:-1], (1, 0), value=-1e15)
        two = torch.nn.functional.pad(prev[:-2], (2, 0), value=-1e15)
        val, how = torch.stack([prev, one, two.masked_fill(~allow, -1e15)]).max(0)
        prev = val + x
        history.append(how)
    dst = n - 1 if prev[-1] >= prev[-2] else n - 2
    hist = torch.stack(history).tolist()
    peak = [-100.0 for _ in ids]
    ev = obs.tolist()
    for t in range(len(hist) - 1, -1, -1):
        if dst % 2:
            peak[dst // 2] = max(peak[dst // 2], ev[t][dst])
        dst -= hist[t][dst]

    def forced(rev):
        labels = ids[::-1] if rev else ids
        x = torch.tensor([net.eos] + list(labels[:-1]), device=p.device)[None]
        logits = net.decoder(h, reverse=rev).run(x)[0][0]
        vals = logits[torch.arange(len(ids), device=p.device), list(labels)].tolist()
        return vals[::-1] if rev else vals

    fwd, rev = forced(False), forced(True)
    return list(zip(peak, fwd, rev))


def supported(net, h, ids, agree, logits):
    if not ids or not any(agree):
        return "□" * len(ids)
    support = token_support(net, h, ids, logits)
    threshold = math.log(0.90) * 3
    return "".join(
        net.tokens[i] if i > 1 and match and a + b + c >= threshold else "□"
        for i, match, (a, b, c) in zip(ids, agree, support)
    )
