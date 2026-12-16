#!/usr/bin/env bash
# Convert a trained Wylie ByT5-small to int8, predict the 3,839-row test set, and score it.
#
#   scripts/optimized/run_eval.sh Yontenn/byt5s-wylie-v11 byt5s-wylie-v11            # CPU
#   scripts/optimized/run_eval.sh Yontenn/byt5s-wylie-v11 byt5s-wylie-v11 --device cuda
#
# $1 = model (local folder or Hugging Face repo id), $2 = short name used for the output files,
# the rest is passed to predict_ct2.py (for example --device cuda, --limit 200, --threads 8).
# Set WYLIE=0 for a model trained on Tibetan script (for example v12b).
# Needs: ctranslate2, transformers, pyewts, pandas, huggingface_hub, and HF_TOKEN for a private repo.
set -euo pipefail
cd "$(dirname "$0")/../.."

MODEL="${1:?model folder or repo id}"
NAME="${2:?short name}"
shift 2
WYLIE_FLAG="--wylie"; [ "${WYLIE:-1}" = "0" ] && WYLIE_FLAG=""

CT2="weights/${NAME}-ct2-int8"
PRED="eval/predictions/pred_${NAME}_int8.csv"
SCORE="analysis/score_${NAME}_int8"
GOLD="data/v11_resplit/differing_pairs_reannotated_test.csv"

[ -d "$CT2" ] || python3 scripts/optimized/convert_ct2.py --model "$MODEL" --out "$CT2"
python3 scripts/optimized/predict_ct2.py --ct2 "$CT2" $WYLIE_FLAG --out "$PRED" "$@" | tee "analysis/${NAME}_int8_speed.txt"
case " $* " in *" --limit "*) echo "--limit used: skipping the scorer (it needs all rows)"; exit 0;; esac
python3 scripts/eval/score_normalized.py --pred "$PRED" --gold "$GOLD" --out-dir "$SCORE"
echo "predictions: $PRED   scores: $SCORE   speed: analysis/${NAME}_int8_speed.txt"
