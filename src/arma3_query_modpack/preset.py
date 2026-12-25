"""Classify Modpack entries for Preset output formats."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from .modpack import CreatorDlc, ModpackEntry

if TYPE_CHECKING:
    from .modpack import Modpack

__all__ = (
    "PresetClassification",
    "PresetFormat",
    "classify_preset",
)


@dataclass(frozen=True, slots=True, kw_only=True)
class _PresetCapabilities:
    supports_creator_dlcs: bool
    supports_undefined_steam_id_mods: bool


class PresetFormat(Enum):
    """Preset output formats."""

    HTML = "html"
    A3ULML = "a3ulml"


_CAPABILITIES: dict[PresetFormat, _PresetCapabilities] = {
    PresetFormat.HTML: _PresetCapabilities(
        supports_creator_dlcs=False,
        supports_undefined_steam_id_mods=True,
    ),
    PresetFormat.A3ULML: _PresetCapabilities(
        supports_creator_dlcs=False,
        supports_undefined_steam_id_mods=False,
    ),
}


@dataclass(frozen=True, slots=True, kw_only=True)
class PresetClassification:
    """Preset-supported and omitted Modpack entries in server order."""

    supported: tuple[ModpackEntry, ...]
    omitted: tuple[ModpackEntry, ...]


def _supports_entry(entry: ModpackEntry, capabilities: _PresetCapabilities) -> bool:
    if isinstance(entry, CreatorDlc):
        return capabilities.supports_creator_dlcs
    return entry.has_workshop_id or capabilities.supports_undefined_steam_id_mods


def classify_preset(modpack: Modpack, preset_format: PresetFormat) -> PresetClassification:
    """Split Modpack entries into preset-supported entries and omitted entries."""
    capabilities = _CAPABILITIES[preset_format]
    supported = tuple(entry for entry in modpack.entries if _supports_entry(entry, capabilities))
    omitted = tuple(entry for entry in modpack.entries if not _supports_entry(entry, capabilities))

    return PresetClassification(supported=supported, omitted=omitted)
