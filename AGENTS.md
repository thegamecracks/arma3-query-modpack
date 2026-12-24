# AGENTS.md

## Python tooling

- Ruff: <https://docs.astral.sh/ruff/llms.txt>
- ty: <https://docs.astral.sh/ty/llms.txt>
- uv: <https://docs.astral.sh/uv/llms.txt>

## Code quality tooling

- rumdl: <https://rumdl.dev/global-settings/>
- lychee: <https://lychee.cli.rs/guides/config/>
- prek: <https://prek.j178.dev/llms.txt>

## Domain language

Use the terms in `GLOSSARY.md` when naming concepts in code, tests, and docs.

## Testing

Test application behavior only through the `arma3_query_modpack.cli.main` CLI
seam. Treat formatters and other helpers as private implementation details and
cover them through `main` rather than testing them directly.

## Workflow

When finishing any change, stage new files before running pre-commit hooks, then
run `prek run -q --all-files`. If hooks modify files, stage them and run it
again. When finishing a Python change, also run `uv run pytest -q --tb=short`.
When finishing an issue, end the final commit message body with a closing
keyword such as `Closes #N`.
