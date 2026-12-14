# AGENTS.md

BoSpell is the model and rules behind a Tibetan spell checker: a byT5 corrector (`src/tibetan_spellcheck/`), a hunspell-bo dictionary guard, and particle rules (`packages/tibetan-particles/`). The review web app is a separate repository, BoSpell-web, and is not part of this one.

## Working in this repo

- Python 3.10 or newer. Install with `pip install -e packages/tibetan-particles -e .[dev]`.
- Run the tests before you finish: `pytest packages/tibetan-particles/tests` and `PYTHONPATH=src pytest tests`.
- Never commit secrets, tokens, model weights or datasets. Weights live on Hugging Face and are loaded by name. Configuration comes from environment variables (`HF_TOKEN`, `TISPELL_HUNSPELL_DIC`) or an untracked `.env`.
- Do not add absolute home-directory paths; use `~` or an environment variable.
- Commit messages are short and have no AI attribution.

## Agent skills

### Issue tracker

Issues and specs live as local markdown files under `.scratch/<feature>/` in this repo. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage roles, recorded as a `Status:` line in each issue file: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
