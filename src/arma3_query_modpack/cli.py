"""Command line interface for querying Arma 3 server modpacks."""

from __future__ import annotations

import argparse
import asyncio
import logging
import math
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, Self, TypeAlias, cast

from dns.asyncresolver import Resolver as _DnsResolver
from little_a2s import Arma3Rules, AsyncA2S
from rich import box
from rich.console import Console
from rich.logging import RichHandler
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from .a3ulml import A3ulmlPreset, format_a3ulml
from .address import Address, AddressError, ResolutionError, ResolvedAddress, Resolver
from .dlc import resolve_dlc_name
from .html_preset import HtmlPreset, format_html_preset
from .modpack import CreatorDlc, Modpack
from .report import OmittedEntry, log_omitted, log_undefined_steam_ids
from .steam import creator_dlc_url, workshop_url

if TYPE_CHECKING:
    from types import TracebackType

    from little_a2s import ClientEventInfo, ClientEventRules
    from rich.console import ConsoleRenderable
    from rich.traceback import Traceback

__all__ = ("main",)

log = logging.getLogger(__name__)

_FORMATS = ("plain", "rich", "html", "a3ulml")
_DEFAULT_TIMEOUT = 3.0


class _RichLogHandler(RichHandler):
    """Render log levels with colors and log messages with highlighting."""

    def render_message(self, record: logging.LogRecord, message: str) -> Text:
        """Style the level separately from the highlighted message body."""
        message_text = Text(record.message)
        suffix = message.removeprefix(record.message)
        message_text = self.highlighter(message_text)
        message_text.highlight_words(
            cast("list[str]", self.KEYWORDS),
            "logging.keyword",
        )

        rendered = Text()
        rendered.append(
            record.levelname.ljust(8),
            style=f"logging.level.{record.levelname.lower()}",
        )
        rendered.append(" > ")
        rendered.append_text(message_text)
        rendered.append(suffix)

        return rendered

    def render(
        self,
        *,
        record: logging.LogRecord,  # noqa: ARG002
        traceback: Traceback | None,  # noqa: ARG002
        message_renderable: ConsoleRenderable,
    ) -> ConsoleRenderable:
        """Avoid padding log lines to the console width."""
        return message_renderable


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


_ClientFactory: TypeAlias = Callable[[str, int], _A2SClient]


@dataclass(frozen=True, slots=True, kw_only=True)
class _ServerQuery:
    info: ClientEventInfo | None
    rules: Arma3Rules


def _parse_address(value: str) -> Address:
    try:
        return Address.parse(value)
    except AddressError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


def _parse_timeout(value: str) -> float:
    try:
        timeout = float(value)
    except ValueError as e:
        msg = f"invalid timeout {value!r}; expected a finite number greater than 0"
        raise argparse.ArgumentTypeError(msg) from e
    if not math.isfinite(timeout) or timeout <= 0:
        msg = f"invalid timeout {value!r}; expected a finite number greater than 0"
        raise argparse.ArgumentTypeError(msg)
    return timeout


_COMMANDS = ("query",)
_OPTIONS_WITH_VALUE = ("-f", "--format", "--timeout")


def _normalize_argv(argv: Sequence[str] | None) -> list[str]:
    """Move an explicit subcommand first, or treat legacy argv as ``query``."""
    tokens = list(sys.argv[1:] if argv is None else argv)

    index = 0
    while index < len(tokens):
        item = tokens[index]

        if item in _COMMANDS:
            return [item, *tokens[:index], *tokens[index + 1 :]]
        if item in ("-h", "--help"):
            return tokens
        if item == "--":
            break
        if item in _OPTIONS_WITH_VALUE:
            index += 2
            continue
        if item.startswith("-"):
            index += 1
            continue
        break

    return ["query", *tokens]


def _add_query_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "address",
        metavar="HOST[:PORT]",
        type=_parse_address,
        help="server address (if no port, lookup SRV record or default 2303)",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=_FORMATS,
        default=None,
        help="output format (default: rich on a TTY, plain otherwise)",
    )
    parser.add_argument(
        "--timeout",
        type=_parse_timeout,
        default=_DEFAULT_TIMEOUT,
        help=f"query timeout in seconds (default: {_DEFAULT_TIMEOUT})",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="enable DEBUG logging",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arma3-query-modpack",
        description=(
            "Query Arma 3 servers for their modpacks. "
            "The legacy HOST[:PORT] form is accepted as an alias for query."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    query_parser = subparsers.add_parser(
        "query",
        help="query a server for its modpack",
        description="Query an Arma 3 server for its modpack.",
    )
    _add_query_options(query_parser)

    return parser


async def _query_server_data(
    address: ResolvedAddress,
    timeout_seconds: float,
    client_factory: _ClientFactory,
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
    client_factory: _ClientFactory,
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
        f"{entry.steam_id:<10} (DLC) {resolve_dlc_name(entry.steam_id)}"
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
            name = resolve_dlc_name(entry.steam_id)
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


def _setup_logging(*, verbose: bool) -> None:
    handler = _RichLogHandler(
        console=Console(stderr=True, soft_wrap=True),
        show_time=False,
        show_level=False,
        show_path=False,
        markup=False,
        rich_tracebacks=False,
    )
    handler.setFormatter(
        logging.Formatter(
            fmt="{message}",
            style="{",
        ),
    )
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        handlers=[handler],
        force=True,
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    client_factory: _ClientFactory = AsyncA2S.from_addr,
    resolver: Resolver | None = None,
) -> int:
    """Run the command line interface and return the exit code."""
    parser = _build_parser()
    args = parser.parse_args(_normalize_argv(argv))
    _setup_logging(verbose=args.verbose)

    if resolver is None:
        resolver = _DnsResolver()

    output_format = args.format or ("rich" if sys.stdout.isatty() else "plain")

    query = asyncio.run(
        _query_server(
            args.address,
            args.timeout,
            client_factory,
            resolver,
            include_info=output_format == "rich",
        ),
    )

    if query is None:
        return 1

    rules = query.rules
    modpack = Modpack.from_rules(rules)
    preset: HtmlPreset | A3ulmlPreset | None = None
    omitted: Iterable[OmittedEntry] = ()

    if output_format == "html":
        preset = format_html_preset(modpack)
        omitted = preset.omitted
    elif output_format == "a3ulml":
        preset = format_a3ulml(modpack)
        omitted = preset.omitted

    log_undefined_steam_ids(modpack, omitted)
    if rules.mods:
        log.info("Server requires %d mod entries", len(rules.mods))
    else:
        log.info("Server requires no mods")

    if output_format == "plain":
        output = _format_plain(modpack)

        if output:
            print(output, end="", flush=True)
    elif output_format == "rich":
        assert query.info is not None
        Console().print(_format_rich(query.info, modpack))
    else:
        assert preset is not None
        syntax = "html" if output_format == "html" else "json"
        _emit_preset(preset.content, syntax)
        log_omitted(omitted)

    return 0
