#!/usr/bin/env python3
"""Predict corrections with a CTranslate2 (int8) ByT5 model, so it is scored exactly like predict_t5.py.

Same chunking as predict_t5.py: the source is cut after every shad, each chunk is corrected on its
own, and the pieces are joined back. Output is the same CSV (source,target,prediction,diff_category),
so score_normalized.py works unchanged.

--wylie : the model was trained on Wylie (EWTS). Each chunk is converted to Wylie, corrected, and
          converted back. The chunk's trailing tsheg/shad is cut before conversion and put back
          after, so the model never has to learn endings (see scripts/infer/strip_restore.py).
          Chunks whose Wylie round trip does not return the original text are copied through
          unchanged (--wylie-guard on, default) instead of being rewritten by the conversion.

Also prints the wall-clock time and chunks per second.

Example:
  python3 scripts/optimized/predict_ct2.py --ct2 weights/v12b_ct2_int8 --out eval/predictions/pred_v12b_ct2_int8.csv
  python3 scripts/optimized/predict_ct2.py --ct2 weights/byt5s_wylie_ct2_int8 --wylie \
      --out eval/predictions/pred_byt5s_wylie_ct2_int8.csv
"""
import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd
from transformers import AutoTokenizer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infer"))
from strip_restore import split_edge  # noqa: E402

CHUNKS = re.compile(r"[^།]*།+|[^།]+")


def wylie_tools():
    import pyewts
    c = pyewts.pyewts()
    return c.toWylie, c.toUnicode


def correct(translator, tok, texts, batch_size, beam, max_len_factor, keep_spaces=False, rep_penalty=1.1):
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    out = [None] * len(texts)
    for k in range(0, len(order), batch_size):
        idx = order[k:k + batch_size]
        src = [tok.convert_ids_to_tokens(tok(texts[i]).input_ids) for i in idx]
        longest = max(len(s) for s in src)
        res = translator.translate_batch(src, beam_size=beam, repetition_penalty=rep_penalty,
                                         max_decoding_length=int(longest * max_len_factor),
                                         return_scores=False)
        for i, r in zip(idx, res):
            ids = tok.convert_tokens_to_ids(r.hypotheses[0])
            out[i] = tok.decode(ids, skip_special_tokens=True)
            if not keep_spaces:   # Wylie uses a space for the tsheg, so it must stay
                out[i] = out[i].replace(" ", "")
    return out


def correct_onnx(model, tok, texts, batch_size, beam, max_len_factor, keep_spaces=False, rep_penalty=1.1):
    """Same as correct(), with an ONNX Runtime model (optimum ORTModelForSeq2SeqLM)."""
    import torch
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    out = [None] * len(texts)
    for k in range(0, len(order), batch_size):
        idx = order[k:k + batch_size]
        enc = tok([texts[i] for i in idx], return_tensors="pt", padding=True)
        longest = enc["input_ids"].shape[1]
        with torch.no_grad():
            gen = model.generate(**enc, num_beams=beam, repetition_penalty=rep_penalty,
                                 max_new_tokens=int(longest * max_len_factor))
        for i, ids in zip(idx, gen):
            out[i] = tok.decode(ids, skip_special_tokens=True)
            if not keep_spaces:
                out[i] = out[i].replace(" ", "")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ct2", help="CTranslate2 model directory")
    ap.add_argument("--onnx", help="ONNX Runtime model directory (optimum export), used instead of --ct2")
    ap.add_argument("--gold", default="data/v11_resplit/differing_pairs_reannotated_test.csv")
    ap.add_argument("--meta", default="eval/predictions/pred_v12b_test.csv",
                    help="supplies diff_category in the same row order")
    ap.add_argument("--wylie", action="store_true")
    ap.add_argument("--wylie-guard", choices=["on", "off"], default="on")
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=0, help="CPU threads; 0 = CTranslate2 default")
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--beam", type=int, default=3)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    g = pd.read_csv(a.gold, encoding="utf-8-sig")
    meta = pd.read_csv(a.meta, encoding="utf-8-sig")
    assert (g.source.astype(str).values == meta.source.astype(str).values).all()
    n = a.limit or len(g)
    src = g.source.astype(str).tolist()[:n]
    to_wy, to_bo = wylie_tools() if a.wylie else (None, None)

    pieces, todo, guarded = [], [], 0
    for s in src:
        row = []
        for ch in CHUNKS.findall(s):
            core, tail = split_edge(ch) if a.wylie else (ch, "")
            if not ch.strip() or not core.strip():
                row.append((None, ch if not a.wylie else tail or ch, None))
                continue
            if a.wylie:
                w = to_wy(core)
                if a.wylie_guard == "on" and to_bo(w) != core:
                    guarded += 1
                    row.append((None, core + tail, None))
                    continue
                row.append((len(todo), tail, core))
                todo.append(w)
            else:
                row.append((len(todo), "", core))
                todo.append(core)
        pieces.append(row)
    print(f"{n} rows -> {len(todo)} chunks to model, {guarded} copied through (wylie round trip not exact)",
          flush=True)

    tok = AutoTokenizer.from_pretrained("google/byt5-small")
    rep = 1.0 if a.wylie else 1.1
    if a.onnx:
        from optimum.onnxruntime import ORTModelForSeq2SeqLM
        model = ORTModelForSeq2SeqLM.from_pretrained(a.onnx, provider="CPUExecutionProvider")
        # optimum sizes the empty key/value cache as d_model // heads (245); byT5-small uses d_kv = 64
        model.decoder.embed_size_per_head = model.config.d_kv
        t0 = time.time()
        fixed = correct_onnx(model, tok, todo, a.batch_size, a.beam, 1.6, keep_spaces=a.wylie, rep_penalty=rep)
    else:
        import ctranslate2
        kw = dict(device=a.device, compute_type="default")
        if a.threads:
            kw["intra_threads"] = a.threads
        translator = ctranslate2.Translator(a.ct2, **kw)
        t0 = time.time()
        fixed = correct(translator, tok, todo, a.batch_size, a.beam, 1.6, keep_spaces=a.wylie, rep_penalty=rep)   # the space (tsheg) is the commonest Wylie token: do not penalise it
    dt = time.time() - t0
    print(f"model time {dt:.1f}s for {len(todo)} chunks = {len(todo) / dt:.2f} chunks/s "
          f"({sum(len(t) for t in todo) / dt:.0f} input bytes/s)", flush=True)

    preds = []
    for row in pieces:
        parts = []
        for ref, tail, core in row:
            if ref is None:
                parts.append(tail)
            else:
                text = to_bo(fixed[ref]) if a.wylie else fixed[ref]
                parts.append(text.rstrip("་། ") + tail if a.wylie else text)
        preds.append("".join(parts))
    out = pd.DataFrame({"source": src, "target": g.target.astype(str).tolist()[:n],
                        "prediction": preds, "diff_category": meta.diff_category.tolist()[:n]})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(a.out, index=False, encoding="utf-8")
    print("wrote", a.out, len(out))


if __name__ == "__main__":
    main()
