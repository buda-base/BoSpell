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

1. Wylie training data (done; 230,922 train rows kept of 232,656):
   `python3 scripts/optimized/make_wylie_data.py --in-dir data/v12b_resplit --out-dir data/optimized/wylie_v12b`
2. Train (GPU):
   `python3 scripts/train/train_byt5.py --diff data/optimized/wylie_v12b/differing_pairs.csv --ident data/optimized/wylie_v12b/identical_pairs.csv --model google/byt5-small --out weights/byt5s-wylie --bf16 --max-len 384 --epochs 5 --bs 32 --grad-accum 1 --lr 3e-4 --run-name byt5s-wylie`
3. Convert:
   `ct2-transformers-converter --model weights/byt5s-wylie/best --output_dir weights/byt5s-wylie-ct2-int8 --quantization int8 --force`
   (CTranslate2 needs a tokenizer in the model folder: copy one with
   `python3 -c "from transformers import AutoTokenizer as T; T.from_pretrained('google/byt5-small').save_pretrained('weights/byt5s-wylie/best')"` first.)
4. Predict and score (same test set and scorer as v12b):
   `python3 scripts/optimized/predict_ct2.py --ct2 weights/byt5s-wylie-ct2-int8 --wylie --out eval/predictions/pred_byt5s_wylie_int8.csv`
   `python3 scripts/eval/score_normalized.py --pred eval/predictions/pred_byt5s_wylie_int8.csv --gold data/v11_resplit/differing_pairs_reannotated_test.csv --out-dir analysis/score_byt5s_wylie_int8`
   On GPU add `--device cuda`.

v12b untied copy for CTranslate2: the checkpoint's `config.json` says `tie_word_embeddings: true` but the trained output layer is stored
separately, so set it to `false` (and use the `google/byt5-small` tokenizer) before converting, or the output is junk.
