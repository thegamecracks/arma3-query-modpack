"""CLI-seam tests for arma3-query-modpack."""

import asyncio
import json
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from dns.resolver import NXDOMAIN, NoAnswer
from little_a2s import ClientEventInfo, ClientEventRules

from arma3_query_modpack.cli import main
from tests.fixtures.a2s_stubs import (
    StubA2S,
    client_factory,
    rules_with_dlc_id,
    rules_with_entries,
)

EXPECTED_ARMA_OUTPUT = (
    "2647830    (DLC) Arma 3 Creator DLC: Expeditionary Forces\n"
    "2647760    (DLC) Arma 3 Creator DLC: Reaction Forces\n"
    "1681170    (DLC) Arma 3 Creator DLC: Western Sahara\n"
    "2794721649 Advanced Vault System\n"
    "2198339170 Alternative Running\n"
    "3085697583 Automatic Warning Suppressor\n"
    "2791403093 Better Inventory\n"
    "450814997  Community Base Addons v3.20.0\n"
    "837729515  @ch_view_distance\n"
    "2993442344 Dying and Hit Reactions\n"
    "3435581126 @drongos_grenade_tweaks\n"
    "3346427969 Hide Among The Grass\n"
    "3333302397 JCA - Infantry Arsenal\n"
    "3473383676 JCA - Infantry Equipment\n"
    "3407948300 JSRS Soundmod 2025 - v4.3.0.5\n"
    "2969350304 @ladder_tweak_remastered\n"
    "3289651152 MTK - Faster Pistol Swap\n"
    "3525204764 PDB\n"
    "2806487814 WebKnights Footsteps\n"
    "2129532219 SFX Project: Remastered\n"
    "1867660876 Pylon Manager V5\n"
    "3450227250 @reload_while_aiming\n"
    "770418577  @splendid_smoke\n"
    "708931058  @ssd_death_screams_21\n"
    "1808723766 Swim Faster\n"
    "441854566  CSAT Modification Project 1.8.5\n"
    "826105694  @the_csat_modification_project_replacement\n"
    "3608865966 Warriors Haven Backpacks\n"
    "3132949782 WBK Simple Blood\n"
)


_HTML_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "html"
EXPECTED_HTML_PREFIX = (_HTML_FIXTURES_DIR / "prefix.html").read_text(encoding="utf-8")
EXPECTED_HTML_SUFFIX = (_HTML_FIXTURES_DIR / "suffix.html").read_text(encoding="utf-8")


def _expected_html_row(name: str, steam_id: int) -> str:
    url = f"https://steamcommunity.com/sharedfiles/filedetails/?id={steam_id}"

    return (
        '        <tr data-type="ModContainer">\n'
        f'          <td data-type="DisplayName">{name}</td>\n'
        "          <td>\n"
        '            <span class="from-steam">Steam</span>\n'
        "          </td>\n"
        "          <td>\n"
        f'            <a href="{url}" data-type="Link">{url}</a>\n'
        "          </td>\n"
        "        </tr>\n"
    )


def _expected_html_local_row(name: str, meta_name: str | None = None) -> str:
    if meta_name is None:
        meta_name = name

    return (
        '        <tr data-type="ModContainer">\n'
        f'          <td data-type="DisplayName">{name}</td>\n'
        "          <td>\n"
        '            <span class="from-local">Local</span>\n'
        "          </td>\n"
        "          <td>\n"
        '            <span class="whups" data-type="Link" '
        f'data-meta="local:{meta_name}|{meta_name}|" />\n'
        "          </td>\n"
        "        </tr>\n"
    )


class _RecordingStream:
    def __init__(self, name: str, events: list[str]) -> None:
        self.name = name
        self.events = events

    def write(self, text: str) -> int:
        if self.name == "stdout" and text:
            self.events.append("stdout.write")
        elif "has an undefined Steam ID" in text:
            self.events.append("stderr.warning")
        elif "Omitted" in text:
            self.events.append("stderr.omitted")

        return len(text)

    def flush(self) -> None:
        if self.name == "stdout":
            self.events.append("stdout.flush")

    def isatty(self) -> bool:
        return False


class _FailingClient(StubA2S):
    async def rules(self) -> ClientEventRules:
        raise ValueError("malformed rules")  # noqa: TRY003


class _FailingInfoClient(StubA2S):
    async def info(self) -> ClientEventInfo:
        raise ValueError("malformed info")  # noqa: TRY003


class _SlowClient(StubA2S):
    async def rules(self) -> ClientEventRules:
        await asyncio.sleep(1)

        return await super().rules()


@dataclass(frozen=True, slots=True, kw_only=True)
class _FakeSrvRecord:
    priority: int
    weight: int
    port: int
    target: str


class _FakeResolver:
    def __init__(
        self,
        result: list[_FakeSrvRecord] | Exception | None = None,
    ) -> None:
        self.result = [] if result is None else result
        self.calls: list[tuple[str, str, float]] = []

    async def resolve(
        self,
        qname: str,
        rdtype: str,
        *,
        lifetime: float,
    ) -> list[_FakeSrvRecord]:
        self.calls.append((qname, rdtype, lifetime))

        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_default_format_is_rich_on_tty(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A terminal stdout defaults to the rich table formatter."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert main(["arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    out = capsys.readouterr().out
    assert "╭" in out
    assert "Warriors Haven Framework Test" in out
    assert "26 mods, 3 DLCs, 29 total" in out


def test_default_format_is_plain_when_piped(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A piped stdout defaults to plain text output."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert main(["arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    assert capsys.readouterr().out == EXPECTED_ARMA_OUTPUT


def test_explicit_plain_format_overrides_tty_default(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Passing -f plain suppresses rich output even on a terminal."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert main(["arma.thegamecracks.xyz:2303", "-f", "plain"], client_factory=client_factory) == 0
    out = capsys.readouterr().out
    assert out == EXPECTED_ARMA_OUTPUT
    assert "╭" not in out


def test_plain_output_for_arma_fixture(capsys: pytest.CaptureFixture[str]) -> None:
    """The plain formatter prints every entry in server order without a header."""
    assert main(["arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    captured = capsys.readouterr()
    assert captured.out == EXPECTED_ARMA_OUTPUT
    assert "INFO     > Querying arma.thegamecracks.xyz:2303" in captured.err
    assert "INFO     > Server requires 29 mod entries" in captured.err
    assert "No port specified" not in captured.err
    assert "DEBUG     > " not in captured.err


def test_plain_output_preserves_raw_mod_names(capsys: pytest.CaptureFixture[str]) -> None:
    """Mod names are emitted verbatim, including leading @ characters."""
    assert main(["wh.thegamecracks.xyz:2307"], client_factory=client_factory) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 56
    assert "3494251315 @Alex Mini Mod_Signed" in lines
    assert "648172507  @GOS Al Rayak" in lines


def test_plain_output_tolerates_undefined_steam_ids(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Undefined Steam IDs are warned about per entry while plain still shows zero."""
    rules = rules_with_entries(
        [
            (0, False, "Unpublished Mod"),
            (450814997, False, "Community Base Addons v3.20.0"),
            (0, False, "Unpublished Mod"),
            (0, True, ""),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        "0          Unpublished Mod",
        "450814997  Community Base Addons v3.20.0",
        "0          Unpublished Mod",
        "0          (DLC) unknown dlc",
    ]
    warnings = [line for line in captured.err.splitlines() if line.startswith("WARNING  > ")]
    assert warnings == [
        "WARNING  > Mod 'Unpublished Mod' has an undefined Steam ID (0)",
        "WARNING  > Mod 'Unpublished Mod' has an undefined Steam ID (0)",
        "WARNING  > Creator DLC has an undefined Steam ID (0)",
    ]


def test_undefined_steam_id_warning_precedes_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The undefined Steam ID warning is logged before stdout is written."""
    events: list[str] = []
    monkeypatch.setattr(sys, "stdout", _RecordingStream("stdout", events))
    monkeypatch.setattr(sys, "stderr", _RecordingStream("stderr", events))
    rules = rules_with_entries([(0, False, "Unpublished Mod")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "plain"], client_factory=factory) == 0
    assert events.index("stderr.warning") < events.index("stdout.write")


def test_empty_server_emits_no_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    """A server with no mods logs an INFO message and writes nothing to stdout."""
    assert main(["ia1.420thdelta.net:2303"], client_factory=client_factory) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > Server requires no mods" in captured.err


EXPECTED_ARMA_RICH_BODY = [
    "╭────┬────────────┬──────┬────────────────────────────────────────────╮",
    "│  # │   Steam ID │ Type │ Name                                       │",
    "├────┼────────────┼──────┼────────────────────────────────────────────┤",
    "│  1 │    2647830 │ DLC  │ Arma 3 Creator DLC: Expeditionary Forces   │",
    "│  2 │    2647760 │ DLC  │ Arma 3 Creator DLC: Reaction Forces        │",
    "│  3 │    1681170 │ DLC  │ Arma 3 Creator DLC: Western Sahara         │",
    "│  4 │ 2794721649 │ Mod  │ Advanced Vault System                      │",
    "│  5 │ 2198339170 │ Mod  │ Alternative Running                        │",
    "│  6 │ 3085697583 │ Mod  │ Automatic Warning Suppressor               │",
    "│  7 │ 2791403093 │ Mod  │ Better Inventory                           │",
    "│  8 │  450814997 │ Mod  │ Community Base Addons v3.20.0              │",
    "│  9 │  837729515 │ Mod  │ @ch_view_distance                          │",
    "│ 10 │ 2993442344 │ Mod  │ Dying and Hit Reactions                    │",
    "│ 11 │ 3435581126 │ Mod  │ @drongos_grenade_tweaks                    │",
    "│ 12 │ 3346427969 │ Mod  │ Hide Among The Grass                       │",
    "│ 13 │ 3333302397 │ Mod  │ JCA - Infantry Arsenal                     │",
    "│ 14 │ 3473383676 │ Mod  │ JCA - Infantry Equipment                   │",
    "│ 15 │ 3407948300 │ Mod  │ JSRS Soundmod 2025 - v4.3.0.5              │",
    "│ 16 │ 2969350304 │ Mod  │ @ladder_tweak_remastered                   │",
    "│ 17 │ 3289651152 │ Mod  │ MTK - Faster Pistol Swap                   │",
    "│ 18 │ 3525204764 │ Mod  │ PDB                                        │",
    "│ 19 │ 2806487814 │ Mod  │ WebKnights Footsteps                       │",
    "│ 20 │ 2129532219 │ Mod  │ SFX Project: Remastered                    │",
    "│ 21 │ 1867660876 │ Mod  │ Pylon Manager V5                           │",
    "│ 22 │ 3450227250 │ Mod  │ @reload_while_aiming                       │",
    "│ 23 │  770418577 │ Mod  │ @splendid_smoke                            │",
    "│ 24 │  708931058 │ Mod  │ @ssd_death_screams_21                      │",
    "│ 25 │ 1808723766 │ Mod  │ Swim Faster                                │",
    "│ 26 │  441854566 │ Mod  │ CSAT Modification Project 1.8.5            │",
    "│ 27 │  826105694 │ Mod  │ @the_csat_modification_project_replacement │",
    "│ 28 │ 3608865966 │ Mod  │ Warriors Haven Backpacks                   │",
    "│ 29 │ 3132949782 │ Mod  │ WBK Simple Blood                           │",
    "╰────┴────────────┴──────┴────────────────────────────────────────────╯",
]


def test_rich_output_for_arma_fixture(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rich formatter renders a titled table and count footer in server order."""
    monkeypatch.setenv("COLUMNS", "120")
    assert (
        main(
            ["arma.thegamecracks.xyz:2303", "-f", "rich"],
            client_factory=client_factory,
        )
        == 0
    )
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert lines[0].strip() == "Warriors Haven Framework Test"
    assert lines[1:-1] == EXPECTED_ARMA_RICH_BODY
    assert lines[-1].strip() == "26 mods, 3 DLCs, 29 total"
    assert "INFO     > Server requires 29 mod entries" in captured.err


def test_rich_output_for_wh_fixture_preserves_mod_names(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rich formatter keeps raw mod names and reports zero DLCs."""
    monkeypatch.setenv("COLUMNS", "120")
    assert (
        main(
            ["wh.thegamecracks.xyz:2307", "-f", "rich"],
            client_factory=client_factory,
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Warriors Haven Invade & Annex | discord.gg/9uNHvhvJVB" in out
    assert "│  3 │ 3494251315 │ Mod  │ @Alex Mini Mod_Signed" in out
    assert "56 mods, 0 DLCs, 56 total" in out
    assert len([line for line in out.splitlines() if line.startswith("│")]) == 57


def test_rich_output_for_empty_server_shows_empty_table(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The rich formatter still shows its title, headers, and zero counts."""
    assert (
        main(
            ["ia1.420thdelta.net:2303", "-f", "rich"],
            client_factory=client_factory,
        )
        == 0
    )
    captured = capsys.readouterr()
    out = captured.out
    assert "420th Delta Invade & Annex |" in out
    assert "New Players Welcome!" in out
    assert "Steam ID" in out
    assert "0 mods, 0 DLCs, 0 total" in out
    assert len([line for line in out.splitlines() if line.startswith("│")]) == 1
    assert "INFO     > Server requires no mods" in captured.err


def test_rich_output_uses_singular_counts(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One Mod and one Creator DLC use singular footer labels."""
    rules = rules_with_entries(
        [
            (450814997, False, "Community Base Addons v3.20.0"),
            (1681170, True, ""),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "rich"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert "1 mod, 1 DLC, 2 total" in out
    assert "Arma 3 Creator DLC: Western Sahara" in out


def test_rich_output_links_mods_and_dlcs(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rich masks Workshop and Creator DLC links behind their display names."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    assert (
        main(
            ["arma.thegamecracks.xyz:2303", "-f", "rich"],
            client_factory=client_factory,
        )
        == 0
    )
    out = capsys.readouterr().out
    dlc_link = re.search(
        r"\x1b\]8;[^;]*;https://store\.steampowered\.com/app/2647830\x1b\\"
        r"\x1b\[[0-9;]*mArma 3 Creator DLC: Expeditionary Forces\x1b\[0m"
        r"\x1b\]8;;\x1b\\ +│",
        out,
    )
    assert dlc_link is not None
    mod_link = re.search(
        r"\x1b\]8;[^;]*;https://steamcommunity\.com/sharedfiles/"
        r"filedetails/\?id=2794721649\x1b\\"
        r"\x1b\[[0-9;]*mAdvanced Vault System\x1b\[0m"
        r"\x1b\]8;;\x1b\\ +│",
        out,
    )
    assert mod_link is not None


def test_rich_output_does_not_link_undefined_steam_ids(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rich renders zero Workshop IDs without a broken Steam link."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    rules = rules_with_entries(
        [
            (0, False, "Unpublished Mod"),
            (450814997, False, "Community Base Addons v3.20.0"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "rich"], client_factory=factory) == 0
    out = capsys.readouterr().out
    plain = re.sub(r"\x1b\][^\x1b]*\x1b\\|\x1b\[[0-9;]*m", "", out)
    assert re.search(r"│\s+1 │\s+0 │ Mod\s+│ Unpublished Mod\s+│", plain)
    assert "sharedfiles/filedetails/?id=0" not in out
    assert not re.search(
        r"\x1b\]8;[^;]*;[^\x1b]*\x1b\\\x1b\[[0-9;]*mUnpublished Mod",
        out,
    )
    mod_link = re.search(
        r"\x1b\]8;[^;]*;https://steamcommunity\.com/sharedfiles/"
        r"filedetails/\?id=450814997\x1b\\"
        r"\x1b\[[0-9;]*mCommunity Base Addons v3\.20\.0\x1b\[0m"
        r"\x1b\]8;;\x1b\\ +│",
        out,
    )
    assert mod_link is not None


def test_rich_info_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """A server info failure while requesting rich output logs and exits 1."""

    def factory(_host: str, _port: int) -> StubA2S:
        return _FailingInfoClient("arma")

    assert (
        main(
            ["arma.thegamecracks.xyz:2303", "-f", "rich"],
            client_factory=factory,
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "ERROR    > Failed to query arma.thegamecracks.xyz:2303: "
        "ValueError: malformed info" in captured.err
    )


@pytest.mark.parametrize(
    "expected_line",
    [
        "1042220    (DLC) Arma 3 Creator DLC: Global Mobilization - Cold War Germany",
        "1227700    (DLC) Arma 3 Creator DLC: S.O.G. Prairie Fire",
        "1294440    (DLC) Arma 3 Creator DLC: CSLA Iron Curtain",
        "1681170    (DLC) Arma 3 Creator DLC: Western Sahara",
        "1175380    (DLC) Arma 3 Creator DLC: Spearhead 1944",
        "2647760    (DLC) Arma 3 Creator DLC: Reaction Forces",
        "2647830    (DLC) Arma 3 Creator DLC: Expeditionary Forces",
        "9999999    (DLC) unknown dlc",
    ],
)
def test_creator_dlc_names(
    expected_line: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Known Creator DLC IDs resolve to their names and others to unknown dlc."""
    steam_id = int(expected_line.split(maxsplit=1)[0])
    rules = rules_with_dlc_id("arma", steam_id)

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 0
    assert expected_line in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize(
    "argv",
    [
        [],
        [""],
        ["[]"],
        ["[::1]abc"],
        ["[::1]:"],
        ["[not-ipv6]:2303"],
        ["[127.0.0.1]:2303"],
        ["example.com:"],
        ["example.com:0"],
        ["example.com:65536"],
        ["example.com:abc"],
        [":2303"],
        ["example.com:2303:4"],
        ["example.com:2303", "-f", "bogus"],
        ["example.com:2303", "--timeout", "0"],
        ["example.com:2303", "--timeout", "-1"],
        ["example.com:2303", "--timeout", "nan"],
        ["example.com:2303", "--timeout", "inf"],
        ["example.com:2303", "--timeout", "abc"],
    ],
)
def test_usage_errors_exit_2(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Invalid arguments produce usage errors on stderr with exit code 2."""
    with pytest.raises(SystemExit) as exc_info:
        main(argv, client_factory=client_factory)

    assert exc_info.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage:" in captured.err


def test_bracket_ipv6_address_is_passed_to_factory(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Bracketed IPv6 addresses are unwrapped before calling the client factory."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    assert main(["[::1]:2303"], client_factory=factory) == 0
    assert seen == [("::1", 2303)]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > Querying [::1]:2303" in captured.err


@pytest.mark.parametrize(
    ("value", "expected_host", "display_address"),
    [
        ("127.0.0.1", "127.0.0.1", "127.0.0.1:2303"),
        ("::1", "::1", "[::1]:2303"),
        ("[::1]", "::1", "[::1]:2303"),
        ("example.com", "example.com", "example.com:2303"),
    ],
)
def test_host_only_address_defaults_to_2303(
    value: str,
    expected_host: str,
    display_address: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Host-only addresses default to query port 2303 and log the assumption."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver()
    assert main([value], client_factory=factory, resolver=resolver) == 0
    assert seen == [(expected_host, 2303)]

    if expected_host == "example.com":
        assert resolver.calls == [("_arma3._udp.example.com", "SRV", 3.0)]
    else:
        assert resolver.calls == []

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > No port specified, assuming port 2303" in captured.err
    assert f"INFO     > Querying {display_address}" in captured.err


def test_ip_literal_skips_srv_lookup_with_debug_log(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """IP literals do not trigger SRV lookups and log why they were skipped."""
    resolver = _FakeResolver()

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("ia1")

    assert main(["-v", "127.0.0.1"], client_factory=factory, resolver=resolver) == 0
    assert resolver.calls == []
    err = capsys.readouterr().err
    assert "DEBUG    > Skipping SRV lookup for IP address 127.0.0.1" in err
    assert "INFO     > No port specified, assuming port 2303" in err


def test_explicit_port_skips_srv_lookup(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An explicit query port bypasses SRV resolution even for domain names."""
    resolver = _FakeResolver(
        [_FakeSrvRecord(priority=0, weight=0, port=2305, target="other.example.")],
    )
    assert (
        main(
            ["arma.thegamecracks.xyz:2303"],
            client_factory=client_factory,
            resolver=resolver,
        )
        == 0
    )
    assert resolver.calls == []
    err = capsys.readouterr().err
    assert "INFO     > Querying arma.thegamecracks.xyz:2303" in err
    assert "No port specified" not in err


def test_srv_record_resolves_query_port(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """SRV records resolve the target host and add one to the game port."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver(
        [_FakeSrvRecord(priority=10, weight=20, port=2304, target="game.example.net.")],
    )
    assert main(["example.com", "-v"], client_factory=factory, resolver=resolver) == 0
    assert seen == [("game.example.net", 2305)]
    assert resolver.calls == [("_arma3._udp.example.com", "SRV", 3.0)]
    captured = capsys.readouterr()
    assert captured.out == ""
    err = captured.err
    assert "DEBUG    > Resolving SRV record for _arma3._udp.example.com" in err
    assert "INFO     > Resolved SRV record, using query port 2305" in err
    assert "DEBUG    > Selected SRV target game.example.net:2305 (priority 10, weight 20)" in err
    assert "INFO     > Querying example.com:2305" in err
    assert "DEBUG    > Opening A2S query to game.example.net:2305 with timeout 3.0 seconds" in err
    assert "No port specified" not in err


@pytest.mark.parametrize(
    "result",
    [NXDOMAIN(), NoAnswer(), []],
    ids=["nxdomain", "no-answer", "empty"],
)
def test_missing_srv_record_falls_back_to_2303(
    result: list[_FakeSrvRecord] | Exception,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Missing or empty SRV answers fall back to the default query port."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver(result)
    assert main(["example.com"], client_factory=factory, resolver=resolver) == 0
    assert seen == [("example.com", 2303)]
    assert resolver.calls == [("_arma3._udp.example.com", "SRV", 3.0)]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > No port specified, assuming port 2303" in captured.err
    assert "INFO     > Querying example.com:2303" in captured.err


def test_srv_record_selection_uses_priority_and_weight(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The lowest priority wins, and ties prefer the highest weight."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver(
        [
            _FakeSrvRecord(priority=10, weight=50, port=2302, target="low.example."),
            _FakeSrvRecord(priority=5, weight=10, port=2310, target="light.example."),
            _FakeSrvRecord(priority=5, weight=20, port=2311, target="heavy.example."),
        ],
    )
    assert main(["example.com"], client_factory=factory, resolver=resolver) == 0
    assert seen == [("heavy.example", 2312)]
    assert capsys.readouterr().out == ""


def test_srv_record_selection_preserves_answer_order_on_tie(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Fully tied SRV records keep their original DNS answer order."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver(
        [
            _FakeSrvRecord(priority=0, weight=0, port=2302, target="first.example."),
            _FakeSrvRecord(priority=0, weight=0, port=2303, target="second.example."),
        ],
    )
    assert main(["example.com"], client_factory=factory, resolver=resolver) == 0
    assert seen == [("first.example", 2303)]
    assert capsys.readouterr().out == ""


def test_unusable_srv_records_are_filtered_when_valid_record_exists(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Zero and overflowing SRV ports are ignored if another record is usable."""
    seen: list[tuple[str, int]] = []

    def factory(host: str, port: int) -> StubA2S:
        seen.append((host, port))

        return StubA2S("ia1")

    resolver = _FakeResolver(
        [
            _FakeSrvRecord(priority=0, weight=0, port=0, target="zero.example."),
            _FakeSrvRecord(priority=0, weight=0, port=65535, target="overflow.example."),
            _FakeSrvRecord(priority=0, weight=0, port=2302, target="valid.example."),
        ],
    )
    assert main(["example.com"], client_factory=factory, resolver=resolver) == 0
    assert seen == [("valid.example", 2303)]
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("record", "expected_message"),
    [
        (
            _FakeSrvRecord(priority=0, weight=0, port=0, target="unavailable.example."),
            "SRV record indicates service is unavailable",
        ),
        (
            _FakeSrvRecord(priority=0, weight=0, port=65535, target="overflow.example."),
            "SRV record returned invalid port 65535",
        ),
    ],
    ids=["port-zero", "port-overflow"],
)
def test_unusable_srv_record_exits_1(
    record: _FakeSrvRecord,
    expected_message: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A service-unavailable or overflowing SRV port fails cleanly."""
    called = False

    def factory(_host: str, _port: int) -> StubA2S:
        nonlocal called
        called = True

        return StubA2S("ia1")

    resolver = _FakeResolver([record])
    assert main(["example.com"], client_factory=factory, resolver=resolver) == 1
    assert not called
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        f"ERROR    > Failed to resolve SRV record for example.com: {expected_message}"
        in captured.err
    )
    assert "INFO     > Querying" not in captured.err


def test_srv_resolution_failure_exits_1(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Transient DNS failures log the resolution error and exit 1."""
    resolver = _FakeResolver(TimeoutError("DNS timeout"))
    assert (
        main(
            ["example.com", "-v"],
            client_factory=client_factory,
            resolver=resolver,
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "ERROR    > Failed to resolve SRV record for example.com: "
        "TimeoutError: DNS timeout" in captured.err
    )
    assert "DEBUG    > SRV resolution failure details" in captured.err
    assert "INFO     > Querying" not in captured.err


def test_help_lists_subcommands_and_legacy_alias(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Top-level help documents query and the legacy top-level alias."""
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])

    assert exc_info.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "query" in out
    assert "legacy HOST[:PORT] form is accepted as an alias for query" in out


def test_help_documents_defaults(capsys: pytest.CaptureFixture[str]) -> None:
    """Query help documents the address form, default format, and timeout."""
    with pytest.raises(SystemExit) as exc_info:
        main(["query", "--help"])

    assert exc_info.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "HOST[:PORT]" in out
    assert "lookup SRV record" in out
    assert "2303" in out
    assert "default: rich on a TTY, plain otherwise" in out
    assert "default: 3.0" in out


def test_double_dash_still_uses_legacy_query_alias(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An option terminator does not prevent legacy query parsing."""
    assert main(["--", "arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    assert capsys.readouterr().out == EXPECTED_ARMA_OUTPUT


def test_query_subcommand_matches_legacy_invocation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The explicit query subcommand and legacy form produce the same output."""
    assert main(["query", "arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    query_output = capsys.readouterr()
    assert main(["arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    legacy_output = capsys.readouterr()
    assert query_output.out == legacy_output.out == EXPECTED_ARMA_OUTPUT


def test_options_can_precede_query_subcommand(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Shared options are accepted before an explicit subcommand."""
    assert (
        main(
            ["-f", "plain", "--timeout", "5", "query", "arma.thegamecracks.xyz:2303"],
            client_factory=client_factory,
        )
        == 0
    )
    assert capsys.readouterr().out == EXPECTED_ARMA_OUTPUT


def test_a3ulml_output_matches_complete_preset(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The .a3ulml formatter emits a complete pretty-printed 4-space preset."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (450814997, False, "Community Base Addons v3.20.0"),
            (1867660876, False, "Pylon Manager V5"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    captured = capsys.readouterr()
    expected = (
        "{\n"
        '    "mods": [\n'
        "        {\n"
        '            "enabled": true,\n'
        '            "name": "Community Base Addons v3.20.0",\n'
        '            "path": "450814997"\n'
        "        },\n"
        "        {\n"
        '            "enabled": true,\n'
        '            "name": "Pylon Manager V5",\n'
        '            "path": "1867660876"\n'
        "        }\n"
        "    ]\n"
        "}\n"
    )
    assert captured.out == expected
    assert "\x1b" not in captured.out
    assert "INFO     > Server requires 2 mod entries" in captured.err


def test_a3ulml_output_preserves_unicode_and_escapes_quotes(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mod names keep raw unicode while JSON metacharacters stay escaped."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries([(450814997, False, 'Café "Mod"')])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        "{\n"
        '    "mods": [\n'
        "        {\n"
        '            "enabled": true,\n'
        '            "name": "Café \\"Mod\\"",\n'
        '            "path": "450814997"\n'
        "        }\n"
        "    ]\n"
        "}\n"
    )


def test_a3ulml_sorts_mods_case_insensitively_by_raw_name(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mods sort by casefolded raw names while equal keys keep server order."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (10, False, "beta"),
            (11, False, "Alpha"),
            (12, False, "@zulu"),
            (13, False, "alpha"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    data = json.loads(capsys.readouterr().out)
    assert [mod["name"] for mod in data["mods"]] == ["@zulu", "Alpha", "alpha", "beta"]
    assert [mod["path"] for mod in data["mods"]] == ["12", "11", "13", "10"]


def test_a3ulml_serialization_shape(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The JSON object, mod keys, and value types match the .a3ulml schema."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries([(450814997, False, "Community Base Addons v3.20.0")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert list(data) == ["mods"]
    assert len(data["mods"]) == 1
    mod = data["mods"][0]
    assert list(mod) == ["enabled", "name", "path"]
    assert mod["enabled"] is True
    assert isinstance(mod["name"], str)
    assert isinstance(mod["path"], str)
    assert mod["path"] == "450814997"
    assert out.endswith("}\n")
    assert not out.endswith("}\n\n")


def test_a3ulml_output_for_empty_server(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty server emits a pretty-printed preset with an empty mods array."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert (
        main(
            ["ia1.420thdelta.net:2303", "-f", "a3ulml"],
            client_factory=client_factory,
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == '{\n    "mods": []\n}\n'
    assert "INFO     > Server requires no mods" in captured.err


def test_a3ulml_omits_dlcs_and_logs_each(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Creator DLCs are omitted from the preset and logged in server order."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (1681170, True, ""),
            (450814997, False, "Community Base Addons v3.20.0"),
            (9999999, True, ""),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert [mod["path"] for mod in data["mods"]] == ["450814997"]
    omitted = [
        line for line in captured.err.splitlines() if line.startswith("INFO     > Omitted DLC")
    ]
    assert omitted == [
        "INFO     > Omitted DLC 1681170 (Arma 3 Creator DLC: Western Sahara)",
        "INFO     > Omitted DLC 9999999 (unknown dlc)",
    ]


def test_a3ulml_omits_mods_with_undefined_steam_ids_in_order(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Zero-ID Mods are omitted and warned once in server order alongside DLCs."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (1681170, True, ""),
            (0, False, "Unpublished Mod"),
            (450814997, False, "Community Base Addons v3.20.0"),
            (0, True, ""),
            (0, False, "Unpublished Mod"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert [mod["path"] for mod in data["mods"]] == ["450814997"]
    assert "0" not in [mod["path"] for mod in data["mods"]]
    omitted = [
        line for line in captured.err.splitlines() if line.startswith("INFO     > Omitted DLC")
    ]
    assert omitted == [
        "INFO     > Omitted DLC 1681170 (Arma 3 Creator DLC: Western Sahara)",
        "INFO     > Omitted DLC 0 (unknown dlc)",
    ]
    warnings = [line for line in captured.err.splitlines() if line.startswith("WARNING  > ")]
    assert warnings == [
        "WARNING  > Mod 'Unpublished Mod' has an undefined Steam ID (0) and was omitted",
        "WARNING  > Creator DLC has an undefined Steam ID (0)",
        "WARNING  > Mod 'Unpublished Mod' has an undefined Steam ID (0) and was omitted",
    ]


def test_a3ulml_omission_distinguishes_mods_with_same_name(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Omitted zero-ID Mods are tracked by entry identity, not display name."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (450814997, False, "Shared Mod Name"),
            (0, False, "Shared Mod Name"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["mods"] == [
        {"enabled": True, "name": "Shared Mod Name", "path": "450814997"},
    ]
    warnings = [line for line in captured.err.splitlines() if line.startswith("WARNING  > ")]
    assert warnings == [
        "WARNING  > Mod 'Shared Mod Name' has an undefined Steam ID (0) and was omitted",
    ]


def test_a3ulml_warns_before_output_for_omitted_mods(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A zero-ID Mod emits one warning before .a3ulml writes stdout."""
    events: list[str] = []
    monkeypatch.setattr(sys, "stdout", _RecordingStream("stdout", events))
    monkeypatch.setattr(sys, "stderr", _RecordingStream("stderr", events))
    rules = rules_with_entries([(0, False, "Unpublished Mod")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    assert events.index("stdout.write") < events.index("stdout.flush")
    assert "stderr.omitted" not in events
    assert events.index("stderr.warning") < events.index("stdout.write")


def test_a3ulml_flushes_before_logging_omitted_dlcs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """.a3ulml is written and flushed to stdout before omitted DLCs are logged."""
    events: list[str] = []
    monkeypatch.setattr(sys, "stdout", _RecordingStream("stdout", events))
    monkeypatch.setattr(sys, "stderr", _RecordingStream("stderr", events))
    rules = rules_with_entries([(1681170, True, "")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    assert events.index("stdout.write") < events.index("stdout.flush")
    assert events.index("stdout.flush") < events.index("stderr.omitted")


def test_a3ulml_output_highlights_on_tty(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TTY .a3ulml output is rendered with rich Syntax highlighting."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    rules = rules_with_entries([(450814997, False, "Community Base Addons v3.20.0")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert "\x1b[" in out
    plain = re.sub(r"\x1b\[[0-9;]*m", "", out)
    assert '"enabled": true' in plain
    assert '"name": "Community Base Addons v3.20.0"' in plain
    assert '"path": "450814997"' in plain


def test_a3ulml_does_not_query_server_info(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """.a3ulml output only queries rules, so an info failure does not fail the CLI."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)

    def factory(_host: str, _port: int) -> StubA2S:
        return _FailingInfoClient("arma")

    assert main(["arma.thegamecracks.xyz:2303", "-f", "a3ulml"], client_factory=factory) == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data["mods"]) == 26


def test_html_output_matches_complete_preset(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The HTML formatter emits a complete importable preset for the mods."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (450814997, False, "Community Base Addons v3.20.0"),
            (1867660876, False, "Pylon Manager V5"),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    captured = capsys.readouterr()
    expected = (
        EXPECTED_HTML_PREFIX
        + _expected_html_row("Community Base Addons v3.20.0", 450814997)
        + _expected_html_row("Pylon Manager V5", 1867660876)
        + EXPECTED_HTML_SUFFIX
    )
    assert captured.out == expected
    assert ET.fromstring(captured.out).tag == "html"  # noqa: S314
    assert "\x1b" not in captured.out
    assert "\x1b]" not in captured.out
    assert '<div class="dlc-list">' not in captured.out
    assert "INFO     > Server requires 2 mod entries" in captured.err


def test_html_output_escapes_mod_names(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTML mod names escape XML metacharacters while preserving quotes."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries([(123, False, 'Mod & <Friends> "1"')])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert _expected_html_row('Mod &amp; &lt;Friends&gt; "1"', 123) in out
    assert "Mod & <Friends>" not in out


def test_html_output_renders_undefined_workshop_ids_as_local_mods(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Zero-ID Mods use the Launcher's local entry markup in server order."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (0, False, "Unpublished Mod"),
            (450814997, False, "Community Base Addons v3.20.0"),
            (0, True, ""),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        EXPECTED_HTML_PREFIX
        + _expected_html_local_row("Unpublished Mod")
        + _expected_html_row("Community Base Addons v3.20.0", 450814997)
        + EXPECTED_HTML_SUFFIX
    )
    assert ET.fromstring(captured.out).tag == "html"  # noqa: S314
    assert "sharedfiles/filedetails/?id=0" not in captured.out
    warnings = [line for line in captured.err.splitlines() if line.startswith("WARNING  > ")]
    assert warnings == [
        "WARNING  > Mod 'Unpublished Mod' has an undefined Steam ID (0)",
        "WARNING  > Creator DLC has an undefined Steam ID (0)",
    ]
    assert "INFO     > Omitted DLC 0 (unknown dlc)" in captured.err


def test_html_output_escapes_local_mod_names(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Local Mod names escape XML text and attribute metacharacters separately."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries([(0, False, 'Mod & <Friends> "1"')])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert (
        _expected_html_local_row(
            'Mod &amp; &lt;Friends&gt; "1"',
            "Mod &amp; &lt;Friends&gt; &quot;1&quot;",
        )
        in out
    )
    assert ET.fromstring(out).tag == "html"  # noqa: S314


def test_html_output_for_empty_server(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty server still emits the full preset skeleton with an empty table."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert (
        main(
            ["ia1.420thdelta.net:2303", "-f", "html"],
            client_factory=client_factory,
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == EXPECTED_HTML_PREFIX + EXPECTED_HTML_SUFFIX
    assert '<div class="dlc-list">' not in captured.out
    assert "INFO     > Server requires no mods" in captured.err


def test_html_output_omits_dlcs_and_logs_each(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Creator DLCs are omitted from HTML and logged in server order."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    rules = rules_with_entries(
        [
            (1681170, True, ""),
            (450814997, False, "Community Base Addons v3.20.0"),
            (9999999, True, ""),
        ],
    )

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    captured = capsys.readouterr()
    assert captured.out == (
        EXPECTED_HTML_PREFIX
        + _expected_html_row("Community Base Addons v3.20.0", 450814997)
        + EXPECTED_HTML_SUFFIX
    )
    omitted = [
        line for line in captured.err.splitlines() if line.startswith("INFO     > Omitted DLC")
    ]
    assert omitted == [
        "INFO     > Omitted DLC 1681170 (Arma 3 Creator DLC: Western Sahara)",
        "INFO     > Omitted DLC 9999999 (unknown dlc)",
    ]


def test_html_flushes_before_logging_omitted_dlcs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTML is written and flushed to stdout before omitted DLCs are logged."""
    events: list[str] = []
    monkeypatch.setattr(sys, "stdout", _RecordingStream("stdout", events))
    monkeypatch.setattr(sys, "stderr", _RecordingStream("stderr", events))
    rules = rules_with_entries([(1681170, True, "")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    assert events.index("stdout.write") < events.index("stdout.flush")
    assert events.index("stdout.flush") < events.index("stderr.omitted")


def test_html_output_highlights_on_tty(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TTY HTML output is rendered with rich Syntax highlighting."""
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    rules = rules_with_entries([(450814997, False, "Community Base Addons v3.20.0")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert "\x1b[" in out
    plain = re.sub(r"\x1b\[[0-9;]*m", "", out)
    assert "Community Base Addons v3.20.0" in plain
    assert '<div class="mod-list">' in plain


def test_html_does_not_query_server_info(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HTML output only queries rules, so an info failure does not fail the CLI."""
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)

    def factory(_host: str, _port: int) -> StubA2S:
        return _FailingInfoClient("arma")

    assert main(["arma.thegamecracks.xyz:2303", "-f", "html"], client_factory=factory) == 0
    out = capsys.readouterr().out
    assert out.startswith('<?xml version="1.0" encoding="utf-8"?>')
    assert out.endswith("</html>\n")


def test_factory_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """A factory/network failure logs to stderr and exits 1 without stdout."""

    def factory(_host: str, _port: int) -> StubA2S:
        raise OSError("network unreachable")  # noqa: TRY003

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "ERROR    > Failed to query arma.thegamecracks.xyz:2303: "
        "OSError: network unreachable" in captured.err
    )
    assert "Traceback" not in captured.err


def test_rules_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """A rules request failure logs to stderr and exits 1 without stdout."""

    def factory(_host: str, _port: int) -> StubA2S:
        return _FailingClient("arma")

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "ERROR    > Failed to query arma.thegamecracks.xyz:2303: "
        "ValueError: malformed rules" in captured.err
    )


def test_parse_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """Rules that cannot be parsed log to stderr and exit 1 without stdout."""
    invalid_rules = ClientEventRules(rules={b"\x01\x01": b""})

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=invalid_rules)

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERROR    > Failed to query arma.thegamecracks.xyz:2303:" in captured.err


def test_timeout_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """A query exceeding --timeout logs to stderr and exits 1."""

    def factory(_host: str, _port: int) -> StubA2S:
        return _SlowClient("arma")

    assert (
        main(
            ["arma.thegamecracks.xyz:2303", "--timeout", "0.001"],
            client_factory=factory,
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERROR    > Failed to query arma.thegamecracks.xyz:2303:" in captured.err
    assert "TimeoutError" in captured.err


def test_logging_colors_level_and_highlights_message(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Terminal logging colors the level and highlights messages without markup parsing."""
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setattr(sys.stderr, "isatty", lambda: True)
    rules = rules_with_entries([(0, False, "[bold] Mod")])

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    assert main(["arma.thegamecracks.xyz:2303", "-f", "plain"], client_factory=factory) == 0
    err = capsys.readouterr().err
    warning_line = next(line for line in err.splitlines() if "WARNING" in line)
    level, separator, message = warning_line.partition(" > ")
    assert separator == " > "
    assert re.fullmatch(r"\x1b\[[0-9;]*mWARNING \x1b\[0m", level)
    assert "\x1b[32m" in message
    plain = re.sub(r"\x1b\[[0-9;]*m", "", err)
    assert "WARNING  > Mod '[bold] Mod' has an undefined Steam ID (0)" in plain


def test_verbose_logs_debug_details(capsys: pytest.CaptureFixture[str]) -> None:
    """Verbose mode enables DEBUG logging, including failure tracebacks."""

    def factory(_host: str, _port: int) -> StubA2S:
        raise OSError("network unreachable")  # noqa: TRY003

    assert main(["arma.thegamecracks.xyz:2303", "-v"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "DEBUG    > Opening A2S query to arma.thegamecracks.xyz:2303 "
        "with timeout 3.0 seconds" in captured.err
    )
    assert "DEBUG    > Query failure details" in captured.err
    assert "Traceback (most recent call last)" in captured.err


@pytest.mark.parametrize(
    ("flags", "external_debug_line"),
    [(["-v"], None), (["-vv"], "DEBUG    > third-party details")],
    ids=["package-only", "global"],
)
def test_verbose_scopes_debug_logging(
    flags: list[str],
    external_debug_line: str | None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """-v enables DEBUG only for this package; -vv enables it globally."""

    def factory(_host: str, _port: int) -> StubA2S:
        logging.getLogger("third_party").debug("third-party details")
        return StubA2S("ia1")

    assert main([*flags, "127.0.0.1"], client_factory=factory) == 0
    err = capsys.readouterr().err
    assert "DEBUG    > Skipping SRV lookup for IP address 127.0.0.1" in err
    if external_debug_line is None:
        assert "third-party details" not in err
    else:
        assert external_debug_line in err
