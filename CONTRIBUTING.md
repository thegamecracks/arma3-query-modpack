# Contributing

<!--TOC-->

- [Contributing](#contributing)
  - [Prerequisites](#prerequisites)
  - [Pre-commit hooks](#pre-commit-hooks)
  - [Running tests](#running-tests)
  - [Commit messages](#commit-messages)
  - [Changelogs](#changelogs)
  - [Dependency management](#dependency-management)
    - [Dependency cooldowns](#dependency-cooldowns)
  - [Releases](#releases)

<!--TOC-->

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) for project
  management
- [prek](https://prek.j178.dev/installation/#package-managers) for pre-commit
  hooks (or [pre-commit](https://pre-commit.com/))
  - `uv tool install prek` or `uv tool install pre-commit`

## Pre-commit hooks

Install pre-commit hooks from [.pre-commit-config.yaml](.pre-commit-config.yaml)
to ensure code quality:

```bash
prek install          # pre-commit install
prek run --all-files  # pre-commit run --all-files
```

For maintainers, they can bump pre-commit hooks with `prek update` and
`pre-commit autoupdate` respectively.

## Running tests

```bash
uv run pytest  # runs --cov by default from [tool.pytest]
```

Coverage may fail under a specific threshold if configured in
`[tool.coverage.report]`. For example, `fail_under = 100` means 100% coverage is
required to pass.

## Commit messages

Follow [Conventional Commits](https://www.conventionalcommits.org/) for commit
messages such as `feat: add export command`, `fix(api): require a start date`,
and `docs: document release steps`.

## Changelogs

Record user-visible changes in [CHANGELOG.md](CHANGELOG.md) under the
`[Unreleased]` heading. A change is user-visible when someone using the project
would notice it or rely on it, such as:

- new features, commands, or options
- additions, changes, or removals in the public API
- bug fixes that change behaviour
- documentation that users follow (e.g. installation or configuration)

Skip changes that only affect development or maintenance, such as:

- internal refactors and code cleanup with no behaviour change
- tests, CI, and build configuration
- dependency updates, unless they change user-visible behaviour
- contributor documentation like `CONTRIBUTING.md`
- typo fixes, comments, and formatting

Describe the effect on users rather than the implementation. If an existing
`[Unreleased]` entry already covers the change, update that instead.

## Dependency management

Add new dependencies:

```bash
uv add <package>
uv add --dev <package>
```

Bump existing dependencies in `uv.lock`:

```bash
uv lock --upgrade  # uv.lock only
uv sync --upgrade  # uv.lock + install
```

In general, avoid upper bounds on dependencies like `<2.0.0` unless absolutely
necessary. See
[Should You Use Upper Bound Version Constraints?](https://iscinumpy.dev/post/bound-version-constraints/)
and
[exceptions](https://iscinumpy.dev/post/bound-version-constraints/#upper-limits-are-valid-sometimes)
for more information.

### Dependency cooldowns

The `[tool.uv]` table sets `exclude-newer = "7 days"` to protect against
[supply chain attacks](https://astral.sh/blog/securing-from-supply-chain-attacks).
If you need newer releases of your dependencies, consider exempting specific
dependencies like so:

```toml
[tool.uv]
exclude-newer = "7 days"
exclude-newer-package = {
    tqdm = "1 day",     # lower cooldown to a date/duration
    markupsafe = false, # ignore cooldown for this package
}
```

## Releases

For maintainers, run [scripts/release.py](scripts/release.py) to prepare a
release:

```bash
uv run scripts/release.py <version>  # or major/minor/patch
```

This will update the changelog heading and links, bump the version with
`uv version`, commit `build: bump version to <version>`, create a `v<version>`
tag, and give you the Git command to push.

Pushing the tag triggers [release.yml](.github/workflows/release.yml) which
builds and smoke-tests the wheel and source distribution, validates the tagged
entry with `parse-changelog`, publishes to PyPI, and extracts content from the
corresponding CHANGELOG.md entry to create a GitHub release.
