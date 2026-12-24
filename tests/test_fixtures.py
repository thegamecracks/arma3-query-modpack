"""Tests for the committed A2S server fixtures."""

import pytest
from little_a2s import (
    VAC,
    Arma3Rules,
    ClientEventInfo,
    ClientEventRules,
    Environment,
    ExtraInfo,
    ServerType,
    Visibility,
)

from tests.fixtures.a2s_stubs import load_info, load_rules


@pytest.mark.parametrize("slug", ["arma", "wh", "ia1"])
def test_fixtures_load_as_real_events(slug: str) -> None:
    """Each fixture constructs real ClientEventInfo and ClientEventRules objects."""
    info = load_info(slug)
    assert isinstance(info, ClientEventInfo)
    assert isinstance(info.type, ServerType)
    assert isinstance(info.environment, Environment)
    assert isinstance(info.visibility, Visibility)
    assert isinstance(info.vac, VAC)
    assert info.extra is None or isinstance(info.extra, ExtraInfo)

    rules = load_rules(slug)
    assert isinstance(rules, ClientEventRules)


@pytest.mark.parametrize(
    ("slug", "expected_mods"),
    [("arma", 29), ("wh", 56), ("ia1", 0)],
)
def test_arma3_rules_parse(slug: str, expected_mods: int) -> None:
    """Arma3Rules parses the expected number of mods from each fixture."""
    rules = Arma3Rules.from_rules(load_rules(slug))
    assert len(rules.mods) == expected_mods


def test_arma_has_three_creator_dlc_mods() -> None:
    """The arma fixture includes its three Creator DLC entries."""
    rules = Arma3Rules.from_rules(load_rules("arma"))
    dlc_mods = [mod for mod in rules.mods if mod.dlc]
    assert len(dlc_mods) == 3
    assert {mod.steam_id for mod in dlc_mods} == {2647830, 2647760, 1681170}


@pytest.mark.parametrize("slug", ["wh", "ia1"])
def test_non_arma_servers_have_no_dlc_mods(slug: str) -> None:
    """The wh and ia1 fixtures do not include any DLC entries."""
    rules = Arma3Rules.from_rules(load_rules(slug))
    assert not any(mod.dlc for mod in rules.mods)
