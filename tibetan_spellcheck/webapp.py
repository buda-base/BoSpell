"""Hosted FastAPI app and the single Gradio page.

`tibetan_spellcheck.api` is the local server. This module is what Modal serves:
the same correction pipeline, the structured result, and a page at /ui.
It does not import Modal. `run(text, overrides)` returns that result plus
latency_ms, device and cold.
"""
import html
import json
import os
import tempfile
import traceback
from pathlib import Path
from typing import Optional

import huggingface_hub

if not hasattr(huggingface_hub, "HfFolder"):
    class _HfFolder:
        @staticmethod
        def get_token():
            return os.environ.get("HF_TOKEN")

    huggingface_hub.HfFolder = _HfFolder

import gradio_client.utils as _gradio_schema

_orig_json_schema = _gradio_schema._json_schema_to_python_type


def _json_schema_to_python_type(schema, defs):
    # Gradio 4.44 expects every schema node to be a dict. Current Pydantic
    # emits additionalProperties: true, which is a boolean.
    if not isinstance(schema, dict):
        return "Any"
    return _orig_json_schema(schema, defs)


_gradio_schema._json_schema_to_python_type = _json_schema_to_python_type

import gradio as gr
from fastapi import Body, FastAPI, Header, HTTPException

from .model import DEVICE, MODEL_ID
from .service import (MAX_TEXT_CHARS, EXAMPLES, RequestError, bearer_ok,
                      default_particle_groups, example_by_title, format_status, load_txt,
                      render_diff_html, validate_correct_request)

_OUT = Path(tempfile.gettempdir()) / "tispell-corrected"

_CSS = """
:root { color-scheme: light; }
.diff { white-space: pre-wrap; font-size: 1.15rem; line-height: 1.8; }
.diff-del { background: #f6d4d0; text-decoration: line-through; }
.diff-ins { background: #d7ead4; text-decoration: none; }
.diff-same { margin: 0 0 0.4rem 0; color: #245c49; }
.diff-change { position: relative; cursor: pointer; border-radius: 0.2rem; }
.diff-change:hover, .diff-change:focus { outline: 2px solid #245c49; outline-offset: 2px; }
.diff-tip {
  display: none; position: absolute; left: 0; bottom: calc(100% + 6px); z-index: 5;
  white-space: nowrap; background: #fffdf8; color: #1c1915; border: 1px solid #245c49;
  border-radius: 8px; padding: 0.3rem 0.55rem; font-size: 0.95rem;
  box-shadow: 0 6px 16px rgba(40, 30, 20, 0.12);
}
.diff-change:hover .diff-tip, .diff-change:focus .diff-tip { display: block; }
"""

# Gradio follows the laptop's dark mode. This page stays on the light palette.
_LIGHT = """
function() {
  const light = () => {
    document.querySelectorAll('.dark').forEach((el) => el.classList.remove('dark'));
  };
  light();
  new MutationObserver(light).observe(document.documentElement, {
    attributes: true, subtree: true, attributeFilter: ['class']
  });
}
"""

_THEME = gr.themes.Soft(
    primary_hue="green",
    neutral_hue="stone",
    font=[gr.themes.GoogleFont("Source Sans 3"), "sans-serif"],
).set(
    body_background_fill="#f6f3ec",
    block_background_fill="#fffdf8",
    block_border_color="#e4ddd2",
    block_label_text_color="#3f3a34",
    body_text_color="#1c1915",
    input_background_fill="#ffffff",
    button_primary_background_fill="#245c49",
    button_primary_background_fill_hover="#1b4738",
    button_primary_text_color="#ffffff",
)


def _checked(run, text, fix_particles, groups, guards, add_shad_space):
    payload = {
        "text": "" if text is None else text,
        "fix_particles": bool(fix_particles),
        "guards": guards or "off",
        "add_shad_space": bool(add_shad_space),
        "particle_groups": list(groups or []),
    }
    text, overrides = validate_correct_request(payload)
    return run(text, overrides)


def _message(exc):
    traceback.print_exc()
    if isinstance(exc, RequestError):
        return str(exc)
    return f"{type(exc).__name__}: {exc}"


# Shown on the page. The value sent to the checker stays the internal name.
_GUARD_CHOICES = [
    ("Keep every change", "off"),
    ("Skip unsure changes", "balanced"),
    ("Only the sure changes", "strict"),
]
_GROUP_CHOICES = [
    ("གི་ ཀྱི་ གྱི་", "genitive"),
    ("ཅེས་ ཞེས་", "quote"),
    ("ཀྱང་ ཡང་", "inclusive"),
    ("གོ་ ངོ་ བོ་", "ending"),
    ("ནམ་ དམ་ སམ་", "question"),
    ("དུ་ ཏུ་ སུ་", "ladon"),
    ("ཏེ་ སྟེ་", "connective"),
    ("ཅིང་ ཤིང་", "converb"),
]


def _options():
    """Closed by default. The model runs with these left as they are."""
    with gr.Accordion("Settings", open=False):
        gr.Markdown(
            "Leave this closed. The checker then uses the model alone. "
            "Open it only if you want a space after །, or a second pass over the small words below."
        )
        with gr.Row():
            fix_particles = gr.Checkbox(label="Also fix the small words below", value=False)
            add_shad_space = gr.Checkbox(label="Add a space after །", value=False)
        guards = gr.Radio(
            _GUARD_CHOICES, value="off",
            label="How many of the model's changes to keep",
        )
        groups = gr.CheckboxGroup(
            _GROUP_CHOICES, value=default_particle_groups(),
            label="Small words to fix, if the box above is on",
        )
    return fix_particles, groups, guards, add_shad_space


def build_demo(run):
    """Inference tab and testing tab."""
    first = EXAMPLES[0]

    def infer(text, fix_particles, groups, guards, add_shad_space):
        try:
            result = _checked(run, text, fix_particles, groups, guards, add_shad_space)
        except Exception as exc:
            message = _message(exc)
            return "", f"<p>{html.escape(message)}</p>", message
        return (result["corrected"],
                render_diff_html(result["original"], result["corrected"]),
                format_status(result))

    def show_example(title):
        try:
            return example_by_title(title)["text"]
        except RequestError as exc:
            return str(exc)

    def run_example(title):
        try:
            example = example_by_title(title)
            result = _checked(run, example["text"], example["fix_particles"],
                              default_particle_groups(), example["guards"], example["add_shad_space"])
        except Exception as exc:
            message = _message(exc)
            return "", "", f"<p>{html.escape(message)}</p>", message, ""
        return (result["original"], result["corrected"],
                render_diff_html(result["original"], result["corrected"]),
                format_status(result), json.dumps(result, ensure_ascii=False, indent=2))

    def run_file(upload, fix_particles, groups, guards, add_shad_space):
        if not upload:
            return None, "Choose a .txt file.", ""
        path = upload if isinstance(upload, str) else getattr(upload, "name", "")
        try:
            text = load_txt(Path(path).name, Path(path).read_bytes())
            result = _checked(run, text, fix_particles, groups, guards, add_shad_space)
        except Exception as exc:
            return None, _message(exc), ""
        _OUT.mkdir(exist_ok=True)
        handle, name = tempfile.mkstemp(
            prefix=Path(path).stem + ".", suffix=".corrected.txt", dir=_OUT)
        os.close(handle)
        Path(name).write_text(result["corrected"], encoding="utf-8")
        return name, format_status(result), json.dumps(result, ensure_ascii=False, indent=2)

    with gr.Blocks(title="Tibetan spell checker", css=_CSS, theme=_THEME, js=_LIGHT) as demo:
        gr.Markdown(
            f"# Tibetan spell checker\n\nModel `{MODEL_ID}`. "
            f"Up to {MAX_TEXT_CHARS:,} characters; longer text is split into pieces by the checker."
        )
        with gr.Tabs():
            with gr.Tab("Inference"):
                text = gr.Textbox(label="Tibetan text", lines=8)
                fix_particles, groups, guards, add_shad_space = _options()
                go = gr.Button("Correct", variant="primary")
                corrected = gr.Textbox(label="Corrected text", lines=8)
                diff = gr.HTML()
                status = gr.Textbox(label="Latency", interactive=False)
                go.click(infer, [text, fix_particles, groups, guards, add_shad_space],
                         [corrected, diff, status], concurrency_limit=1)

            with gr.Tab("Testing"):
                gr.Markdown("### Examples")
                picked = gr.Dropdown([e["title"] for e in EXAMPLES], value=first["title"],
                                     label="Example")
                example_text = gr.Textbox(label="Example text", lines=3, interactive=False,
                                          value=first["text"])
                run_ex = gr.Button("Run example", variant="primary")
                ex_out = gr.Textbox(label="Corrected text", lines=3)
                ex_diff = gr.HTML()
                ex_status = gr.Textbox(label="Latency", interactive=False)

                gr.Markdown("### Upload a .txt file")
                upload = gr.File(label="Text file", file_types=[".txt"], type="filepath")
                f_fix, f_groups, f_guards, f_shad = _options()
                run_up = gr.Button("Correct file", variant="primary")
                download = gr.File(label="Corrected .txt")
                file_status = gr.Textbox(label="Latency", interactive=False)

                gr.Markdown("### Raw JSON")
                raw = gr.Code(language="json", label="Last example or file", lines=18)

                picked.change(show_example, [picked], [example_text])
                run_ex.click(run_example, [picked],
                             [example_text, ex_out, ex_diff, ex_status, raw], concurrency_limit=1)
                run_up.click(run_file, [upload, f_fix, f_groups, f_guards, f_shad],
                             [download, file_status, raw], concurrency_limit=1)
    demo.queue(max_size=8)
    return demo


def build_app(run):
    """FastAPI app: /health, /correct, and the page mounted at /ui."""
    app = FastAPI(title="Tibetan spell checker")

    @app.get("/")
    def root():
        return {"health": "/health", "correct": "/correct", "ui": "/ui"}

    @app.get("/health")
    def health():
        return {"status": "ok", "model": MODEL_ID, "device": DEVICE}

    @app.post("/correct")
    def correct(payload: dict = Body(...), authorization: Optional[str] = Header(default=None)):
        expected = os.environ.get("TISPELL_API_TOKEN", "")
        if not bearer_ok(authorization, expected):
            raise HTTPException(status_code=401, detail="Missing or invalid bearer token")
        try:
            text, overrides = validate_correct_request(payload)
        except RequestError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return run(text, overrides)

    demo = build_demo(run)
    _OUT.mkdir(parents=True, exist_ok=True)
    return gr.mount_gradio_app(
        app, demo, path="/ui",
        allowed_paths=[str(_OUT)],
        max_file_size="2mb",
    )
