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
  - [AI usage](#ai-usage)
    - [References](#references)

<!--TOC-->

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) for project
  management
- [prek](https://prek.j178.dev/installation/#package-managers) for pre-commit
  hooks (or [pre-commit](https://pre-commit.com/))
  - `uv tool install prek` or `uv tool install pre-commit`
- [just](https://just.systems/man/en/) for test recipes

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
just test      # runs the test suite on Python 3.11-3.15
just test 3.12 # runs the test suite on one Python version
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
builds and tests the package, publishes to PyPI, and extracts content from the
corresponding CHANGELOG.md entry to create a GitHub release.

## AI usage

You may use AI tools to help write code, tests, documentation, and other
contributions, including fully automated contributions, as long as you disclose
them and a human takes responsibility for the result.

- **Human-submitted contributions**: disclose AI assistance in the pull request
  description, including the tool, model, and what it helped with. Commit
  trailers like `Assisted-by: <tool>` are welcome but optional. Human-submitted
  pull request descriptions should be written by you, permitting translation or
  grammar help from AI.
- **Agent-authored submissions**: an agent may open an issue or pull request
  without prior human review if the body starts with the automation preamble and
  discloses its own tool and model. The responsible human is expected to answer
  questions and respond to review feedback in their own words. Agents must not
  post comments or review replies on a contributor's behalf.
- **Understanding and accountability**: review and test your submissions. You
  are accountable for it and should be able to explain it in your own words.
- **Readiness**: do not implement an issue until maintainers have agreed on the
  design or approach in the issue or a linked discussion. If that is unclear,
  ask before writing code. Writing code is cheap; designing the right solution
  is not.
- **Discussion**: write your own comments and review replies. AI may be used for
  translation or grammar editing, but it should be your own thoughts. When
  quoting AI output as evidence, mark it clearly as quoted or fenced text.
- **Reviewability**: a contribution should be worth the maintainer time it takes
  to review. Low-effort or unreviewed submissions may be closed without review.

When an agent posts an issue or pull request, start the body with:

```markdown
> [!CAUTION]
>
> This <issue|pull request> was automated by an agent.
```

### References

- <https://pandas.pydata.org/docs/dev/development/contributing.html#automated-contributions-policy>
- <https://github.com/llvm/llvm-project/blob/main/llvm/docs/AIToolPolicy.md>
- <https://jacobtomlinson.dev/posts/2026/guiding-your-contributors-agents-to-better-behaviours/>
