# Small, fast spell-checker: ByT5-small on Wylie, int8 with CTranslate2

Goal: the v12b result (581M parameters, Tibetan script) at a fraction of the size and time.

| Step | What | Why it is faster |
|---|---|---|
| 1 | `google/byt5-small` instead of byt5-base | about half the parameters |
| 2 | Wylie (EWTS) instead of Tibetan script | 1 byte per letter instead of 3 per character; text is 2.47x shorter (median 168 -> 68 bytes) |
| 3 | CTranslate2, int8 | no PyTorch at inference, 4x smaller weights, CPU or GPU |

Measured so far (Mac CPU, not GPU, so only relative numbers matter):

- v12b converted with no retraining: 2.2 GB -> 556 MB int8. On 200 test rows, edge-normalized exact match to the gold:
  HF 27.5%, CTranslate2 float32 26.5%, int8 25.5% (about 2 rows each; run the full test before judging).
- Untrained byt5-small, Wylie path: 287 MB int8, about 3.4x faster than v12b int8 on the same chunks. The output is junk, so this
  checks the code path and gives a rough speed, not accuracy.
- Wylie round trip (Tibetan -> Wylie -> Tibetan): exact for 99.3% of texts. About 1.1% of the test chunks are not exact
  (a tsheg before a digit becomes a space; stack-order noise such as གིྱ). `predict_ct2.py --wylie` copies those chunks through
  unchanged instead of rewriting them.

## Commands

1. Wylie training data (`make_wylie_data.py`). v11 (81,286 train rows) is on Hugging Face as the private dataset
   `Yontenn/tibetan-spell-wylie-v11`; v12b gives 230,922 train rows:
   `python3 scripts/optimized/make_wylie_data.py --in-dir data/v11_resplit --out-dir data/optimized/wylie_v11`
2. Train on a GPU (Vast, about 1 hour on a 4090 for v11). The v12b_transfer model was 4 epochs, effective batch 48, lr 3e-4, bf16:
   ```
   hf download Yontenn/tibetan-spell-wylie-v11 --repo-type dataset --local-dir tispell-data   # HF_TOKEN for a private repo
   cd tispell-data
   python train_byt5.py --diff differing_pairs.csv --ident identical_pairs.csv --model google/byt5-small \
     --out weights/byt5s-wylie-v11 --bf16 --max-len 384 --epochs 5 --bs 32 --grad-accum 1 --lr 3e-4 --run-name byt5s-wylie-v11
   hf upload Yontenn/byt5s-wylie-v11 weights/byt5s-wylie-v11/best . --private
   ```
3. Convert, predict and score in one go (CPU; add `--device cuda` on a GPU, `--limit 200` for a quick check, which skips scoring):
   `scripts/optimized/run_eval.sh Yontenn/byt5s-wylie-v11 byt5s-wylie-v11`
   It runs, in order: `convert_ct2.py` (int8, fixes `tie_word_embeddings` and adds the byT5 tokenizer), `predict_ct2.py --wylie`
   (speed goes to `analysis/<name>_int8_speed.txt`), and `scripts/eval/score_normalized.py` on the 3,839-row test set.
   For a Tibetan-script model such as v12b: `WYLIE=0 scripts/optimized/run_eval.sh weights/v12b_transfer v12b`.

Compare the scores with v12b (correction F1 0.647 on all rows, 0.376 on real text) and the speed with `v12b` int8 on the same machine.

Why `convert_ct2.py` exists: a checkpoint's `config.json` can say `tie_word_embeddings: true` while the trained output layer is stored
separately (v12b is like this, and so is any model fine-tuned from `google/byt5-small`). Converted as-is, the output is junk.

## ONNX Runtime

`python3 scripts/optimized/convert_onnx.py --model Yontenn/byt5s-wylie-v11 --out weights/byt5s-wylie-v11-onnx --target arm64`
writes `-fp32` (the export) and `-int8` (dynamic int8, encoder and merged decoder). `--target` is the instruction set of the CPU that
will run it (`arm64`, `avx2`, `avx512`, `avx512_vnni`); quantize on that kind of CPU. Score it with
`predict_ct2.py --onnx weights/byt5s-wylie-v11-onnx-int8 --wylie ...`, then `score_normalized.py` as above.

- Export needs `transformers==4.48.3` with `optimum-onnx`; newer versions broke generation.
- optimum sizes the empty key/value cache as `d_model // heads` (245); byT5-small uses `d_kv` = 64. After loading with
  `ORTModelForSeq2SeqLM`, set `model.decoder.embed_size_per_head = model.config.d_kv`.
- Measured on a Mac CPU (same 200 rows): CTranslate2 int8 7.3 chunks/s, 1.4 GB RAM; ONNX int8 6.0 chunks/s, 2.7 GB RAM.
  Scores are the same (correction F1 0.700 and 0.707 on all rows).
