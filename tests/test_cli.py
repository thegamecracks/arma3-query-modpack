"""CLI-seam tests for arma3-query-modpack."""

import asyncio

import pytest
from little_a2s import ClientEventRules

from arma3_query_modpack.cli import main
from tests.fixtures.a2s_stubs import StubA2S, client_factory, rules_with_dlc_id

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


class _FailingClient(StubA2S):
    async def rules(self) -> ClientEventRules:
        raise ValueError("malformed rules")  # noqa: TRY003


class _SlowClient(StubA2S):
    async def rules(self) -> ClientEventRules:
        await asyncio.sleep(1)
        return await super().rules()


def test_plain_output_for_arma_fixture(capsys: pytest.CaptureFixture[str]) -> None:
    """The plain formatter prints every entry in server order without a header."""
    assert main(["arma.thegamecracks.xyz:2303"], client_factory=client_factory) == 0
    captured = capsys.readouterr()
    assert captured.out == EXPECTED_ARMA_OUTPUT
    assert "INFO: Querying arma.thegamecracks.xyz:2303" in captured.err
    assert "INFO: Server requires 29 mod entries" in captured.err
    assert "No port specified" not in captured.err
    assert "DEBUG:" not in captured.err


def test_plain_output_preserves_raw_mod_names(capsys: pytest.CaptureFixture[str]) -> None:
    """Mod names are emitted verbatim, including leading @ characters."""
    assert main(["wh.thegamecracks.xyz:2307"], client_factory=client_factory) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 56
    assert "3494251315 @Alex Mini Mod_Signed" in lines
    assert "648172507  @GOS Al Rayak" in lines


def test_empty_server_emits_no_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    """A server with no mods logs an INFO message and writes nothing to stdout."""
    assert main(["ia1.420thdelta.net:2303"], client_factory=client_factory) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO: Server requires no mods" in captured.err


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
    assert "INFO: Querying [::1]:2303" in captured.err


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

    assert main([value], client_factory=factory) == 0
    assert seen == [(expected_host, 2303)]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO: No port specified; assuming port 2303" in captured.err
    assert f"INFO: Querying {display_address}" in captured.err


def test_help_documents_defaults(capsys: pytest.CaptureFixture[str]) -> None:
    """Help output documents the address form, default format, and timeout."""
    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert "HOST[:PORT]" in out
    assert "default port for host-only addresses:" in out
    assert "2303" in out
    assert "default: plain" in out
    assert "default: 3.0" in out


@pytest.mark.parametrize("fmt", ["rich", "html", "a3ulml"])
def test_unimplemented_format_fails(
    fmt: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Formats scheduled for later issues fail cleanly with exit code 1."""
    assert (
        main(
            ["arma.thegamecracks.xyz:2303", "-f", fmt],
            client_factory=client_factory,
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert f"ERROR: Output format '{fmt}' is not implemented yet" in captured.err


def test_factory_failure_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    """A factory/network failure logs to stderr and exits 1 without stdout."""

    def factory(_host: str, _port: int) -> StubA2S:
        raise OSError("network unreachable")  # noqa: TRY003

    assert main(["arma.thegamecracks.xyz:2303"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "ERROR: Failed to query arma.thegamecracks.xyz:2303: "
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
        "ERROR: Failed to query arma.thegamecracks.xyz:2303: "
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
    assert "ERROR: Failed to query arma.thegamecracks.xyz:2303:" in captured.err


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
    assert "ERROR: Failed to query arma.thegamecracks.xyz:2303:" in captured.err
    assert "TimeoutError" in captured.err


def test_verbose_logs_debug_details(capsys: pytest.CaptureFixture[str]) -> None:
    """Verbose mode enables DEBUG logging, including failure tracebacks."""

    def factory(_host: str, _port: int) -> StubA2S:
        raise OSError("network unreachable")  # noqa: TRY003

    assert main(["arma.thegamecracks.xyz:2303", "-v"], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert (
        "DEBUG: Opening A2S query to arma.thegamecracks.xyz:2303 "
        "with timeout 3.0 seconds" in captured.err
    )
    assert "DEBUG: Query failure details" in captured.err
    assert "Traceback (most recent call last)" in captured.err
