#!/usr/bin/env python3
"""Turn the spelling pair CSVs into Wylie (EWTS) pairs for a small ByT5.

One Tibetan character is 3 UTF-8 bytes, so ByT5 reads 3 tokens per character. In Wylie one letter is
1 byte, and a whole text is about 2.5x shorter, so training and decoding are about 2.5x cheaper.

Per row:
  1. the trailing tsheg/shad/spaces are cut from source and target (same as predict_ct2.py does at
     inference; they are put back by rule, so the model never learns endings),
  2. both are converted to Wylie with pyewts,
  3. the row is dropped if the target does not come back from Wylie unchanged (the model would be
     taught an output that cannot be written back as the gold text), or is empty,
  4. rows whose source/target Wylie is longer than --max-bytes are dropped (they would be cut).

Writes differing_pairs.csv and identical_pairs.csv (same columns as the input, source/target now
Wylie) and a report. Val and test rows are converted the same way, for eval_loss only.

Usage:
  python3 scripts/optimized/make_wylie_data.py --in-dir data/v12b_resplit --out-dir data/optimized/wylie_v12b
"""
import argparse
import collections
import sys
from pathlib import Path

import pandas as pd
import pyewts

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infer"))
from strip_restore import split_edge  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", default="data/v12b_resplit")
    ap.add_argument("--out-dir", default="data/optimized/wylie_v12b")
    ap.add_argument("--max-bytes", type=int, default=380)
    a = ap.parse_args()
    conv = pyewts.pyewts()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = collections.Counter()
    lens = []
    for name in ("differing_pairs.csv", "identical_pairs.csv"):
        d = pd.read_csv(Path(a.in_dir) / name, encoding="utf-8-sig")
        keep = []
        for r in d.itertuples(index=False):
            src, tgt = split_edge(str(r.source))[0], split_edge(str(r.target))[0]
            if not src or not tgt:
                report[f"{r.split}: dropped, empty after stripping the ending"] += 1
                continue
            ws, wt = conv.toWylie(src), conv.toWylie(tgt)
            if conv.toUnicode(wt) != tgt:
                report[f"{r.split}: dropped, target does not round-trip"] += 1
                continue
            if max(len(ws.encode()), len(wt.encode())) > a.max_bytes:
                report[f"{r.split}: dropped, longer than {a.max_bytes} bytes"] += 1
                continue
            lens.append(len(ws.encode()))
            report[f"{r.split}: kept"] += 1
            if conv.toUnicode(ws) != src:
                report[f"{r.split}: kept, source changes in the round trip (stack order, digits, rare marks)"] += 1
            row = r._asdict()
            row["source"], row["target"] = ws, wt
            keep.append(row)
        pd.DataFrame(keep).to_csv(out / name, index=False, encoding="utf-8-sig")
    for k in sorted(report):
        print(f"{k:90s} {report[k]:>8,}")
    s = pd.Series(lens)
    print(f"\nWylie source length in bytes: median {int(s.median())}, 95% {int(s.quantile(.95))}, 99% {int(s.quantile(.99))}, max {s.max()}")


if __name__ == "__main__":
    main()
