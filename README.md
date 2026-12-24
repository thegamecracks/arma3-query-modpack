# python-template

My best practices for modern Python projects!

## Features

- Project management with [uv](https://docs.astral.sh/uv/)
- Strict linting with [Ruff](https://docs.astral.sh/ruff/)
- Type checking with [ty](https://docs.astral.sh/ty/)
- Test suite with [pytest](https://docs.pytest.org/en/stable/)
- Code coverage with [Coverage.py](https://coverage.readthedocs.io/en/latest/)
- pre-commit hooks using [prek](https://prek.j178.dev/)
- Dependency updates with [Dependabot](.github/dependabot.yml)
- CI/CD security scanning with [zizmor](https://docs.zizmor.sh/)
- Markdown formatting with [rumdl](https://rumdl.dev/)
- Table of contents with [md-toc](https://github.com/frnmst/md-toc)
- Link checking with [lychee](https://lychee.cli.rs/)

## Table of contents

<!--TOC-->

- [python-template](#python-template)
  - [Features](#features)
  - [Table of contents](#table-of-contents)
  - [Getting started](#getting-started)
  - [Running tests](#running-tests)
  - [Publishing](#publishing)
  - [Opinionated configuration](#opinionated-configuration)
    - [Minimum dependency age](#minimum-dependency-age)
    - [Minimum coverage](#minimum-coverage)
    - [Ruff lint rules](#ruff-lint-rules)
    - [Wrapping long paragraphs](#wrapping-long-paragraphs)
  - [Setting up pre-commit](#setting-up-pre-commit)
  - [How do I bump my dependencies?](#how-do-i-bump-my-dependencies)
  - [Creating from scratch](#creating-from-scratch)
  - [License](#license)

<!--TOC-->

## Getting started

[Use this template](https://github.com/thegamecracks/python-template/generate)
when creating a new repository. Once you have your repo, all you need is
[uv](https://docs.astral.sh/uv/getting-started/installation/) (and preferably
[prek](https://prek.j178.dev/installation/#package-managers)) to get started:

```bash
git clone https://github.com/username/my-repo
cd my-repo
uv run python -c "import python_template; print(python_template.hello())"
# Hello, thegamecracks!
```

uv will automatically set up a virtual environment and install the project's
dependencies for you.

Use `uv add [--dev] <package>` to add dependencies (see
[docs](https://docs.astral.sh/uv/guides/projects/#managing-dependencies)), and
run `prek install` to install pre-commit hooks (see
[Setting up pre-commit](#setting-up-pre-commit)).

## Running tests

This project comes pre-configured with
[pytest](https://docs.pytest.org/en/stable/),
[Coverage.py](https://coverage.readthedocs.io/en/7.18.0/),
and [pytest-cov](https://pytest-cov.readthedocs.io/en/latest/readme.html).

```bash
uv run pytest  # runs --cov by default in [tool.pytest]
```

## Publishing

If you plan on publishing your app or library on PyPI, I suggest bumping and
tagging the version locally:

```bash
uv version --bump major  # or minor/patch
git add pyproject.toml uv.lock
git commit -m "build: bump version to 1.0.0"
git tag v1.0.0
git push
git push --tags  # triggers release.yml workflow
```

See
[Publishing to PyPI](https://docs.astral.sh/uv/guides/integration/github/#publishing-to-pypi)
for configuring Trusted Publishing with GitHub.
[release.yml](.github/workflows/release.yml) requires a `pypi` environment.

## Opinionated configuration

### Minimum dependency age

<https://docs.astral.sh/uv/reference/settings/#exclude-newer>

The `[tool.uv]` table in pyproject.toml has `exclude-newer = "7 days"` set. This
is to help protect you from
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

### Minimum coverage

<https://coverage.readthedocs.io/en/latest/config.html#report-fail-under>

The `[tool.coverage.report]` table has `fail_under = 100` set. This means
`uv run pytest` will fail if your test suite doesn't satisfy 100% coverage. You
can lower this to a different percentage like 90%, or omit the key to remove the
minimum coverage requirement.

If you don't want coverage measurements on every test run by default, you can
remove the `--cov` flag from the default `addopts` arguments in `[tool.pytest]`.

### Ruff lint rules

<https://docs.astral.sh/ruff/linter/#rule-selection>

In `[tool.ruff.lint]`, I have a bunch of lint rules enabled and disabled, and I
explicitly opted in to `ALL` future lint rules. If you want more stability,
remove `ALL` and tweak the lints to your liking. For example:

```toml
[tool.ruff.lint]
ignore = [
    # https://docs.astral.sh/ruff/rules/?linter=pydocstyle-d
    "D100",  # ignore undocumented public modules
    "D101",  # ignore undocumented public classes
    "D102",  # ignore undocumented public methods
    "D103",  # ignore undocumented public functions
]
```

See all Ruff rules at <https://docs.astral.sh/ruff/rules/>.

### Wrapping long paragraphs

<https://rumdl.dev/md013/#configuration>

`[tool.rumdl]` has `line-length = 80` to enforce line length in Markdown files,
and `[tool.rumdl.MD013]` has `reflow = true` set to auto-wrap paragraphs. If you
want rumdl to be less opinionated, increase the line length and disable reflow.

## Setting up pre-commit

[pre-commit](https://pre-commit.com/) and [prek](https://prek.j178.dev/) allows
you to run checks before every commit to ensure code quality. In this template,
I have md-toc, rumdl, lychee, Ruff, and ty configured to run on every commit
alongside pre-commit's first-party hooks. prek is a drop-in replacement for
pre-commit and I'd recommend using that, but both will work with the same
.pre-commit-config.yaml file.

Using prek:

```bash
uv tool install prek
prek install          # download and run hooks on all files
prek run --all-files  # install hooks to run before every commit
```

Using pre-commit:

```bash
uv tool install pre-commit
pre-commit run --all-files
pre-commit install
```

I also included a pre-commit.yml workflow to run pre-commit hooks in CI.

To update pre-commit hooks, run `prek update` or `pre-commit autoupdate`.

## How do I bump my dependencies?

Don't worry, you don't need to bump any versions in pyproject.toml yourself. uv
uses [uv.lock](https://docs.astral.sh/uv/concepts/projects/layout/#the-lockfile)
to pin your dependencies so everyone working on the repository gets the same
versions. If you want to bump all your dependencies at once, use
`uv lock --upgrade` or `uv sync --upgrade`.

Note that if you're publishing your app/library, you _should_ increase version
specifiers when your app relies on features from a newer version than the
minimum set in your pyproject.toml. Otherwise, consumers may use older and
incompatible dependencies, as lockfiles don't apply to their environments. For
example if you have `requests>=2.0.0` and want to raise the required version to
2.34.2, you can run `uv add "requests>=2.34.2"`.

Avoid setting upper bounds on your version specifiers like `<2.0.0` or
`~=1.0.0`. A major release from a library doesn't mean they're guaranteed to
break your code, you'll often gatekeep yourself from bug fixes and security
patches, and version solvers tend to backsolve dependencies to bypass the
requirement anyway. See Henry Schreiner's
[very thorough article](https://iscinumpy.dev/post/bound-version-constraints/)
on its problems in the Python ecosystem, and
[examples](https://iscinumpy.dev/post/bound-version-constraints/#upper-limits-are-valid-sometimes)
where upper bounds are necessary.

## Creating from scratch

If you don't want to blindly start a repository from this template, you can
follow uv's [guide](https://docs.astral.sh/uv/guides/projects/) on bootstrapping
new projects. Here's some hints on the project base to choose:

1. Is it a tool you want to publish so others can install with
   [pipx](https://pipx.pypa.io/stable/tutorial/getting-started.html) or
   [uv tool](https://docs.astral.sh/uv/guides/tools/)? `uv init --app`
2. Is it a library you want to publish so others can import it? `uv init --lib`
3. Is it an application where you only care about running inside the repository?
   `uv init --no-package`

If you're not used to Python's
[packaging ecosystem](https://packaging.python.org/en/latest/), (3) will feel
most familiar as it gives you a traditional `main.py` script you can run with
`uv run main.py`. However, it omits the `[build-system]` table from your
pyproject.toml which means you will not be able to publish your project in a
conventional manner for others to install. This is fine for internal apps where
you aren't planning to publish it, but if you're comfortable working with Python
packages, you can always choose (1) regardless of what app it is.

## License

This template is written under the [MIT](LICENSE) license.
