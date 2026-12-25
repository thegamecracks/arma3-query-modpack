# arma3-query-modpack

[![PyPI][pypi-badge]](https://pypi.org/project/arma3-query-modpack/)
[![release][release-badge]](https://docs.astral.sh/uv/)
[![tests](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/pytest.yml?style=flat-square&logo=pytest&label=tests)](https://docs.pytest.org/)
[![pre-commit](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/pre-commit.yml?style=flat-square&logo=precommit&label=pre-commit)](https://prek.j178.dev/)
[![zizmor](https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/zizmor.yml?style=flat-square&logo=githubactions&label=zizmor)](https://docs.zizmor.sh/)

[pypi-badge]: https://img.shields.io/pypi/v/arma3-query-modpack?style=flat-square&logo=pypi
[release-badge]: https://img.shields.io/github/actions/workflow/status/thegamecracks/arma3-query-modpack/release.yml?style=flat-square&logo=uv&label=release

> Finally, I have a new use for my
> [little-a2s](https://little-a2s.readthedocs.io/) library!

`arma3-query-modpack` is a CLI to query and present modpacks of Arma 3 servers
using [A2S](https://developer.valvesoftware.com/wiki/Server_queries) and Real
Virtuality's
[Server Browser Protocol](https://community.bistudio.com/wiki/Arma_3:_ServerBrowserProtocol3).
It prints in plain text,
[Rich](https://rich.readthedocs.io/en/stable/introduction.html) tables, Arma 3
Launcher presets, and
[Arma 3 Unix Launcher](https://github.com/muttleyxd/arma3-unix-launcher)
`.a3ulml` presets.

![arma3-query-modpack demo](https://raw.githubusercontent.com/thegamecracks/arma3-query-modpack/refs/heads/main/docs/demo.gif)

It can also create modpacks from your installed mods filtered to ones allowed on
a given server (see [Filtering installed Mods](#filtering-installed-mods)).

> [!CAUTION]
>
> Disclaimer! The source code is vibe coded.
>
> I designed these features based on my technical knowledge of Arma 3 and used
> my [python-template](https://github.com/thegamecracks/python-template) as a
> baseline for quality assurance, but I did not hand-write the source code or
> tests. I also don't have the expertise of ~~Dedmen~~ I mean, Bohemia
> Interactive, to know how the Arma 3 Launcher and Real Virtuality work
> definitively.

## Table of contents

<!--TOC-->

- [arma3-query-modpack](#arma3-query-modpack)
  - [Table of contents](#table-of-contents)
  - [Installation](#installation)
  - [Usage](#usage)
    - [Filtering installed Mods](#filtering-installed-mods)
    - [Unknown mods](#unknown-mods)
    - [Creator DLC](#creator-dlc)
  - [Output formats](#output-formats)
    - [Plain](#plain)
    - [Rich](#rich)
    - [Arma 3 Launcher](#arma-3-launcher)
    - [Arma 3 Unix Launcher](#arma-3-unix-launcher)
  - [Development](#development)
    - [Running tests](#running-tests)
    - [Setting up pre-commit](#setting-up-pre-commit)
    - [Fixture workflow](#fixture-workflow)
  - [License](#license)

<!--TOC-->

## Installation

Python 3.11 or newer is required. You can install the CLI with pip,
[pipx](https://pipx.pypa.io/stable/tutorial/getting-started.html), or
[uv](https://docs.astral.sh/uv/guides/tools/):

```bash
uv tool install arma3-query-modpack
```

Or install the development version:

```bash
uv tool install git+https://github.com/thegamecracks/arma3-query-modpack
```

Or clone the repository:

```bash
git clone https://github.com/thegamecracks/arma3-query-modpack
cd arma3-query-modpack
uv run arma3-query-modpack arma.thegamecracks.xyz
```

## Usage

```py
$ arma3-query-modpack --help
usage: arma3-query-modpack [-h] {query,filter} ...

Query Arma 3 servers for their modpacks. The legacy HOST[:PORT] form is accepted as an alias for
query.

positional arguments:
  {query,filter}
    query         query a server for its modpack
    filter        filter installed Mods against a server's signatures

options:
  -h, --help      show this help message and exit
```

Use the `query` subcommand to get a server's modpack:

```bash
arma3-query-modpack query 127.0.0.1
arma3-query-modpack query 127.0.0.1:2303
arma3-query-modpack query arma.thegamecracks.xyz
arma3-query-modpack query arma.thegamecracks.xyz:2303
arma3-query-modpack query [::1]
arma3-query-modpack query [::1]:2303
```

You can pass host+port to query a specific port, or just the host. The host can
be an IPv4 address, IPv6 address (pending support in Arma 3), or a domain name.

`arma3-query-modpack HOST[:PORT]` is accepted as an alias for `query`.

> [!NOTE]
>
> If you give a domain name without a port, the CLI will lookup that domain's
> `_arma3._udp`
> [SRV record](https://www.cloudflare.com/learning/dns/dns-records/dns-srv-record/)
> first to find the game port (see
> [T127943](https://feedback.bistudio.com/T127943)). If it doesn't exist, it'll
> resolve A/AAAA records and assume 2303 as the default query port.

`arma3-query-modpack` writes output to stdout, and logs to stderr. You can save
modpacks by redirecting standard output to a file:

```bash
$ arma3-query-modpack query -f html arma.thegamecracks.xyz > thegamecracks_modpack.html
INFO     > Resolved SRV record, using query port 2303
INFO     > Querying arma.thegamecracks.xyz:2303
INFO     > Server requires 29 mod entries
INFO     > Omitted DLC 2647830 (Arma 3 Creator DLC: Expeditionary Forces)
INFO     > Omitted DLC 2647760 (Arma 3 Creator DLC: Reaction Forces)
INFO     > Omitted DLC 1681170 (Arma 3 Creator DLC: Western Sahara)

$ head thegamecracks_modpack.html
<?xml version="1.0" encoding="utf-8"?>
<html>
  <!--Created by arma3-query-modpack: https://github.com/thegamecracks/arma3-query-modpack-->
  <head>
    <meta name="arma:Type" content="list" />
    <meta name="generator" content="Arma 3 Launcher - https://arma3.com" />
    <title>Arma 3</title>
    <link href="https://fonts.googleapis.com/css?family=Roboto" rel="stylesheet" type="text/css" />
    <style>
body {
```

### Filtering installed Mods

The `filter` subcommand lets you query a server and return every installed mod
and CDLC you have that will (likely) be accepted:

```bash
arma3-query-modpack filter arma.thegamecracks.xyz
arma3-query-modpack filter arma.thegamecracks.xyz ~/.steam/steam/steamapps/workshop/content/107410
arma3-query-modpack filter arma.thegamecracks.xyz \
  ~/.steam/steam/steamapps/common/Arma\ 3 \
  ~/.steam/steam/steamapps/workshop/content/107410
```

![Modpack filtering demo](https://raw.githubusercontent.com/thegamecracks/arma3-query-modpack/refs/heads/main/docs/filter.gif)

On Linux, the default paths are the two listed above. On Windows, it's:

- `C:\Program Files (x86)\Steam\steamapps\common\Arma 3`
- `C:\Program Files (x86)\Steam\steamapps\workshop\content\107410`

I tried approximating the same signature heuristic that the Arma 3 Launcher
uses. Basically, the
[Server Browser Protocol](https://community.bistudio.com/wiki/Arma_3:_ServerBrowserProtocol3)
returns a list of `.bikey` files that the server has installed (I think
technically they're the keys' authorities, not literal filenames). Every mod has
`.pbo` addon files (`.ebo` for CDLC), and each one can be signed by a private
key to produce a `.bisign` signature embedding the public key and its authority
name.

For each mod this CLI discovers, it makes sure every addon has an accompanying
`.bisign` signature, and the authority shown in the filename must match one of
the authorities reported by the server. If any addon doesn't satisfy this, it
almost definitely won't be allowed by the server. If it does satisfy all, then
it _probably_ will be allowed, although we can't guarantee it since we're not
truly verifying the signatures.

> [!NOTE]
>
> To save some disk I/O, the CLI parses just the filename instead of reading the
> `.bisign` contents. Also, key authorities are compared case-insensitively. I
> don't know if the launcher does it this way or the other way.

It's possible some mods may be signed by two distinct private keys that
incorrectly reuse the same authority name, in which case I believe the Arma 3
Launcher would also report those as false positives (i.e. it thinks the mod is
allowed when it's really not). SNMods is one example IIRC.

Required mods get additional checksums that the Arma 3 Launcher can validate
alongside signature authorities, but this CLI doesn't do that.

If the server returns an empty signature list, the `filter` command will exit
with an error because it means either the server has signature verification
disabled, or the server exceeded the 255-key protocol limit (Arma 3 v2.22).

### Unknown mods

If a mod isn't on Steam Workshop or the author never publishes an update to
their mod, that mod's meta.cpp file will have `publishedid = 0;` instead of a
Workshop ID. In this case, we can't retrieve the URL to download the mod, and
only the Arma 3 Launcher will know if you have the mod installed via signature
verification. All we can do is log it and give you the mod's (reported) name so
you can find it on workshop if it exists.

### Creator DLC

AFAIK the HTML and Arma 3 Unix Launcher presets don't support loading CDLC, so
we only log it if the server requires them.

## Output formats

### Plain

```text
2647830    (DLC) Arma 3 Creator DLC: Expeditionary Forces
2647760    (DLC) Arma 3 Creator DLC: Reaction Forces
1681170    (DLC) Arma 3 Creator DLC: Western Sahara
2794721649 Advanced Vault System
450814997  Community Base Addons v3.20.0
```

This is the default when stdout is not a terminal.

### Rich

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

This is the default when stdout is a terminal. If your terminal supports OSC 8
hyperlinks, each entry will get links to their corresponding Steam pages. You
also get the server name as a bonus (only rich queries this).

### Arma 3 Launcher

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

Use this if you want to download all mods at once by dragging it into the
Launcher window, or importing it as a preset. Usually you'd combine this with
`>` shell redirection to save it to a file, e.g.
`arma3-query-modpack query -f html ... > modpack.html`.

If this is the only reason you need the CLI though, I would suggest using the
Launcher's server browser instead. The servers tab can list and download mods
the same way that this CLI does (A2S queries), and it's usually more convenient
than sharing modpack files. It also works with Creator DLCs, which modpack files
don't support (I think).

If you see a `Local` entry, that mod doesn't have a defined Workshop ID (see
[Unknown mods](#unknown-mods)), so you'll need to download it yourself.

### Arma 3 Unix Launcher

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

Basically the same as Arma 3 Launcher presets, but for the
[Arma 3 Unix Launcher](https://github.com/muttleyxd/arma3-unix-launcher).

## Development

### Running tests

Run the test suite with [just](https://just.systems/),
[pytest](https://docs.pytest.org/en/stable/), and
[Coverage.py](https://coverage.readthedocs.io/en/latest/):

```bash
just test       # runs the suite on Python 3.11 through 3.15
just test 3.12  # runs one version
```

Each Python version gets its own environment under `.venvs/`, and `just test`
installs missing interpreters with uv. `just clean` removes those environments.
`[tool.pytest]` enables `--cov` by default.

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
