#!/usr/bin/env python3
"""Export a trained ByT5 to ONNX and quantize it to dynamic int8 (ONNX Runtime).

Same two fixes as convert_ct2.py: tie_word_embeddings=false when lm_head.weight is stored separately,
and the google/byt5-small tokenizer saved next to the model. The source is never modified.

Writes <out>-fp32 (the exported graphs) and <out>-int8 (encoder and merged decoder, quantized).
--target picks the int8 instruction set: arm64 (Apple Silicon), avx2, avx512, avx512_vnni (Linux x86).
Quantize on the kind of CPU that will run it.

Example:
  python3 scripts/optimized/convert_onnx.py --model Yontenn/byt5s-wylie-v11 --out weights/byt5s-wylie-v11-onnx --target arm64
"""
import argparse
import json
import shutil
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="local folder or Hugging Face repo id")
    ap.add_argument("--out", required=True, help="prefix; writes <out>-fp32 and <out>-int8")
    ap.add_argument("--target", default="avx512_vnni", choices=["arm64", "avx2", "avx512", "avx512_vnni"])
    ap.add_argument("--per-channel", action="store_true", help="per-channel weights (often better accuracy)")
    a = ap.parse_args()

    from huggingface_hub import snapshot_download
    from optimum.exporters.onnx import main_export
    from optimum.onnxruntime import ORTQuantizer
    from optimum.onnxruntime.configuration import AutoQuantizationConfig
    from safetensors import safe_open
    from transformers import AutoTokenizer

    src = Path(a.model)
    if not src.is_dir():
        src = Path(snapshot_download(a.model))
    fp32, int8 = Path(a.out + "-fp32"), Path(a.out + "-int8")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "model"
        shutil.copytree(src, work, symlinks=False)
        cfg_path = work / "config.json"
        cfg = json.loads(cfg_path.read_text())
        weights = work / "model.safetensors"
        if weights.exists():
            with safe_open(str(weights), "pt") as h:
                if "lm_head.weight" in h.keys() and cfg.get("tie_word_embeddings", True):
                    cfg["tie_word_embeddings"] = False
                    cfg_path.write_text(json.dumps(cfg, indent=2))
                    print("lm_head.weight is stored separately -> tie_word_embeddings set to false")
        AutoTokenizer.from_pretrained("google/byt5-small").save_pretrained(work)
        main_export(str(work), output=str(fp32), task="text2text-generation-with-past")
    print("exported", fp32)

    qconfig = {
        "arm64": AutoQuantizationConfig.arm64,
        "avx2": AutoQuantizationConfig.avx2,
        "avx512": AutoQuantizationConfig.avx512,
        "avx512_vnni": AutoQuantizationConfig.avx512_vnni,
    }[a.target](is_static=False, per_channel=a.per_channel)
    int8.mkdir(parents=True, exist_ok=True)
    keep = ("encoder_model.onnx", "decoder_model_merged.onnx")   # the merged decoder replaces the other two
    for graph in sorted(fp32.glob("*.onnx")):
        if graph.name not in keep:
            continue
        ORTQuantizer.from_pretrained(fp32, file_name=graph.name).quantize(
            save_dir=int8, quantization_config=qconfig)
        q = int8 / (graph.stem + "_quantized.onnx")
        q.replace(int8 / graph.name)      # standard name, so ORTModelForSeq2SeqLM.from_pretrained(dir) just works
        print("quantized", graph.name)
    for f in fp32.iterdir():     # config, generation config and tokenizer files
        if f.suffix != ".onnx" and not f.name.endswith(".onnx_data") and not (int8 / f.name).exists():
            shutil.copy(f, int8 / f.name)
    for d in (fp32, int8):
        size = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1e6
        print(f"{d}: {size:.0f} MB")


if __name__ == "__main__":
    main()
