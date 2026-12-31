# AGENTS.md

## Tooling references

When configuring or troubleshooting Python tooling, read the
[Ruff](https://docs.astral.sh/ruff/llms.txt),
[ty](https://docs.astral.sh/ty/llms.txt), or
[uv](https://docs.astral.sh/uv/llms.txt) docs. When configuring or
troubleshooting Markdown, link, or hook tooling, read the
[rumdl](https://rumdl.dev/global-settings/),
[lychee](https://lychee.cli.rs/guides/config/), or
[prek](https://prek.j178.dev/llms.txt) docs. When upgrading or troubleshooting
`little-a2s`, read its
[documentation](https://little-a2s.readthedocs.io/en/latest/index.md).

## Domain language

Use the terms in `GLOSSARY.md` when naming concepts in code, tests, and docs.

## Design and testing skills

Before changing a module interface, load the `codebase-design` skill. Before
writing or changing tests, load the `testing` skill and confirm test seams with
the user.

## Testing

Test application behavior only through the `arma3_query_modpack.cli.main` CLI
seam. Treat formatters and other helpers as private implementation details and
cover them through `main` rather than testing them directly. A2S stubs and rule
payload builders live in `tests/fixtures/a2s_stubs.py`.

## Workflow

Before setting up the environment, changing dependencies, or cutting a release,
follow [CONTRIBUTING.md](CONTRIBUTING.md).

Before implementing an issue, check that maintainers have agreed on the design
or approach in the issue or a linked discussion. If that is unclear, stop and
ask the user instead of guessing. Also follow the
[AI usage policy](CONTRIBUTING.md#ai-usage).

When changing user-visible behaviour, record the change under `[Unreleased]` in
`CHANGELOG.md` following the criteria in
[CONTRIBUTING.md](CONTRIBUTING.md#changelogs).

When finishing any change, stage new files before running pre-commit hooks, then
run `prek run -q --all-files`. If hooks modify files, run it again, then stage
all changes before committing. You can skip the final `prek` run when you are
about to commit, since the installed pre-commit hooks run during commit; if they
modify files, stage those changes and retry the commit. When finishing a Python
change, also run `uv run pytest -q --tb=short`. When finishing an issue, include
a closing keyword such as `Closes #N` in the commit message body of the primary
implementation commit; follow-up fix commits do not need to repeat it.
