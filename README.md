# arma3-query-modpack

[![PyPI][pypi-badge]](https://pypi.org/project/arma3-query-modpack/)
[![release][release-badge]](https://docs.astral.sh/uv/)
[![tests](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/pytest.yml?style=flat-square&logo=pytest&label=tests)](https://docs.pytest.org/)
[![pre-commit](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/pre-commit.yml?style=flat-square&logo=precommit&label=pre-commit)](https://prek.j178.dev/)
[![zizmor](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/zizmor.yml?style=flat-square&logo=githubactions&label=zizmor)](https://docs.zizmor.sh/)

[pypi-badge]: https://img.shields.io/pypi/v/arma3-query-modpack?style=flat-square&logo=pypi
[release-badge]: https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/release.yml?style=flat-square&logo=uv&label=release

<!-- TODO: Record a vhs demo of the CLI and embed it here. -->

`arma3-query-modpack` queries an Arma 3 server with
[little-a2s](https://little-a2s.readthedocs.io/) and prints the modpack for that
server. Output can be plain text, a `rich` table, an Arma 3 Launcher HTML
preset, or an
[Arma 3 Unix Launcher](https://github.com/muttleyxd/arma3-unix-launcher)
`.a3ulml` preset. This lets you check which mods a server requires without
launching Arma 3.

> [!NOTE]
> The CLI is still being implemented. See the
> [open issues](https://github.com/thegamecracks/arma3-query-modpack/issues)
> for progress.

## Table of contents

<!--TOC-->

- [arma3-query-modpack](#arma3-query-modpack)
  - [Table of contents](#table-of-contents)
  - [Usage](#usage)
  - [Development](#development)
    - [Running tests](#running-tests)
    - [Setting up pre-commit](#setting-up-pre-commit)
  - [License](#license)

<!--TOC-->

## Usage

Python 3.14 is required. You can install the CLI as a
[uv tool](https://docs.astral.sh/uv/guides/tools/) from Git:

```bash
uv tool install git+https://github.com/thegamecracks/arma3-query-modpack
arma3-query-modpack arma.thegamecracks.xyz
```

Or clone the repository and run it from the checkout:

```bash
git clone https://github.com/thegamecracks/arma3-query-modpack
cd arma3-query-modpack
uv run arma3-query-modpack arma.thegamecracks.xyz
```

Pass `HOST:PORT` to query a specific port, or just `HOST` to let the CLI find
it. For host-only addresses, the CLI looks up the server's `_arma3._udp` SRV
record, adds 1 to its advertised game port for the query port, and otherwise
falls back to port 2303. Use bracket syntax for IPv6 addresses, e.g. `[::1]` or
`[::1]:2303`.

Use `-f/--format` to choose the output format: `plain`, `rich`, `html`, or
`a3ulml`. The default is `rich` when stdout is a terminal and `plain` when
stdout is piped. For example, you can write an Arma 3 Launcher preset directly
to a file:

```bash
arma3-query-modpack -f html wh.thegamecracks.xyz:2307 > modpack.html
```

## Development

### Running tests

Run the test suite with [pytest](https://docs.pytest.org/en/stable/) and
[Coverage.py](https://coverage.readthedocs.io/en/latest/):

```bash
uv run pytest  # runs --cov by default in [tool.pytest]
```

The test suite enforces 100% branch coverage through `[tool.coverage.report]` in
pyproject.toml.

### Setting up pre-commit

[pre-commit](https://pre-commit.com/) and [prek](https://prek.j178.dev/) let you
run checks before every commit. This repository configures md-toc, rumdl,
lychee, Ruff, and ty alongside pre-commit's first-party hooks. prek is a drop-in
replacement for pre-commit, and both work with the same .pre-commit-config.yaml
file.

Using prek:

```bash
uv tool install prek
prek install          # install hooks to run before every commit
prek run --all-files  # run hooks on all files
```

Using pre-commit:

```bash
uv tool install pre-commit
pre-commit install
pre-commit run --all-files
```

The [pre-commit.yml](.github/workflows/pre-commit.yml) workflow runs these hooks
in CI. To update hooks, run `prek update` or `pre-commit autoupdate`.

## License

This project is written under the [MIT](LICENSE) license.
