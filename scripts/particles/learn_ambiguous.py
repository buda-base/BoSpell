#!/usr/bin/env python3
"""Learn which syllables make a particle rule unsafe, from a real corpus.

For each syllable X (ending in a letter the rule has a form for) and each particle family
(genitive, agentive, quote, inclusive), count the forms that follow X. If the form the rule
rejects makes up >= --min-share of the uses and has >= --min-count uses, X is 'ambiguous' for
that family: the writer's habit, a hidden second suffix ད, or a fixed phrase, not a mistake. A very
common syllable is also ambiguous when the rejected form is rarer (>= --min-share-big) but still has
>= --min-count-big uses: 1% of 40,000 uses is hundreds of real sentences, not scanner noise.
Syllables from the second-suffix-ད list (data/resources/second_suffix_da.json) are added
whatever their counts.

Writes analysis/particles/ambiguous_candidates.csv and
packages/tibetan-particles/src/tibetan_particles/data/ambiguous.json.
"""
import argparse, collections, json, re, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages/tibetan-particles/src"))
from tibetan_particles.rules import GROUP_SPECS  # noqa: E402

FAMILIES = {}   # name -> (forms, table)
for g, vi in (("genitive", 0), ("genitive", 1), ("quote", 0), ("inclusive", 0)):
    v = GROUP_SPECS[g].variants[vi]
    FAMILIES["agentive" if g == "genitive" and vi == 1 else g] = (v.forms, v.table)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="external/BoCorpus/bo_corpus.parquet")
    ap.add_argument("--min-share", type=float, default=0.05)
    ap.add_argument("--min-count", type=int, default=30)
    ap.add_argument("--min-share-big", type=float, default=0.01)
    ap.add_argument("--min-count-big", type=int, default=100)
    a = ap.parse_args()
    docs = pd.read_parquet(ROOT / a.corpus, columns=["text"])["text"].astype(str).tolist()
    cnt = {f: collections.defaultdict(collections.Counter) for f in FAMILIES}
    pats = {f: re.compile(r"(?<![^་།\s])([^་།\s]*[" + "".join(t) + r"])་(" + "|".join(sorted(forms, key=len, reverse=True)) + r")(?=[་།\s]|$)")
            for f, (forms, t) in FAMILIES.items()}
    for d in docs:
        for f, p in pats.items():
            for m in p.finditer(d):
                if len(m.group(1)) >= 2:
                    cnt[f][m.group(1)][m.group(2)] += 1
    da = json.loads((ROOT / "data/resources/second_suffix_da.json").read_text(encoding="utf-8"))
    da_all = set(da["always"]) | set(da["optional"])
    rows, amb = [], {f: set() for f in FAMILIES}
    for f, (forms, table) in FAMILIES.items():
        for x, c in cnt[f].items():
            tot = sum(c.values()); want = table[x[-1]]
            wrong = tot - c[want]
            share = wrong / tot
            hit = (share >= a.min_share and wrong >= a.min_count) or (share >= a.min_share_big and wrong >= a.min_count_big)
            if hit: amb[f].add(x)
            if wrong >= 10:
                rows.append(dict(family=f, syllable=x, rule_form=want, rule_count=c[want], other_count=wrong,
                                 other_share=round(share, 3), other_forms=dict(c), ambiguous=hit, in_da_list=x in da_all))
    df = pd.DataFrame(rows).sort_values("other_count", ascending=False)
    (ROOT / "analysis/particles").mkdir(parents=True, exist_ok=True)
    df.to_csv(ROOT / "analysis/particles/ambiguous_candidates.csv", index=False, encoding="utf-8-sig")
    out = {f: sorted(s) for f, s in amb.items()}
    out["second_suffix_da"] = sorted(da_all)
    p = ROOT / "packages/tibetan-particles/src/tibetan_particles/data"
    p.mkdir(exist_ok=True)
    (p / "ambiguous.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print({f: len(s) for f, s in out.items()})
    h = df[df.ambiguous]
    print("learned ambiguous:", len(h), "| of them in the da list:", int(h.in_da_list.sum()))
    print("da-list syllables seen with 10+ other-form uses:", int(df.in_da_list.sum()), "| of those ambiguous:", int((df.in_da_list & df.ambiguous).sum()))
    print(h.head(25).drop(columns=["other_forms"]).to_string())


main()
