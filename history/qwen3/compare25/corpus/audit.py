"""Check the normal-speech subset, offline. Summaries contain no images or labels."""

import csv
import hashlib
import json
import subprocess
from collections import Counter

from fetch import HERE, plan


def inspect(path):
    """Read packet timestamps only. Counts omit timeline holes in AVI files."""
    data = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "packet=pts_time:stream=codec_type,codec_name,nb_frames,width,height,r_frame_rate",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    if len(data["streams"]) != 1:
        raise ValueError(f"Unexpected auxiliary streams in {path.name}")
    stream = data["streams"][0]
    if stream["codec_type"] != "video" or stream["r_frame_rate"] != "30/1":
        raise ValueError(f"Unexpected input stream in {path.name}")
    indices = [round(float(p["pts_time"]) * 30) for p in data["packets"]]
    count = int(stream["nb_frames"])
    if (
        not indices
        or indices != sorted(set(indices))
        or not 0 <= indices[0] <= indices[-1] < count
    ):
        raise ValueError(f"Invalid packet timeline in {path.name}")
    return {
        "id": path.stem,
        "width": stream["width"],
        "height": stream["height"],
        "video_codec": stream["codec_name"],
        "timeline_steps": count,
        "packets": len(indices),
        "missing_steps": count - len(indices),
        "max_gap": max(b - a - 1 for a, b in zip([-1] + indices, indices + [count])),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main():
    with (HERE / "manifest.csv").open(encoding="utf-8", newline="") as f:
        manifest = list(csv.DictReader(f))
    pairs = [(r["speaker"], int(r["number"])) for r in manifest]
    expected = plan()
    if pairs != [x for x in expected if x in pairs]:
        raise ValueError("Unexpected manifest content or order")
    stats = []
    for record, (speaker, number) in zip(manifest, pairs):
        ident = f"{speaker}_{number}"
        if record["id"] != ident or record["video"] != f"inputs/{ident}.avi":
            raise ValueError(f"Unexpected filename in {record}")
        stats.append(inspect(HERE / record["video"]))
    if len({s["sha256"] for s in stats}) != len(stats):
        raise ValueError("Duplicate video file")
    print(
        json.dumps(
            {
                "clips": len(stats),
                "complete": pairs == expected,
                "format_counts": dict(
                    Counter(
                        f"{s['width']}x{s['height']} {s['video_codec']}" for s in stats
                    )
                ),
                "total_30fps_steps": sum(s["timeline_steps"] for s in stats),
                "packets": sum(s["packets"] for s in stats),
                "missing_histogram": dict(Counter(s["missing_steps"] for s in stats)),
                "max_consecutive_missing": max(s["max_gap"] for s in stats),
                "detail": stats,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
