"""Query Arma 3 servers and emit Modpack output in each supported format."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Protocol, Self, TypeAlias

from little_a2s import Arma3Rules
from rich import box
from rich.console import Console
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from .a3ulml import format_a3ulml
from .address import Address, ResolutionError, ResolvedAddress, Resolver
from .html_preset import format_html_preset
from .modpack import CreatorDlc, Modpack, ModpackEntry
from .preset import PresetFormat, classify_preset
from .steam import creator_dlc_url, workshop_url

if TYPE_CHECKING:
    from types import TracebackType

    from little_a2s import ClientEventInfo, ClientEventRules

__all__ = (
    "ClientFactory",
    "OutputFormat",
    "run_workflow",
)

log = logging.getLogger(__name__)


class OutputFormat(Enum):
    """Output formats for a Modpack."""

    PLAIN = "plain"
    RICH = "rich"
    HTML = "html"
    A3ULML = "a3ulml"


@dataclass(frozen=True, slots=True, kw_only=True)
class _OutputCapabilities:
    needs_info: bool
    preset_format: PresetFormat | None = None
    syntax: str | None = None


_OUTPUT_CAPABILITIES: dict[OutputFormat, _OutputCapabilities] = {
    OutputFormat.PLAIN: _OutputCapabilities(needs_info=False),
    OutputFormat.RICH: _OutputCapabilities(needs_info=True),
    OutputFormat.HTML: _OutputCapabilities(
        needs_info=False,
        preset_format=PresetFormat.HTML,
        syntax="html",
    ),
    OutputFormat.A3ULML: _OutputCapabilities(
        needs_info=False,
        preset_format=PresetFormat.A3ULML,
        syntax="json",
    ),
}


class _A2SClient(Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def info(self) -> ClientEventInfo: ...

    async def rules(self) -> ClientEventRules: ...


ClientFactory: TypeAlias = Callable[[str, int], _A2SClient]


@dataclass(frozen=True, slots=True, kw_only=True)
class _ServerQuery:
    info: ClientEventInfo | None
    rules: Arma3Rules


async def _query_server_data(
    address: ResolvedAddress,
    timeout_seconds: float,
    client_factory: ClientFactory,
    *,
    include_info: bool,
) -> _ServerQuery:
    log.debug(
        "Opening A2S query to %s with timeout %s seconds",
        address,
        timeout_seconds,
    )

    async with asyncio.timeout(timeout_seconds):
        async with client_factory(address.host, address.port) as client:
            info = await client.info() if include_info else None
            rules = await client.rules()

    return _ServerQuery(info=info, rules=Arma3Rules.from_rules(rules))


async def _query_server(
    address: Address,
    timeout_seconds: float,
    client_factory: ClientFactory,
    resolver: Resolver,
    *,
    include_info: bool,
) -> _ServerQuery | None:
    try:
        resolved = await address.resolve(resolver)
    except ResolutionError as e:
        log.log(
            logging.ERROR,
            "Failed to resolve SRV record for %s: %s",
            address,
            e,
        )
        log.debug("SRV resolution failure details", exc_info=True)

        return None
    except Exception as e:
        log.log(
            logging.ERROR,
            "Failed to resolve SRV record for %s: %s: %s",
            address,
            type(e).__name__,
            e,
        )
        log.debug("SRV resolution failure details", exc_info=True)

        return None

    display = str(Address(host=address.host, port=resolved.port))
    log.info("Querying %s", display)

    try:
        return await _query_server_data(
            resolved,
            timeout_seconds,
            client_factory,
            include_info=include_info,
        )
    except Exception as e:
        log.log(
            logging.ERROR,
            "Failed to query %s: %s: %s",
            display,
            type(e).__name__,
            e,
        )
        log.debug("Query failure details", exc_info=True)

        return None


def _format_plain(modpack: Modpack) -> str:
    lines = [
        f"{entry.steam_id:<10} (DLC) {entry.name}"
        if isinstance(entry, CreatorDlc)
        else f"{entry.steam_id:<10} {entry.name}"
        for entry in modpack.entries
    ]

    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def _format_counts(modpack: Modpack) -> str:
    total = len(modpack.entries)
    dlcs = sum(1 for entry in modpack.entries if isinstance(entry, CreatorDlc))
    mods = total - dlcs
    mod_label = "mod" if mods == 1 else "mods"
    dlc_label = "DLC" if dlcs == 1 else "DLCs"

    return f"{mods} {mod_label}, {dlcs} {dlc_label}, {total} total"


def _format_rich(info: ClientEventInfo, modpack: Modpack) -> Table:
    table = Table(
        title=Text(info.name),
        caption=_format_counts(modpack),
        box=box.ROUNDED,
        highlight=True,
    )
    table.add_column("#", justify="right")
    table.add_column("Steam ID", justify="right")
    table.add_column("Type")
    table.add_column("Name")

    for index, entry in enumerate(modpack.entries, start=1):
        if isinstance(entry, CreatorDlc):
            mod_type = "DLC"
            name = entry.name
            url: str | None = creator_dlc_url(entry.steam_id)
        else:
            mod_type = "Mod"
            name = entry.name
            url = workshop_url(entry.steam_id) if entry.has_workshop_id else None

        name_text = Text()
        name_text.append(name, style=Style(color="light_sky_blue3", link=url))
        table.add_row(
            str(index),
            str(entry.steam_id),
            mod_type,
            name_text,
        )

    return table


def _emit_preset(content: str, syntax: str) -> None:
    if sys.stdout.isatty():
        Console().print(Syntax(content, syntax))
        sys.stdout.flush()
    else:
        print(content, flush=True)


def _log_undefined_steam_ids(
    modpack: Modpack,
    omitted: tuple[ModpackEntry, ...],
) -> None:
    omitted_entries = Counter(omitted)

    for entry in modpack.entries:
        if isinstance(entry, CreatorDlc):
            if entry.steam_id == 0:
                log.warning("Creator DLC has an undefined Steam ID (0)")
        elif entry.steam_id == 0:
            if omitted_entries[entry]:
                omitted_entries[entry] -= 1
                log.warning(
                    "Mod '%s' has an undefined Steam ID (0) and was omitted",
                    entry.name,
                )
            else:
                log.warning("Mod '%s' has an undefined Steam ID (0)", entry.name)


def _log_omitted(entries: tuple[ModpackEntry, ...]) -> None:
    for entry in entries:
        if isinstance(entry, CreatorDlc):
            log.info(
                "Omitted DLC %d (%s)",
                entry.steam_id,
                entry.name,
            )


def _emit_modpack_output(
    output_format: OutputFormat,
    info: ClientEventInfo | None,
    modpack: Modpack,
) -> None:
    capabilities = _OUTPUT_CAPABILITIES[output_format]

    if capabilities.preset_format is not None:
        classification = classify_preset(modpack, capabilities.preset_format)
        omitted = classification.omitted
    else:
        classification = None
        omitted = ()

    _log_undefined_steam_ids(modpack, omitted)

    if output_format is OutputFormat.PLAIN:
        output = _format_plain(modpack)
        if output:
            print(output, end="", flush=True)
    elif output_format is OutputFormat.RICH:
        assert info is not None
        Console().print(_format_rich(info, modpack))
    else:
        assert classification is not None
        assert capabilities.syntax is not None
        if output_format is OutputFormat.HTML:
            content = format_html_preset(classification.supported)
        else:
            content = format_a3ulml(classification.supported)
        _emit_preset(content, capabilities.syntax)
        _log_omitted(omitted)


def run_workflow(  # noqa: PLR0913
    address: Address,
    timeout_seconds: float,
    output_format: OutputFormat,
    client_factory: ClientFactory,
    resolver: Resolver,
    *,
    transform: Callable[[Arma3Rules], Modpack | None],
) -> bool:
    """Query a server, transform its rules into a Modpack, and emit the result."""
    query = asyncio.run(
        _query_server(
            address,
            timeout_seconds,
            client_factory,
            resolver,
            include_info=_OUTPUT_CAPABILITIES[output_format].needs_info,
        ),
    )
    if query is None:
        return False

    modpack = transform(query.rules)
    if modpack is None:
        return False

    _emit_modpack_output(output_format, query.info, modpack)

    return True
