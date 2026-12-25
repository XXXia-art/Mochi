"""Extract the 100 Mandarin phrase prompts from the original corpus.docx.

Source: Jian Zhou (2025), An Audio-Visual Whisper Database in Chinese,
https://doi.org/10.5281/zenodo.17424107, CC BY 4.0
https://creativecommons.org/licenses/by/4.0/
Original file: https://zenodo.org/records/17424107/files/corpus.docx?download=1

The output uses IDs 104..203, removing spaces, pinyin, separators and
punctuation. Original Chinese spelling is preserved, including 震憾 in
item 192. These are written prompts, not separately verified transcripts.
Example: python labels.py /path/to/corpus.docx --out labels.json
"""

import argparse
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

SHA256 = "a40ba92326ea257b21883c1f0c313e6a37c11698f7ad85c3fc057b157dfb784d"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
HAN = re.compile(r"[\u4e00-\u9fff]")
HERE = Path(__file__).resolve().parent


def extract(source):
    raw = Path(source).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError(
            "Expected the original corpus.docx from Zenodo record 17424107"
        )
    with ZipFile(io.BytesIO(raw)) as z:
        document = ET.fromstring(z.read("word/document.xml"))
        numbers = ET.fromstring(z.read("word/numbering.xml"))

    # Word auto-numbers exactly one prompt in this section. The digit 133
    # is present in the level definition, not the displayed text runs.
    num_to_abstract = {
        x.attrib[W + "numId"]: x.find(W + "abstractNumId").attrib[W + "val"]
        for x in numbers.iter(W + "num")
    }
    start = {
        x.attrib[W + "abstractNumId"]: int(x.find(f"{W}lvl/{W}start").attrib[W + "val"])
        for x in numbers.iter(W + "abstractNum")
    }
    labels = {}
    in_phrases = False
    for para in document.iter(W + "p"):
        text = "".join(t.text or "" for t in para.iter(W + "t")).strip()
        if text == "短语语料：":
            in_phrases = True
            continue
        if not in_phrases or not HAN.search(text):
            continue
        m = re.match(r"^(\d{3})\s*[.．]", text)
        if m:
            number = int(m[1])
        else:
            node = para.find(f"{W}pPr/{W}numPr/{W}numId")
            if node is None:
                raise ValueError(f"Missing Word numbering in {text!r}")
            number = start[num_to_abstract[node.attrib[W + "val"]]]
            if number != 133:
                raise ValueError(f"Unexpected automatic numbering: {number}")
        if number != 104 + len(labels):
            raise ValueError(f"Missing, duplicate or out-of-order ID near {number}")
        labels[str(number)] = "".join(HAN.findall(text))
    if len(labels) != 100 or len(set(labels.values())) != 100:
        raise ValueError("Expected 100 different Mandarin phrases")
    return labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("docx", type=Path, nargs="?", default=HERE / "corpus.docx")
    parser.add_argument("--out", type=Path, default=HERE / "labels.json")
    args = parser.parse_args()
    labels = extract(args.docx)
    args.out.write_text(
        json.dumps(labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"{args.out}: {len(labels)} prompts, {sum(map(len, labels.values()))} characters"
    )


if __name__ == "__main__":
    main()
