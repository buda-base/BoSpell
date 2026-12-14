#!/usr/bin/env python3
"""Run the particle rules over a real corpus and count which swaps fire most.

BoCorpus is mostly correct text, so a swap that fires thousands of times is more
likely a rule false positive (second-suffix ད, fixed phrase, name) than a real
error. Output: one row per (group, syllable before, found, expected), most
frequent first, with a count and one example.

Usage:
  python3 scripts/particles/corpus_audit.py --docs 20000 --botok-docs 1500 --out analysis/particles/audit
"""
import argparse
import collections
import random
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages/tibetan-particles/src"))
from tibetan_particles import GROUP_SPECS, GROUPS_NEED_BOTOK, particle_edits  # noqa: E402

PIECE = re.compile(r"[^།༎\n]+[།༎]*")


def run(docs, groups, use_botok, stats, ex, n_syl):
    for doc in docs:
        for m in PIECE.finditer(doc):
            piece = m.group(0).strip()
            if len(piece) < 4:
                continue
            n_syl[0] += piece.count("་")
            try:
                edits = particle_edits(piece, use_botok=use_botok, groups=groups)
            except Exception:
                continue
            for e in edits:
                before = piece[:e.start].rstrip("་").split("་")
                prev = before[-1] if before and before[-1] else ""
                grp = next(n for n in groups if e.found in {f for v in GROUP_SPECS[n].variants for f in v.forms})
                k = (grp, prev, e.found, e.expected)
                stats[k] += 1
                if k not in ex:
                    ex[k] = piece[max(0, e.start - 30):e.end + 20]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="external/BoCorpus/bo_corpus.parquet")
    ap.add_argument("--docs", type=int, default=20000)
    ap.add_argument("--botok-syllables", type=int, default=2_000_000, help="budget for the groups that need Botok")
    ap.add_argument("--out", default="analysis/particles/audit")
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    all_docs = pd.read_parquet(a.corpus, columns=["text"])["text"].astype(str).tolist()
    rnd = random.Random(a.seed)
    rnd.shuffle(all_docs)
    print(f"corpus docs {len(all_docs):,}", flush=True)
    stats, ex, n_syl = collections.Counter(), {}, [0]
    plain = tuple(n for n in GROUP_SPECS if n not in GROUPS_NEED_BOTOK)
    run(all_docs[:a.docs], plain, False, stats, ex, n_syl)
    print(f"string groups {plain}: {a.docs:,} docs, {n_syl[0]:,} syllables, {sum(stats.values()):,} swaps", flush=True)
    bot = tuple(n for n in GROUP_SPECS if n in GROUPS_NEED_BOTOK)
    s2 = n_syl[0]
    while n_syl[0] - s2 < a.botok_syllables:         # random 30k-character windows from random documents
        d = rnd.choice(all_docs)
        i = rnd.randrange(0, max(1, len(d) - 30000))
        run([d[i:i + 30000]], bot, True, stats, ex, n_syl)
    print(f"botok groups {bot}: {n_syl[0] - s2:,} syllables", flush=True)
    rows = [dict(group=k[0], syllable_before=k[1], found=k[2], expected=k[3], count=v, example=ex[k])
            for k, v in stats.most_common()]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out / "swaps_by_context.csv", index=False, encoding="utf-8-sig")
    print(df.groupby("group")["count"].agg(["sum", "size"]).rename(columns={"sum": "swaps", "size": "distinct contexts"}).to_string())
    print(df.head(40).to_string(max_colwidth=50))


if __name__ == "__main__":
    main()
