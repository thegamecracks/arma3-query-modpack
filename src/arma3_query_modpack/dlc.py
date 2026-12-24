"""Resolve Creator DLC Steam IDs to their display names."""

__all__ = ("resolve_dlc_name",)

_CREATOR_DLC_NAMES: dict[int, str] = {
    1042220: "Arma 3 Creator DLC: Global Mobilization - Cold War Germany",
    1227700: "Arma 3 Creator DLC: S.O.G. Prairie Fire",
    1294440: "Arma 3 Creator DLC: CSLA Iron Curtain",
    1681170: "Arma 3 Creator DLC: Western Sahara",
    1175380: "Arma 3 Creator DLC: Spearhead 1944",
    2647760: "Arma 3 Creator DLC: Reaction Forces",
    2647830: "Arma 3 Creator DLC: Expeditionary Forces",
}


def resolve_dlc_name(steam_id: int) -> str:
    """Return the display name for a Creator DLC Steam ID."""
    return _CREATOR_DLC_NAMES.get(steam_id, "unknown dlc")
