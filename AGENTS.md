# AGENTS.md

## Python tooling

- Ruff: <https://docs.astral.sh/ruff/llms.txt>
- ty: <https://docs.astral.sh/ty/llms.txt>
- uv: <https://docs.astral.sh/uv/llms.txt>

## Code quality tooling

- rumdl: <https://rumdl.dev/global-settings/>
- lychee: <https://lychee.cli.rs/guides/config/>
- prek: <https://prek.j178.dev/llms.txt>

## Workflow

When finishing any change, stage new files before running pre-commit hooks, then
run `prek run -q --all-files`. When finishing a Python change, also run
`uv run pytest -q --tb=short`.
