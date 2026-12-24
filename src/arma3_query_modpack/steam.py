"""Construct Steam URLs for Workshop mods and Creator DLCs."""


def workshop_url(steam_id: int) -> str:
    """Return the Steam Workshop URL for a mod."""
    return f"https://steamcommunity.com/sharedfiles/filedetails/?id={steam_id}"


def creator_dlc_url(steam_id: int) -> str:
    """Return the Steam Store URL for a Creator DLC."""
    return f"https://store.steampowered.com/app/{steam_id}"
