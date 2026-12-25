"""Compare paired outputs on lossless mouth videos, without feeding references to a decoder."""

import json
import time
from pathlib import Path
import cv2
import numpy as np
import torch
from mochi.recognize import Reader, rerank
from mochi.search import search
from mochi.resources import check
from mochi.video import read_crops, prepare
from stream import planned
from upstream import config, predict


@torch.no_grad()
def main():
    cv2.setNumThreads(1)
    check("../mochi_zh/models")
    reader = Reader("../mochi_zh/models")
    net = reader.net
    assert reader.adapter is None
    cfg = config("pilot")
    tok = predict.TextTransform().token_list
    assert tok[2:-1] == net.tokens[2:-1]
    ref = predict.E2E(len(tok), cfg.model.visual_backbone).eval()
    ref.load_state_dict(
        torch.load(
            cfg.infer_ckpt_path, map_location="cpu", weights_only=True, mmap=True
        ),
        strict=True,
    )
    assert len(net.w) == len(ref.state_dict()) and all(
        torch.equal(net.w[k], v) for k, v in ref.state_dict().items()
    )
    print("all", len(net.w), "weight tensors/buffers identical")
    narrow = predict.get_beam_search_decoder(ref, tok, ctc_weight=0.3, beam_size=6)
    assert narrow.pre_beam_size == 9

    def upstream6(hidden, k):
        narrow.pre_beam_size = k
        hyps = narrow(hidden[0])
        txt = predict.add_results_to_json([hyps[0].asdict()], tok)
        return txt.replace("▁", " ").strip().replace("<eos>", "")

    folder = Path("work/check")
    folder.mkdir(exist_ok=True)
    todo = planned()
    for key in list(todo):
        if (folder / f"{key}.json").is_file():
            del todo[key]
    while todo:
        for key in list(todo):
            path = Path("work/roi", key + ".avi")
            if path.with_suffix(".failed").exists():
                del todo[key]
                continue
            if not path.is_file():
                continue
            start = time.monotonic()
            video = predict.torchvision.io.read_video(str(path), pts_unit="sec")[0]
            x = predict.video_pipeline(video.permute(0, 3, 1, 2).contiguous())
            frames = read_crops(path)
            assert np.array_equal(
                video.numpy(), np.broadcast_to(frames[..., None], video.shape)
            )
            xn = prepare(frames, "cpu")
            h, _ = ref.encoder(x[None], None)
            hf = net.encode(x[:, 0][None])
            hnative = reader.features(frames)
            scores = ref.ctc.ctc_lo(h)
            err = (scores - net.ctc(hf)).abs()
            stats = dict(
                frames=len(x),
                input_max=float((x[:, 0] - xn).abs().max()),
                hidden_max=float((h - hf).abs().max()),
                logit_max=float(err.max()),
                logit_mean=float(err.mean()),
                argmax_diff=int((scores.argmax(-1) != net.ctc(hf).argmax(-1)).sum()),
            )
            pred = {}
            # First invoke the unchanged default path, no phrase bank, no adaptation.
            current = reader.recognize(hnative)
            pred["current"] = current["text"]
            pred["greedy"] = current["direct"]
            # Keep upstream features constant while swapping decoders and settings.
            pred["official6_60"] = upstream6(h, 60)
            pred["official6_24"] = upstream6(h, 24)
            paths = search(net, h, beam=6)

            def choose(ps, ctc, rev, bonus):
                if not ps:
                    return ""
                return net.text(max(ps, key=lambda p: p.rank(ctc, rev, bonus)).ids)

            pred["forward6"] = choose(paths, 0.30, 0, 0)
            pred["reverse6"] = choose(paths, 0.30, 0.25, 0)
            pred["ctc10"] = choose(paths, 0.10, 0.25, 0)
            pred["reranked6"] = choose(paths, 0.10, 0.25, -0.5)
            assert not paths or pred["reranked6"] == net.text(rerank(paths)[0].ids)
            pred["same_features"] = reader.recognize(h)["text"]
            pred["same_tensor"] = reader.recognize(hf)["text"]
            # A second width test in the faster implementation. Match the pre-beam limit.
            p60 = search(net, h, beam=6, pool=60, reverse=0)
            pred["forward6_60"] = choose(p60, 0.3, 0, 0)
            wide = search(net, h, beam=40, pool=60)
            pred["forward40_60"] = choose(wide, 0.3, 0, 0)
            pred["reranked40_60"] = choose(wide, 0.10, 0.25, -0.5)
            record = {"id": key, "stats": stats, "outputs": pred}
            f = folder / (key + ".json")
            f.with_suffix(".tmp").write_text(json.dumps(record, ensure_ascii=False))
            f.with_suffix(".tmp").replace(f)
            del todo[key]
            print(
                key,
                "remaining",
                len(todo),
                "time",
                round(time.monotonic() - start, 2),
                stats,
                flush=True,
            )
        if todo:
            time.sleep(1)


if __name__ == "__main__":
    main()
