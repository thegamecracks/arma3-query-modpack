"""Discover installed Mods and Creator DLCs and filter them by server signatures."""

from __future__ import annotations

import logging
import os
import platform
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, TypeAlias

from .modpack import CreatorDlc, Mod, ModpackEntry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

__all__ = (
    "ExcludedMod",
    "FilterResult",
    "InvalidModLibraryPath",
    "ModLibraryResolution",
    "NoModLibrariesAvailable",
    "ResolvedModLibraries",
    "UnsupportedPlatform",
    "filter_mod_libraries",
    "resolve_mod_libraries",
)

log = logging.getLogger(__name__)

_APP_ID_RE = re.compile(r"^appId\s*=\s*(\d+);", re.MULTILINE)
_NAME_RE = re.compile(r'^name\s*=\s*"(.+?)";', re.MULTILINE)

_ADDON_SUFFIXES = frozenset({".pbo", ".ebo"})
_SIGNATURE_SUFFIX = ".bisign"


@dataclass(frozen=True, slots=True, kw_only=True)
class ExcludedMod:
    """A Mod or Creator DLC excluded because of its signatures."""

    entry: ModpackEntry
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class FilterResult:
    """Allowed Mods and disjoint excluded/unverifiable diagnostics."""

    allowed: tuple[ModpackEntry, ...]
    excluded: tuple[ExcludedMod, ...]
    unverifiable: tuple[ExcludedMod, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ResolvedModLibraries:
    """Mod libraries available for filtering."""

    paths: tuple[Path, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidModLibraryPath:
    """An explicit Mod library path that is not a readable directory."""

    path: Path


@dataclass(frozen=True, slots=True, kw_only=True)
class UnsupportedPlatform:
    """A platform with no default Mod library paths."""

    system: str


@dataclass(frozen=True, slots=True, kw_only=True)
class NoModLibrariesAvailable:
    """No default Mod library paths were readable."""


ModLibraryResolution: TypeAlias = (
    ResolvedModLibraries | InvalidModLibraryPath | UnsupportedPlatform | NoModLibrariesAvailable
)


@dataclass(frozen=True, slots=True, kw_only=True)
class _ScannedEntry:
    entry: ModpackEntry
    addon_files: tuple[Path, ...]
    signature_files: tuple[Path, ...]


def _default_mod_library_paths() -> tuple[Path, Path] | None:
    """Return default Mod library paths for the current platform."""
    system = platform.system()

    if system == "Linux":
        steamapps = Path.home() / ".steam" / "steam" / "steamapps"
        return (
            steamapps / "common" / "Arma 3",
            steamapps / "workshop" / "content" / "107410",
        )
    if system == "Windows":
        return (
            Path(r"C:\Program Files (x86)\Steam\steamapps\common\Arma 3"),
            Path(
                r"C:\Program Files (x86)\Steam\steamapps\workshop\content\107410",
            ),
        )
    return None


def _is_readable_dir(path: Path) -> bool:
    if not path.is_dir():
        return False

    try:
        with os.scandir(path):
            pass
    except OSError:
        return False

    return True


def resolve_mod_libraries(explicit_paths: Sequence[Path]) -> ModLibraryResolution:
    """Resolve explicit or default Mod library paths into usable libraries."""
    paths: list[Path] = []

    if explicit_paths:
        seen: set[Path] = set()

        for path in explicit_paths:
            if path in seen:
                log.debug("Ignoring repeated Mod library path %s", path)
                continue
            seen.add(path)

            if not _is_readable_dir(path):
                return InvalidModLibraryPath(path=path)
            paths.append(path)
    else:
        defaults = _default_mod_library_paths()

        if defaults is None:
            return UnsupportedPlatform(system=platform.system())

        for path in defaults:
            if _is_readable_dir(path):
                paths.append(path)
            else:
                log.debug("Skipping unavailable default Mod library %s", path)

    if not paths:
        return NoModLibrariesAvailable()

    return ResolvedModLibraries(paths=tuple(paths))


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _read_assignment(path: Path, pattern: re.Pattern[str]) -> str | None:
    text = _read_text(path)
    if text is None:
        return None
    match = pattern.search(text)
    return match.group(1) if match else None


def _safe_iterdir(path: Path) -> tuple[Path, ...]:
    try:
        return tuple(sorted(path.iterdir(), key=lambda child: child.name.casefold()))
    except OSError as e:
        log.debug("Failed to read directory %s: %s", path, e)
        return ()


def _find_addons_dir(entry_dir: Path) -> Path | None:
    for child in _safe_iterdir(entry_dir):
        if child.is_dir() and child.name.casefold() == "addons":
            return child
    return None


def _scan_entry(entry_dir: Path, entry: ModpackEntry) -> _ScannedEntry | None:
    addons_dir = _find_addons_dir(entry_dir)
    if addons_dir is None:
        log.debug("Skipping %s with no top-level addons directory", entry_dir)
        return None

    children = _safe_iterdir(addons_dir)
    files = tuple(child for child in children if child.is_file())
    addon_files = tuple(child for child in files if child.suffix.casefold() in _ADDON_SUFFIXES)
    if not addon_files:
        log.debug("Skipping %s with no Addon files", entry_dir)
        return None

    signature_files = tuple(
        child for child in files if child.suffix.casefold() == _SIGNATURE_SUFFIX
    )
    return _ScannedEntry(
        entry=entry,
        addon_files=addon_files,
        signature_files=signature_files,
    )


def _scan_mod(entry_dir: Path, workshop_id: int) -> _ScannedEntry | None:
    name = (
        _read_assignment(entry_dir / "meta.cpp", _NAME_RE)
        or _read_assignment(entry_dir / "mod.cpp", _NAME_RE)
        or str(workshop_id)
    )
    return _scan_entry(
        entry_dir,
        Mod(steam_id=workshop_id, name=name),
    )


def _scan_creator_dlc(entry_dir: Path, app_id: int) -> _ScannedEntry | None:
    name = _read_assignment(entry_dir / "mod.cpp", _NAME_RE) or str(app_id)
    return _scan_entry(
        entry_dir,
        CreatorDlc(steam_id=app_id, name=name),
    )


def _iter_library_entries(library: Path) -> Iterator[_ScannedEntry]:
    """Scan a library as Workshop content if it has numeric children, else game root."""
    children = tuple(child for child in _safe_iterdir(library) if child.is_dir())
    workshop_children = tuple(
        child for child in children if child.name.isascii() and child.name.isdigit()
    )

    if workshop_children:
        for child in workshop_children:
            scanned = _scan_mod(child, int(child.name))
            if scanned is not None:
                yield scanned
        return

    for child in children:
        raw_app_id = _read_assignment(child / "mod.cpp", _APP_ID_RE)
        if raw_app_id is None:
            continue

        scanned = _scan_creator_dlc(child, int(raw_app_id))
        if scanned is not None:
            yield scanned


def _entry_key(entry: ModpackEntry) -> tuple[type[ModpackEntry], int]:
    return (type(entry), entry.steam_id)


def _matching_signatures(
    addon_file: Path,
    signature_files: Iterable[Path],
) -> tuple[tuple[Path, str], ...]:
    addon_prefix = addon_file.name.casefold() + "."
    matches: list[tuple[Path, str]] = []

    for signature_file in signature_files:
        signature_name = signature_file.name
        if not signature_name.casefold().startswith(addon_prefix):
            continue

        key_name = signature_name[len(addon_prefix) : -len(_SIGNATURE_SUFFIX)]
        if key_name:
            matches.append((signature_file, key_name))

    return tuple(matches)


def _signature_key_name(signature_file: Path) -> str | None:
    try:
        data = signature_file.read_bytes()
    except OSError:
        return None

    authority = data.split(b"\x00", 1)[0]
    if not authority:
        return None
    return authority.decode("utf-8", errors="replace")


def _signature_problem(
    signature_file: Path,
    filename_key_name: str,
    allowed_keys: set[str],
) -> str | None:
    key_name = _signature_key_name(signature_file)
    if key_name is None:
        return f"Signature file {signature_file.name!r} has no readable Key name"
    if key_name.casefold() != filename_key_name.casefold():
        log.debug(
            "Signature file %s has authority %r that differs from filename Key name %r",
            signature_file.name,
            key_name,
            filename_key_name,
        )
    if key_name.casefold() not in allowed_keys:
        return f"Signature file {signature_file.name!r} references disallowed Key name {key_name!r}"
    return None


def _filter_scanned_entry(
    scanned: _ScannedEntry,
    allowed_keys: set[str],
) -> ExcludedMod | None:
    reasons: list[str] = []

    for addon_file in scanned.addon_files:
        matching_signatures = _matching_signatures(addon_file, scanned.signature_files)
        if not matching_signatures:
            reasons.append(f"Addon file {addon_file.name!r} has no matching Signature file")
            continue

        reasons.extend(
            problem
            for signature_file, key_name in matching_signatures
            if (problem := _signature_problem(signature_file, key_name, allowed_keys)) is not None
        )

    if not reasons:
        return None
    return ExcludedMod(entry=scanned.entry, reasons=tuple(reasons))


def filter_mod_libraries(
    libraries: Sequence[Path],
    server_signatures: Iterable[str],
) -> FilterResult:
    """Filter installed Mods and Creator DLCs by server signature names."""
    allowed_keys = {signature.casefold() for signature in server_signatures}
    seen: set[tuple[type[ModpackEntry], int]] = set()
    allowed: list[ModpackEntry] = []
    excluded: list[ExcludedMod] = []
    unverifiable: list[ExcludedMod] = []

    for library in libraries:
        for scanned in _iter_library_entries(library):
            key = _entry_key(scanned.entry)
            if key in seen:
                log.debug(
                    "Ignoring duplicate %s %d from %s",
                    type(scanned.entry).__name__,
                    scanned.entry.steam_id,
                    library,
                )
                continue
            seen.add(key)

            excluded_mod = _filter_scanned_entry(scanned, allowed_keys)
            if excluded_mod is None:
                allowed.append(scanned.entry)
            elif not scanned.signature_files:
                unverifiable.append(excluded_mod)
            else:
                excluded.append(excluded_mod)

    allowed.sort(key=lambda entry: (entry.name.casefold(), entry.steam_id))
    return FilterResult(
        allowed=tuple(allowed),
        excluded=tuple(excluded),
        unverifiable=tuple(unverifiable),
    )
