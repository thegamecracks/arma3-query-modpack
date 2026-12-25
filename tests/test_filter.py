"""CLI-seam tests for filtering local Mod libraries."""

from __future__ import annotations

import json
import os
import platform
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path

import pytest

from arma3_query_modpack.cli import main
from tests.fixtures.a2s_stubs import StubA2S, rules_with_signatures

_ADDRESS = "arma.thegamecracks.xyz:2303"


def _write(path: Path, content: str | bytes = b"") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_bytes(content)


def _write_files(root: Path, files: Mapping[str, str | bytes]) -> None:
    for relative, content in files.items():
        _write(root / relative, content)


def _signature_content(authority: str) -> bytes:
    return authority.encode() + b"\x00" + b"signature-data"


def _factory(signatures: list[str]) -> Callable[[str, int], StubA2S]:
    rules = rules_with_signatures(signatures)

    def factory(_host: str, _port: int) -> StubA2S:
        return StubA2S("arma", rules=rules)

    return factory


def _allowed_signature() -> dict[str, bytes]:
    return {
        "addons/test.pbo": b"",
        "addons/test.pbo.ServerKey.bisign": _signature_content("ServerKey"),
    }


def test_filter_plain_reports_summary_exclusions_and_debug_details(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Plain filter output prints only sorted allowed entries and logs diagnostics."""
    workshop = tmp_path / "workshop"
    _write(workshop / "stray-file.txt", b"")
    _write_files(
        workshop / "200",
        {
            "meta.cpp": 'name = "Beta";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "301",
        {
            "meta.cpp": 'name = "Alpha";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "300",
        {
            "meta.cpp": 'name = "alpha";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "400",
        {
            "meta.cpp": 'name = "Delta";\n',
            "addons/b.pbo": b"",
            "addons/b.pbo.Bad.bisign": _signature_content("Bad"),
        },
    )
    _write_files(
        workshop / "500",
        {
            "meta.cpp": 'name = "Charlie";\n',
            "addons/c.pbo": b"",
        },
    )
    _write_files(
        workshop / "600",
        {
            "meta.cpp": 'name = "Echo";\n',
            "addons/d.pbo": b"",
            "addons/d.pbo.ServerKey.bisign": _signature_content("ServerKey"),
            "addons/e.pbo": b"",
        },
    )
    _write(workshop / "700" / "meta.cpp", 'name = "No Content";\n')
    _write_files(
        workshop / "800",
        {
            "meta.cpp": 'name = "No Addon Files";\n',
            "addons/readme.txt": b"",
        },
    )
    (workshop / "unnamed-dir").mkdir(parents=True)

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        f"{300:<10} alpha",
        f"{301:<10} Alpha",
        f"{200:<10} Beta",
    ]
    assert "INFO     > Allowed 3, excluded 2, unverifiable 1" in captured.err
    assert "WARNING  > Mod 'Charlie' has Addon files but no Signature files" in captured.err
    assert "Skipping" in captured.err
    assert "no top-level addons directory" in captured.err
    assert str(workshop / "800") in captured.err
    assert "Excluded Mod 400 (Delta)" in captured.err
    assert "disallowed Key name 'Bad'" in captured.err
    assert "Excluded Mod 500 (Charlie)" in captured.err
    assert "Excluded Mod 600 (Echo)" in captured.err
    assert "Addon file 'e.pbo' has no matching Signature file" in captured.err


def test_filter_uses_case_insensitive_pairings_and_ignores_orphans(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Case-insensitive pairings are checked and orphan Signature files are ignored."""
    workshop = tmp_path / "workshop"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Case Insensitive";\n',
            "Addons/main.PBO": b"",
            "Addons/main.pbo.serverkey.BISIGN": _signature_content("ServerKey"),
            "Addons/stray.bisign": _signature_content("Other"),
        },
    )
    _write_files(
        workshop / "101",
        {
            "meta.cpp": 'name = "Empty Embedded Orphan";\n',
            "addons/a.pbo": b"",
            "addons/a.pbo.ServerKey.bisign": _signature_content("ServerKey"),
            "addons/stray.bisign": b"",
        },
    )
    _write_files(
        workshop / "102",
        {
            "meta.cpp": 'name = "Empty Key Name";\n',
            "addons/emptykey.pbo": b"",
            "addons/emptykey.pbo.bisign": b"",
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        f"{100:<10} Case Insensitive",
        f"{101:<10} Empty Embedded Orphan",
    ]
    assert "Excluded Mod 102 (Empty Key Name)" in captured.err
    assert "Addon file 'emptykey.pbo' has no matching Signature file" in captured.err
    assert "disallowed Key name 'Other'" not in captured.err
    assert "no readable Key name" not in captured.err


def test_filter_skips_unreadable_addons_directories(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unreadable addons directories are skipped, not fatal."""
    workshop = tmp_path / "workshop"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Unreadable Addon Files";\n',
            "addons/a.pbo": b"",
        },
    )
    locked_addons = workshop / "100" / "addons"
    original_iterdir = Path.iterdir

    def failing_iterdir(path: Path) -> Iterator[Path]:
        if path == locked_addons:
            raise PermissionError(path)
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", failing_iterdir)
    assert (
        main(
            ["filter", _ADDRESS, str(workshop), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > Allowed 0, excluded 0, unverifiable 0" in captured.err
    assert "Failed to read directory" in captured.err


def test_filter_reads_authority_from_signature_content_and_logs_filename_mismatch(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Signature authority comes from file contents, with filename mismatches debug-logged."""
    workshop = tmp_path / "workshop"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Content Allowed";\n',
            "addons/a.pbo": b"",
            "addons/a.pbo.WrongName.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        workshop / "101",
        {
            "meta.cpp": 'name = "Filename Only Allowed";\n',
            "addons/b.pbo": b"",
            "addons/b.pbo.ServerKey.bisign": _signature_content("Other"),
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == f"{100:<10} Content Allowed\n"
    assert "Excluded Mod 101 (Filename Only Allowed)" in captured.err
    assert "disallowed Key name 'Other'" in captured.err
    assert "differs from filename Key name 'WrongName'" in captured.err
    assert "differs from filename Key name 'ServerKey'" in captured.err


def test_filter_excludes_signatures_without_readable_authority(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unreadable or empty Signature files produce exclusion reasons, not failures."""
    workshop = tmp_path / "workshop"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Unreadable Signature";\n',
            "addons/a.pbo": b"",
            "addons/a.pbo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        workshop / "101",
        {
            "meta.cpp": 'name = "Empty Signature";\n',
            "addons/b.pbo": b"",
            "addons/b.pbo.ServerKey.bisign": b"",
        },
    )
    locked_signature = workshop / "100" / "addons" / "a.pbo.ServerKey.bisign"
    original_read_bytes = Path.read_bytes

    def failing_read_bytes(path: Path) -> bytes:
        if path == locked_signature:
            raise PermissionError(path)
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", failing_read_bytes)
    assert (
        main(
            ["filter", _ADDRESS, str(workshop), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "INFO     > Allowed 0, excluded 2, unverifiable 0" in captured.err
    assert "Excluded Mod 100 (Unreadable Signature)" in captured.err
    assert "Excluded Mod 101 (Empty Signature)" in captured.err
    assert captured.err.count("no readable Key name") == 2


def test_filter_scans_workshop_mods_and_game_root_creator_dlcs(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each library is classified once and ignores children of the other kind."""
    workshop = tmp_path / "workshop"
    game_root = tmp_path / "Arma 3"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Meta Name";\n',
            "mod.cpp": 'name = "Mod Name";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "101",
        {
            "mod.cpp": 'name="Tolerant"; // trailing comment\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "102",
        _allowed_signature(),
    )
    _write_files(
        workshop / "103",
        {
            "meta.cpp": 'name = "";\n',
            "mod.cpp": 'name = "Empty Meta Fallback";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        workshop / "IgnoredCreatorDlc",
        {
            "mod.cpp": 'name = "Ignored Creator DLC";\nappId = 666;\n',
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        game_root / "EF",
        {
            "mod.cpp": (
                '//appId = 999;\nname = "Expeditionary";\nappId = 777; // trailing comment\n'
            ),
            "Addons/test.ebo": b"",
            "Addons/test.ebo.serverkey.BISIGN": _signature_content("ServerKey"),
        },
    )
    _write_files(
        game_root / "NoName",
        {
            "mod.cpp": "appId = 888;\n",
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        game_root / "Commented",
        {
            "mod.cpp": "//appId = 999;\n",
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write(
        game_root / "EmptyCreatorDlc" / "mod.cpp",
        "appId = 555;\n",
    )
    _write(game_root / "unrelated.txt", b"")
    _write(game_root / "Unrelated" / "readme.txt", b"")

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), str(game_root)],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        f"{102:<10} 102",
        f"{888:<10} (DLC) 888",
        f"{103:<10} Empty Meta Fallback",
        f"{777:<10} (DLC) Expeditionary",
        f"{100:<10} Meta Name",
        f"{101:<10} Tolerant",
    ]


def test_filter_empty_allowed_subset_exits_zero(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A valid query with no allowed entries succeeds without stdout."""
    workshop = tmp_path / "workshop"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Unsigned";\n',
            "addons/a.pbo": b"",
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(workshop)],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Allowed 0, excluded 0, unverifiable 1" in captured.err


def test_filter_deduplicates_across_libraries_and_ignores_repeated_paths(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The first entry for a kind and Steam ID wins across libraries."""
    first = tmp_path / "first"
    second = tmp_path / "second"
    game_root = tmp_path / "game_root"
    _write_files(
        first / "100",
        {
            "meta.cpp": 'name = "First Mod";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        first / "200",
        {
            "meta.cpp": 'name = "Only Mod";\n',
            "mod.cpp": "appId = 900;\n",
            **_allowed_signature(),
        },
    )
    _write_files(
        game_root / "CreatorDlc",
        {
            "mod.cpp": 'name = "Creator DLC";\nappId = 200;\n',
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        second / "100",
        {
            "meta.cpp": 'name = "Second Mod";\n',
            **_allowed_signature(),
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(first), str(first), str(second), str(game_root), "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out.splitlines() == [
        f"{200:<10} (DLC) Creator DLC",
        f"{100:<10} First Mod",
        f"{200:<10} Only Mod",
    ]
    assert "Ignoring repeated Mod library path" in captured.err
    assert "Ignoring duplicate Mod 100" in captured.err


def test_filter_rich_output_uses_allowed_subset(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rich output titles the server and captions only allowed entries."""
    monkeypatch.setenv("COLUMNS", "120")
    workshop = tmp_path / "workshop"
    game_root = tmp_path / "game_root"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Allowed Mod";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        game_root / "CreatorDlc",
        {
            "mod.cpp": 'name = "Allowed Creator DLC";\nappId = 777;\n',
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )
    _write_files(
        workshop / "200",
        {
            "meta.cpp": 'name = "Excluded Mod";\n',
            "addons/bad.pbo": b"",
            "addons/bad.pbo.Other.bisign": _signature_content("Other"),
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), str(game_root), "-f", "rich"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "Warriors Haven Framework Test" in captured.out
    assert "Allowed Mod" in captured.out
    assert "Allowed Creator DLC" in captured.out
    assert "Excluded Mod" not in captured.out
    assert "1 mod, 1 DLC, 2 total" in captured.out


@pytest.mark.parametrize("output_format", ["html", "a3ulml"])
def test_filter_presets_include_mods_and_omit_creator_dlcs(
    output_format: str,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Preset formats omit Creator DLCs while logging them like query mode."""
    workshop = tmp_path / "workshop"
    game_root = tmp_path / "game_root"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Allowed Mod";\n',
            **_allowed_signature(),
        },
    )
    _write_files(
        game_root / "CreatorDlc",
        {
            "mod.cpp": 'name = "Allowed Creator DLC";\nappId = 777;\n',
            "addons/test.ebo": b"",
            "addons/test.ebo.ServerKey.bisign": _signature_content("ServerKey"),
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, str(workshop), str(game_root), "-f", output_format],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "Allowed Mod" in captured.out
    assert "Allowed Creator DLC" not in captured.out
    assert "Omitted DLC 777 (Allowed Creator DLC)" in captured.err

    if output_format == "a3ulml":
        data = json.loads(captured.out)
        assert data["mods"] == [
            {"enabled": True, "name": "Allowed Mod", "path": "100"},
        ]
    else:
        assert "sharedfiles/filedetails/?id=100" in captured.out


def test_filter_empty_server_signatures_exits_one(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An empty signature list is rejected as ambiguous and unusable."""
    workshop = tmp_path / "workshop"
    _write_files(workshop / "100", _allowed_signature())

    assert (
        main(
            ["filter", _ADDRESS, str(workshop)],
            client_factory=_factory([]),
        )
        == 1
    )
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "verifySignatures = 0" in captured.err
    assert "255" in captured.err
    assert "truncating" in captured.err


def test_filter_invalid_paths_exit_before_querying(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing, file, and unreadable explicit paths fail before A2S queries."""
    called = False

    def factory(_host: str, _port: int) -> StubA2S:
        nonlocal called
        called = True
        return StubA2S("arma")

    missing = tmp_path / "missing"
    assert main(["filter", _ADDRESS, str(missing)], client_factory=factory) == 1
    assert not called
    assert "Invalid Mod library path" in capsys.readouterr().err

    file_path = tmp_path / "file.txt"
    file_path.write_text("", encoding="utf-8")
    assert main(["filter", _ADDRESS, str(file_path)], client_factory=factory) == 1
    assert not called
    assert "Invalid Mod library path" in capsys.readouterr().err

    locked = tmp_path / "locked"
    locked.mkdir()
    original_scandir = os.scandir

    def failing_scandir(
        path: str | os.PathLike[str],
    ) -> Iterator[os.DirEntry[str]]:
        if Path(path) == locked:
            raise PermissionError(path)
        return original_scandir(path)

    monkeypatch.setattr(os, "scandir", failing_scandir)
    assert main(["filter", _ADDRESS, str(locked)], client_factory=factory) == 1
    assert not called
    assert "Invalid Mod library path" in capsys.readouterr().err


def test_filter_query_failure_exits_one(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A failed A2S query exits non-zero without scanning output."""
    workshop = tmp_path / "workshop"
    _write_files(workshop / "100", _allowed_signature())

    def factory(_host: str, _port: int) -> StubA2S:
        raise ValueError("query failed")  # noqa: TRY003

    assert main(["filter", _ADDRESS, str(workshop)], client_factory=factory) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ValueError: query failed" in captured.err


def test_filter_uses_linux_default_paths_and_skips_missing_defaults(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Linux defaults come from HOME; missing default dirs are logged at DEBUG."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    workshop = tmp_path / ".steam/steam/steamapps/workshop/content/107410"
    _write_files(
        workshop / "100",
        {
            "meta.cpp": 'name = "Default Mod";\n',
            **_allowed_signature(),
        },
    )

    assert (
        main(
            ["filter", _ADDRESS, "-v"],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == f"{100:<10} Default Mod\n"
    assert "Skipping unavailable default Mod library" in captured.err
    assert "Arma 3" in captured.err


def test_filter_explicit_path_replaces_defaults(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Passing explicit libraries never appends platform defaults."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    default_workshop = tmp_path / ".steam/steam/steamapps/workshop/content/107410"
    _write_files(
        default_workshop / "100",
        {
            "meta.cpp": 'name = "Default Mod";\n',
            **_allowed_signature(),
        },
    )
    explicit = tmp_path / "explicit"
    _write_files(
        explicit / "200",
        {
            "meta.cpp": 'name = "Explicit Mod";\n',
            **_allowed_signature(),
        },
    )

    assert (
        main(
            ["-f", "plain", "filter", _ADDRESS, str(explicit)],
            client_factory=_factory(["ServerKey"]),
        )
        == 0
    )
    captured = capsys.readouterr()
    assert captured.out == f"{200:<10} Explicit Mod\n"


def test_filter_no_available_default_libraries_exits_one(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Linux default lookup errors when neither default directory exists."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    called = False

    def factory(_host: str, _port: int) -> StubA2S:
        nonlocal called
        called = True
        return StubA2S("arma")

    assert main(["filter", _ADDRESS, "-v"], client_factory=factory) == 1
    assert not called
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("Skipping unavailable default Mod library") == 2
    assert "No Mod libraries available" in captured.err


def test_filter_windows_default_paths(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows selects the program-files Steam paths."""
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    called = False

    def factory(_host: str, _port: int) -> StubA2S:
        nonlocal called
        called = True
        return StubA2S("arma")

    assert main(["filter", _ADDRESS, "-v"], client_factory=factory) == 1
    assert not called
    captured = capsys.readouterr()
    assert r"C:\Program Files (x86)\Steam\steamapps\common\Arma 3" in captured.err
    assert r"C:\Program Files (x86)\Steam\steamapps\workshop\content\107410" in captured.err
    assert "No Mod libraries available" in captured.err


def test_filter_unsupported_platform_requires_explicit_paths(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Platforms other than Linux and Windows require explicit libraries."""
    monkeypatch.setattr(platform, "system", lambda: "Plan9")
    called = False

    def factory(_host: str, _port: int) -> StubA2S:
        nonlocal called
        called = True
        return StubA2S("arma")

    assert main(["filter", _ADDRESS], client_factory=factory) == 1
    assert not called
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "No default Mod library paths for Plan9" in captured.err


@pytest.mark.parametrize(
    "argv",
    [
        ["filter"],
        ["filter", _ADDRESS, "-f", "bogus"],
        ["filter", ""],
    ],
)
def test_filter_usage_errors_exit_two(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Invalid filter arguments produce usage errors."""
    with pytest.raises(SystemExit) as exc_info:
        main(argv, client_factory=_factory(["ServerKey"]))

    assert exc_info.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "usage:" in captured.err


def test_filter_help_documents_library_argument(capsys: pytest.CaptureFixture[str]) -> None:
    """Filter help documents the variadic Mod library argument."""
    with pytest.raises(SystemExit) as exc_info:
        main(["filter", "--help"])

    assert exc_info.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert "MOD_LIBRARY" in out
    assert "HOST[:PORT]" in out
