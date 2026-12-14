# Contributing

1. Install both packages with the dev extras: `pip install -e packages/tibetan-particles -e .[dev]`.
2. Run the tests before you open a pull request:
   - `pytest packages/tibetan-particles/tests`
   - `PYTHONPATH=src pytest tests`
3. Install the hooks with `pre-commit install`.
4. Keep secrets, tokens, model weights and datasets out of git. Use environment variables or an untracked `.env`.
5. Issues and specs live as markdown files under `.scratch/`, see `docs/agents/issue-tracker.md`.
