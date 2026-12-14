"""Checks and rendering for the hosted API and the web page.

This module does not import torch, Gradio, or Modal. The pipeline still does the
correction; the functions here only check a request, check a bearer token, and
render a diff.
"""
import hmac
import html
from pathlib import Path

from .config import Settings
from .results import diff_edits

# A request this long still goes through the existing chunking. The cap is so one
# request can finish inside the hosted container's timeout even at CPU speed.
MAX_TEXT_CHARS = 30_000

_FIELDS = {"text", "fix_particles", "guards", "particle_groups", "add_shad_space"}
_BOOLS = ("fix_particles", "add_shad_space")


class RequestError(ValueError):
    """The JSON body or an uploaded file is not acceptable."""


def default_particle_groups():
    return list(Settings().particle_groups)


def validate_correct_request(payload):
    """Return (text, settings overrides) or raise RequestError.

    Missing optional fields, and optional fields set to null, mean 'use the
    server default'. `overrides` is suitable for correct_detailed(**overrides).
    """
    if not isinstance(payload, dict):
        raise RequestError("body must be a JSON object")
    unknown = sorted(set(payload) - _FIELDS)
    if unknown:
        raise RequestError("unknown field(s): " + ", ".join(unknown))
    if "text" not in payload or not isinstance(payload["text"], str):
        raise RequestError("text must be a string")
    text = payload["text"]
    if len(text) > MAX_TEXT_CHARS:
        raise RequestError(f"text is longer than {MAX_TEXT_CHARS} characters")

    overrides = {}
    for name in _BOOLS:
        if name not in payload or payload[name] is None:
            continue
        if not isinstance(payload[name], bool):
            raise RequestError(f"{name} must be a boolean")
        overrides[name] = payload[name]
    if "guards" in payload and payload["guards"] is not None:
        overrides["guards"] = payload["guards"]
    if "particle_groups" in payload and payload["particle_groups"] is not None:
        groups = payload["particle_groups"]
        if isinstance(groups, str) or not isinstance(groups, list):
            raise RequestError("particle_groups must be a list of group names")
        overrides["particle_groups"] = groups
    try:
        Settings().replace(**overrides)
    except ValueError as e:
        raise RequestError(str(e)) from e
    return text, overrides


def bearer_ok(authorization, expected):
    """True when `authorization` is 'Bearer <expected>'.

    An empty or missing expected token rejects every caller, so a deploy
    without the secret is closed rather than open.
    """
    if not isinstance(expected, str) or expected == "":
        return False
    if not isinstance(authorization, str) or authorization.count(" ") != 1:
        return False
    scheme, token = authorization.split(" ")
    if scheme.lower() != "bearer" or token == "":
        return False
    return hmac.compare_digest(token.encode("utf-8"), expected.encode("utf-8"))


def _change_note(old, new):
    """Plain words for one edit: what was there, and what replaced it."""
    if old and new:
        return old + " → " + new
    if new:
        return "added " + new
    return "removed " + old


def render_diff_html(original, corrected):
    """HTML of the character changes between two strings. The text is escaped.

    Each change is a focusable mark. Pointing at it or clicking it shows the
    old text and the new text.
    """
    edits = diff_edits(original, corrected)
    if not edits:
        note = '<p class="diff-same">No changes.</p>'
        body = html.escape(original)
    else:
        note = ""
        parts = []
        pos = 0
        for edit in edits:
            parts.append(html.escape(original[pos:edit["start"]]))
            mark = []
            if edit["original"]:
                mark.append('<del class="diff-del">' + html.escape(edit["original"]) + "</del>")
            if edit["corrected"]:
                mark.append('<ins class="diff-ins">' + html.escape(edit["corrected"]) + "</ins>")
            note_text = html.escape(_change_note(edit["original"], edit["corrected"]))
            parts.append(
                '<span class="diff-change" tabindex="0">'
                + "".join(mark)
                + '<span class="diff-tip">' + note_text + "</span></span>"
            )
            pos = edit["end"]
        parts.append(html.escape(original[pos:]))
        body = "".join(parts)
    return note + '<div class="diff">' + body + "</div>"


def with_runtime(detail, latency_ms, device, cold):
    """The structured result plus the fields the hosted API adds."""
    out = dict(detail)
    out["latency_ms"] = round(float(latency_ms), 1)
    out["device"] = device
    out["cold"] = bool(cold)
    return out


def format_status(result):
    """One line for the page: latency, device, and whether this container was cold."""
    ms = float(result["latency_ms"])
    shown = f"{ms:.0f}" if ms >= 10 else f"{ms:.1f}"
    state = "cold container" if result.get("cold") else "warm"
    settings = result.get("meta", {}).get("settings", {})
    particles = "on" if settings.get("fix_particles") else "off"
    guards = settings.get("guards", "off")
    shad = "on" if settings.get("add_shad_space") else "off"
    # The milliseconds are the correction itself. A cold container already
    # spent its weight-load time before this number starts.
    return (f"{shown} ms inference · {result.get('device', '')} · {state}"
            f" · particles {particles} · guards {guards} · shad space {shad}")


def load_txt(filename, data):
    """The text of an uploaded .txt file. Invalid UTF-8 bytes are replaced."""
    if not isinstance(data, (bytes, bytearray)):
        raise RequestError("file contents must be bytes")
    name = Path(filename or "").name
    if not name.lower().endswith(".txt"):
        raise RequestError("upload a .txt file")
    return bytes(data).decode("utf-8", errors="replace")


# Built-in sentences for the testing tab. `kind` is "particle" (the rule should
# change it), "unchanged" (the rule must not), or "model" (a spelling case for
# the model; the rule is not what is being checked).
EXAMPLES = [
    {
        "title": "Spelling and ending",
        "text": "བངག་གིས་བླ་མའི་གསུང་ལ་ཉན་ནས་དོན་གསལ་པོར་རྟོགས་དོ།",
        "note": "བངག should be བདག. The model does that. དོ after ས should be སོ. The small-word step does that.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "particle",
    },
    {
        "title": "Wrong genitive",
        "text": "བོད་གྱི་སྐད་ཡིག་དང་རིག་གཞུང་ནི་མི་རབས་ནས་མི་རབས་སུ་རྒྱུན་འཛིན་བྱེད་དགོས།",
        "note": "གྱི after ད should be ཀྱི. Run with particle fixes on.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "particle",
    },
    {
        "title": "Wrong la-don",
        "text": "སློབ་ཕྲུག་རྣམས་སློབ་གྲྭ་གྲོལ་རྗེས་ཕྱི་རོལ་ཏུ་འགྲོ་བཞིན་འདུག",
        "note": "ཏུ after ལ should be དུ. Run with particle fixes on.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "particle",
    },
    {
        "title": "Already correct",
        "text": "ཁང་གི་ནང་ནས་སློབ་དེབ་རྣམས་བླངས་ཏེ་ཅོག་ཙེའི་སྟེང་དུ་བཞག",
        "note": "གི after ང is already right. The particle step must leave this unchanged.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "unchanged",
    },
    {
        "title": "Fixed compound",
        "text": "ཁོང་གིས་བྲིས་པའི་རྩོམ་ཡིག་འདི་ནི་ཤིན་ཏུ་ཡག་པོ་དང་གོ་བདེ་བ་ཞིག་འདུག",
        "note": "ཤིན་ཏུ is a fixed compound. The particle step must not rewrite ཏུ.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "unchanged",
    },
    {
        "title": "Mantra left alone",
        "text": "ཨོཾ་ཧཱུྃ་བོད་གྱི་པདྨ་ཧཱུྃ་ཞེས་བཟླས་བརྗོད་བྱས་ནས་སེམས་ལ་ཞི་བདེ་ཐོབ།",
        "note": "གྱི after ད is the wrong genitive, inside a clause that opens with ཨོཾ. The particle step must not change it.",
        "fix_particles": True,
        "guards": "off",
        "add_shad_space": False,
        "kind": "unchanged",
    },
]


def example_by_title(title):
    for example in EXAMPLES:
        if example["title"] == title:
            return example
    raise RequestError(f"unknown example {title!r}")
