"""Visual matching against written Mandarin phrases, with a separate unknown decision."""

import math
import re
from dataclasses import dataclass
from functools import lru_cache

import torch
from torch.nn.functional import ctc_loss


def han(text):
    return "".join(re.findall("[\u4e00-\u9fff]", text))


@lru_cache(maxsize=32768)
def pronunciation(text):
    from pypinyin import Style, lazy_pinyin

    return tuple(lazy_pinyin(text, style=Style.NORMAL, errors=lambda s: list(s)))


def forced_cost(logp, labels):
    """Negative log probability of each candidate, summing every CTC alignment.

    Restrict the CTC loss to columns needed in these transcripts, preserving
    their original log probabilities, to avoid a T x phrases x 4470 allocation.
    """
    if not labels:
        return []
    cols = sorted({0}.union(*labels))
    local = {v: i for i, v in enumerate(cols)}
    n = len(labels)
    data = logp[:, cols].unsqueeze(1).expand(-1, n, -1)
    lengths = torch.tensor([len(z) for z in labels], dtype=torch.long)
    targets = torch.tensor(
        [local[c] for z in labels for c in z], dtype=torch.long, device=data.device
    )
    return ctc_loss(
        data,
        targets,
        torch.full((n,), data.shape[0], dtype=torch.long),
        lengths,
        blank=0,
        reduction="none",
    ).tolist()


@dataclass
class Phrase:
    text: str
    ids: tuple
    syllables: tuple


@dataclass
class Match:
    text: str
    cost: float
    extra: float
    sounds: tuple


class PhraseBank:
    def __init__(self, model, texts):
        self.model = model
        self.bank = []
        self.groups = {}
        for i, char in enumerate(model.tokens):
            if i > 1 and han(char):
                self.groups.setdefault(pronunciation(char)[0], []).append(i)
        seen = set()
        for raw in texts:
            text = han(raw)
            if re.search("[a-zA-Z0-9]", raw):
                raise ValueError("请把数字或字母改写成实际念出的汉字")
            if not text or text in seen:
                continue
            if len(text) > 64:
                raise ValueError("口令最长 64 个汉字")
            syllables = pronunciation(text)
            if len(syllables) != len(text) or not all(
                s in self.groups or ch in model.lookup for ch, s in zip(text, syllables)
            ):
                raise ValueError("含有不支持的字音：" + text)
            self.bank.append(Phrase(text, tuple(model.labels(text)), syllables))
            seen.add(text)
        if not self.bank:
            raise ValueError("没有可识别的中文口令")

    def rank(self, logits, mix=1.0, normalize=True):
        logp = logits.log_softmax(-1)
        sums = {}
        max_log = logp.max(-1).values.sum().item()
        # Combine character evidence with all vocabulary characters that share
        # a tone-free pinyin spelling. Contextual readings come from the phrase.
        columns = [logp[:, 0]]
        table = {}
        labels = []
        for entry in self.bank:
            seq = []
            for idx, s in zip(entry.ids, entry.syllables):
                if (idx, s) not in table:
                    if s not in sums:
                        group = self.groups.get(s, [idx])
                        sums[s] = torch.logsumexp(logp[:, group], dim=-1)
                    char = (
                        logp[:, idx]
                        if idx != 1
                        else sums[s] - math.log(max(1, len(self.groups[s])))
                    )
                    evidence = (1 - mix) * char + mix * sums[s]
                    table[(idx, s)] = len(columns)
                    columns.append(evidence)
                seq.append(table[(idx, s)])
            labels.append(seq)
        scores = []
        data = torch.stack(columns, dim=-1)
        for i in range(0, len(labels), 64):
            scores.extend(forced_cost(data, labels[i : i + 64]))
        # The maximum-path score is a common reference, not a calibrated probability.

        ranked = []
        for candidate, score in zip(self.bank, scores):
            n = len(candidate.ids)
            deficit = (score + max_log) / n
            ranked.append(
                Match(
                    candidate.text, deficit if normalize else score, deficit, candidate.syllables
                )
            )
        return sorted(ranked, key=lambda z: z.cost)

    @staticmethod
    def decide(ranked, limit=2.75, margin=0.75):
        if not ranked or not math.isfinite(ranked[0].cost) or ranked[0].extra > limit:
            return "unknown", []
        first = ranked[0]
        tied = [r for r in ranked[1:] if r.sounds == first.sounds]
        gap = (ranked[1].cost - first.cost) if len(ranked) > 1 else math.inf
        if tied or gap < margin:
            return "ambiguous", ([first] + tied + [r for r in ranked[1:] if r not in tied])[:3]
        return "candidate", [first]
