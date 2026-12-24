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

## Table of contents

<!--TOC-->

- [arma3-query-modpack](#arma3-query-modpack)
  - [Table of contents](#table-of-contents)
  - [Installation](#installation)
  - [Usage](#usage)
    - [Arguments](#arguments)
    - [Exit codes](#exit-codes)
    - [Logging](#logging)
  - [Output formats](#output-formats)
    - [Plain](#plain)
    - [Rich](#rich)
    - [Arma 3 Launcher HTML](#arma-3-launcher-html)
    - [Arma 3 Unix Launcher](#arma-3-unix-launcher)
  - [Development](#development)
    - [Running tests](#running-tests)
    - [Setting up pre-commit](#setting-up-pre-commit)
    - [Fixture workflow](#fixture-workflow)
  - [License](#license)

<!--TOC-->

## Installation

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

## Usage

Pass `HOST:PORT` to query a specific port, or just `HOST` to let the CLI find
it. For host-only addresses, the CLI looks up the server's `_arma3._udp` SRV
record, adds 1 to its advertised game port for the query port, and otherwise
falls back to port 2303. An explicit port skips the SRV lookup. IP literals also
skip SRV lookups and use port 2303 when no port is given.

Use bracket syntax for IPv6 addresses, e.g. `[::1]` or `[::1]:2303`. Unbracketed
IPv6 addresses are rejected as ambiguous.

### Arguments

| Argument        | Description                                                    | Default                              |
| --------------- | -------------------------------------------------------------- | ------------------------------------ |
| `HOST[:PORT]`   | Server address; port must be from 1 to 65535                   | SRV record or query port 2303        |
| `-f`, `--format` | Output format: `plain`, `rich`, `html`, or `a3ulml`            | `rich` on a TTY, `plain` otherwise   |
| `--timeout`     | Query timeout in seconds; must be finite and greater than 0    | `3.0`                                |
| `-v`, `--verbose` | Enable DEBUG logging                                          | Off                                  |
| `-h`, `--help`  | Show usage and exit                                            |                                      |

### Exit codes

| Code | Meaning                                                                                  |
| ---- | ---------------------------------------------------------------------------------------- |
| `0`  | The query succeeded, including when the server requires no mods.                         |
| `1`  | SRV resolution or an A2S query or parse failed. The error is logged to stderr with no preset output written to stdout. |
| `2`  | Invalid arguments or usage.                                                              |

### Logging

Logs are written to stderr, leaving stdout for the requested output. The default
level is INFO, and `-v/--verbose` enables DEBUG logging with additional details
and tracebacks for failures. On a terminal, `rich` colours log levels and
highlights messages; when piped, the messages are plain text with the
`LEVEL    > message` layout. Because logs never mix into stdout, redirecting a
preset format to a file captures only the preset.

Undefined Steam IDs (zero) produce warnings for every format. When a format
omits an entry, that omission is also logged: Creator DLCs omitted from HTML and
`.a3ulml` output at INFO, and Mods with an undefined Steam ID omitted from
`.a3ulml` output at WARNING.

## Output formats

Use `-f/--format` to choose the output format. The examples below are short
excerpts from the committed fixture for `arma.thegamecracks.xyz:2303`; log lines
are omitted.

### Plain

`plain` is the default when stdout is not a terminal. Each Mod prints its Steam
ID and raw display name on one line, and each Creator DLC prints `(DLC)`
followed by its resolved name. Entries stay in server order. An empty server
writes nothing to stdout.

```text
2647830    (DLC) Arma 3 Creator DLC: Expeditionary Forces
2647760    (DLC) Arma 3 Creator DLC: Reaction Forces
1681170    (DLC) Arma 3 Creator DLC: Western Sahara
2794721649 Advanced Vault System
450814997  Community Base Addons v3.20.0
```

### Rich

`rich` is the default when stdout is a terminal. It displays a table titled with
the server name, numbered entries, and a count footer. Creator DLCs resolve to
their names, and Mods with a Workshop ID link to their Steam Workshop page when
the terminal supports links. This format also queries A2S_INFO for the server
name.

```text
                     Warriors Haven Framework Test
╭────┬────────────┬──────┬────────────────────────────────────────────╮
│  # │   Steam ID │ Type │ Name                                       │
├────┼────────────┼──────┼────────────────────────────────────────────┤
│  1 │    2647830 │ DLC  │ Arma 3 Creator DLC: Expeditionary Forces   │
│  2 │    2647760 │ DLC  │ Arma 3 Creator DLC: Reaction Forces        │
│  3 │    1681170 │ DLC  │ Arma 3 Creator DLC: Western Sahara         │
│  4 │ 2794721649 │ Mod  │ Advanced Vault System                      │
...
╰────┴────────────┴──────┴────────────────────────────────────────────╯
                       26 mods, 3 DLCs, 29 total
```

### Arma 3 Launcher HTML

`html` writes a complete Arma 3 Launcher HTML preset to stdout. Redirect it to a
file and drag that file onto the Launcher window, or import it from the MODS tab
using PRESET and IMPORT:

```bash
arma3-query-modpack -f html wh.thegamecracks.xyz:2307 > modpack.html
```

The preset includes Mods in server order and omits Creator DLCs. Mods with an
undefined Steam ID are written as `Local` entries instead of broken Steam links.
When stdout is a terminal, the HTML is syntax-highlighted; redirected output is
plain HTML.

```html
<?xml version="1.0" encoding="utf-8"?>
<html>
  <!-- ... trimmed ... -->
        <tr data-type="ModContainer">
          <td data-type="DisplayName">Advanced Vault System</td>
          <td>
            <span class="from-steam">Steam</span>
          </td>
          <td>
            <a href="https://steamcommunity.com/sharedfiles/filedetails/?id=2794721649" data-type="Link">https://steamcommunity.com/sharedfiles/filedetails/?id=2794721649</a>
          </td>
        </tr>
```

### Arma 3 Unix Launcher

`a3ulml` writes an Arma 3 Unix Launcher `.a3ulml` preset as JSON. Mods are
sorted case-insensitively by display name, and each entry has `enabled`, `name`,
and `path` (the Workshop ID as a string). Creator DLCs and Mods with an
undefined Steam ID are omitted. When stdout is a terminal, the JSON is
syntax-highlighted; redirected output is plain JSON.

```json
{
    "mods": [
        {
            "enabled": true,
            "name": "@ch_view_distance",
            "path": "837729515"
        },
        {
            "enabled": true,
            "name": "@drongos_grenade_tweaks",
            "path": "3435581126"
        }
    ]
}
```

## Development

### Running tests

Run the test suite with [pytest](https://docs.pytest.org/en/stable/) and
[Coverage.py](https://coverage.readthedocs.io/en/latest/):

```bash
uv run pytest  # runs --cov by default in [tool.pytest]
```

The test suite enforces 100% branch coverage through `[tool.coverage.report]` in
pyproject.toml. Tests reach application code only through
`arma3_query_modpack.cli.main`, and fixture-backed stubs keep the suite offline.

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

### Fixture workflow

The tests use committed A2S server fixtures under `tests/fixtures/<slug>/`:
`info.json` stores an A2S_INFO response and `rules.bin` stores the encoded
A2S_RULES response. To capture or refresh fixtures from live servers, run:

```bash
uv run python scripts/capture_fixtures.py
```

The script queries every server in `SERVERS` in
[scripts/capture_fixtures.py](scripts/capture_fixtures.py) concurrently with a
3-second timeout and overwrites the `info.json` and `rules.bin` files for each
server that succeeds. It exits with code 1 if any capture fails.

To add a server to the fixture suite:

1. Add a `"slug": ("host", port)` entry to `SERVERS` in
   [scripts/capture_fixtures.py](scripts/capture_fixtures.py).
2. Run the capture script and commit the new fixture files.
3. Add the matching `(host, port): "slug"` entry to `ADDRESS_TO_SLUG` in
   [tests/fixtures/a2s_stubs.py](tests/fixtures/a2s_stubs.py).
4. Update the fixture test parameters in
   [tests/test_fixtures.py](tests/test_fixtures.py) for the new slug and its
   expected mod count.
5. Run `uv run pytest` to check the new fixture.

`cli.main` accepts an injectable `client_factory` (and `resolver`) so tests can
run offline through `tests.fixtures.a2s_stubs.client_factory` and `StubA2S`
instead of contacting live servers. pytest never needs network access.

## License

This project is written under the [MIT](LICENSE) license.
