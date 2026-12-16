#!/usr/bin/env python3
"""Convert a trained ByT5 to a CTranslate2 int8 model, with the two fixes it needs.

  1. If the checkpoint stores lm_head.weight separately (a trained head), config.tie_word_embeddings
     is set to false. Otherwise CTranslate2 ties the head to the embeddings and the output is junk.
  2. CTranslate2 needs a tokenizer next to the model; the google/byt5-small one is saved there
     (ByT5 uses the same byte tokenizer in every size).

The source model is never modified: it is copied to a temporary folder first.

--model may be a local folder (weights/byt5s-wylie-v11/best) or a Hugging Face repo id
(Yontenn/byt5s-wylie-v11; set HF_TOKEN for a private repo).

Example:
  python3 scripts/optimized/convert_ct2.py --model Yontenn/byt5s-wylie-v11 --out weights/byt5s-wylie-v11-ct2-int8
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="local folder or Hugging Face repo id")
    ap.add_argument("--out", required=True)
    ap.add_argument("--quantization", default="int8", choices=["int8", "int8_float16", "float16", "float32"])
    a = ap.parse_args()

    from ctranslate2.converters import TransformersConverter
    from huggingface_hub import snapshot_download
    from safetensors import safe_open
    from transformers import AutoTokenizer

    src = Path(a.model)
    if not src.is_dir():
        src = Path(snapshot_download(a.model))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "model"
        shutil.copytree(src, work, symlinks=False)
        cfg_path = work / "config.json"
        cfg = json.loads(cfg_path.read_text())
        weights = work / "model.safetensors"
        separate_head = False
        if weights.exists():
            with safe_open(str(weights), "pt") as h:
                separate_head = "lm_head.weight" in h.keys()
        if separate_head and cfg.get("tie_word_embeddings", True):
            cfg["tie_word_embeddings"] = False
            cfg_path.write_text(json.dumps(cfg, indent=2))
            print("lm_head.weight is stored separately -> tie_word_embeddings set to false")
        AutoTokenizer.from_pretrained("google/byt5-small").save_pretrained(work)
        out = Path(a.out)
        TransformersConverter(str(work)).convert(str(out), quantization=a.quantization, force=True)
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
    print(f"wrote {out} ({size:.0f} MB, {a.quantization})")


if __name__ == "__main__":
    main()
