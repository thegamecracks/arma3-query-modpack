"""Command line interface for querying Arma 3 server modpacks."""

from __future__ import annotations

import argparse
import asyncio
import logging
import math
import os
import platform
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, Self, TypeAlias, cast

from dns.asyncresolver import Resolver as _DnsResolver
from little_a2s import Arma3Rules, AsyncA2S
from rich import box
from rich.console import Console
from rich.logging import RichHandler
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from .a3ulml import format_a3ulml
from .address import Address, AddressError, ResolutionError, ResolvedAddress, Resolver
from .html_preset import format_html_preset
from .library import FilterResult, default_mod_library_paths, filter_mod_libraries
from .modpack import CreatorDlc, Mod, Modpack, ModpackEntry
from .preset import PresetFormat, classify_preset
from .report import log_omitted, log_undefined_steam_ids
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


@dataclass(frozen=True, slots=True, kw_only=True)
class _CommandSpec:
    name: str
    help: str
    description: str
    accepts_mod_libraries: bool = False


_COMMANDS = (
    _CommandSpec(
        name="query",
        help="query a server for its modpack",
        description="Query an Arma 3 server for its modpack.",
    ),
    _CommandSpec(
        name="filter",
        help="filter installed Mods against a server's signatures",
        description=("Filter a local Mod library against an Arma 3 server's server signatures."),
        accepts_mod_libraries=True,
    ),
)
_COMMAND_NAMES = frozenset(command.name for command in _COMMANDS)


@dataclass(frozen=True, slots=True, kw_only=True)
class _OptionSpec:
    flags: tuple[str, ...]
    kwargs: Mapping[str, Any]
    takes_value: bool = False


_COMMON_OPTIONS = (
    _OptionSpec(
        flags=("-f", "--format"),
        takes_value=True,
        kwargs={
            "choices": _FORMATS,
            "default": None,
            "help": "output format (default: rich on a TTY, plain otherwise)",
        },
    ),
    _OptionSpec(
        flags=("--timeout",),
        takes_value=True,
        kwargs={
            "type": _parse_timeout,
            "default": _DEFAULT_TIMEOUT,
            "help": f"query timeout in seconds (default: {_DEFAULT_TIMEOUT})",
        },
    ),
    _OptionSpec(
        flags=("-v", "--verbose"),
        kwargs={
            "action": "store_true",
            "help": "enable DEBUG logging",
        },
    ),
)
_OPTIONS_WITH_VALUE = tuple(
    flag for option in _COMMON_OPTIONS if option.takes_value for flag in option.flags
)


def _normalize_argv(argv: Sequence[str] | None) -> list[str]:
    """Move an explicit subcommand first, or treat legacy argv as ``query``."""
    tokens = list(sys.argv[1:] if argv is None else argv)

    index = 0
    while index < len(tokens):
        item = tokens[index]

        if item in _COMMAND_NAMES:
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


def _add_common_options(parser: argparse.ArgumentParser) -> None:
    for option in _COMMON_OPTIONS:
        parser.add_argument(*option.flags, **option.kwargs)


def _add_address_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "address",
        metavar="HOST[:PORT]",
        type=_parse_address,
        help="server address (if no port, lookup SRV record or default 2303)",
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

    for command in _COMMANDS:
        command_parser = subparsers.add_parser(
            command.name,
            help=command.help,
            description=command.description,
        )
        _add_common_options(command_parser)
        _add_address_argument(command_parser)
        if command.accepts_mod_libraries:
            command_parser.add_argument(
                "mod_libraries",
                metavar="MOD_LIBRARY",
                nargs="*",
                type=Path,
                help="Mod library path (default: platform Steam directories)",
            )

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


def _is_readable_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    try:
        with os.scandir(path):
            pass
    except OSError:
        return False
    return True


def _resolve_mod_library_paths(explicit: Sequence[Path]) -> tuple[Path, ...] | None:
    paths: list[Path] = []

    if explicit:
        seen: set[Path] = set()
        for path in explicit:
            if path in seen:
                log.debug("Ignoring repeated Mod library path %s", path)
                continue
            seen.add(path)
            if not _is_readable_dir(path):
                log.error("Invalid Mod library path %s", path)
                return None
            paths.append(path)
    else:
        defaults = default_mod_library_paths()
        if defaults is None:
            log.error(
                "No default Mod library paths for %s; specify MOD_LIBRARY paths explicitly",
                platform.system(),
            )
            return None
        for path in defaults:
            if _is_readable_dir(path):
                paths.append(path)
            else:
                log.debug("Skipping unavailable default Mod library %s", path)

    if not paths:
        log.error("No Mod libraries available; specify MOD_LIBRARY paths explicitly")
        return None
    return tuple(paths)


def _entry_kind(entry: Mod | CreatorDlc) -> str:
    return "Creator DLC" if isinstance(entry, CreatorDlc) else "Mod"


def _log_filter_result(result: FilterResult) -> None:
    excluded = result.excluded
    unverifiable = result.unverifiable
    log.info(
        "Allowed %d, excluded %d, unverifiable %d",
        len(result.allowed),
        len(excluded),
        len(unverifiable),
    )
    for excluded_mod in unverifiable:
        entry = excluded_mod.entry
        log.warning(
            "%s '%s' has Addon files but no Signature files",
            _entry_kind(entry),
            entry.name,
        )
    for excluded_mod in (*excluded, *unverifiable):
        entry = excluded_mod.entry
        log.debug(
            "Excluded %s %d (%s): %s",
            _entry_kind(entry),
            entry.steam_id,
            entry.name,
            "; ".join(excluded_mod.reasons),
        )


def _build_preset(
    modpack: Modpack,
    output_format: str,
) -> tuple[str | None, tuple[ModpackEntry, ...]]:
    if output_format == "html":
        preset_format = PresetFormat.HTML
        format_preset = format_html_preset
    elif output_format == "a3ulml":
        preset_format = PresetFormat.A3ULML
        format_preset = format_a3ulml
    else:
        return None, ()

    classification = classify_preset(modpack, preset_format)
    return format_preset(classification.supported), classification.omitted


def _emit_modpack_output(
    output_format: str,
    info: ClientEventInfo | None,
    modpack: Modpack,
    preset_content: str | None,
    omitted: tuple[ModpackEntry, ...],
) -> None:
    if output_format == "plain":
        output = _format_plain(modpack)
        if output:
            print(output, end="", flush=True)
    elif output_format == "rich":
        assert info is not None
        Console().print(_format_rich(info, modpack))
    else:
        assert preset_content is not None
        syntax = "html" if output_format == "html" else "json"
        _emit_preset(preset_content, syntax)
        log_omitted(omitted)


def _run_filter(
    args: argparse.Namespace,
    output_format: str,
    client_factory: _ClientFactory,
    resolver: Resolver,
) -> int:
    library_paths = _resolve_mod_library_paths(args.mod_libraries)
    if library_paths is None:
        return 1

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
    if not rules.signatures:
        log.error(
            "Server returned no server signatures; either signature verification is "
            "disabled (verifySignatures = 0) or the server has more than 255 keys, "
            "which Arma 3 reports as an empty list instead of truncating",
        )
        return 1

    result = filter_mod_libraries(library_paths, rules.signatures)
    modpack = Modpack(entries=result.allowed)
    preset_content, omitted = _build_preset(modpack, output_format)

    _log_filter_result(result)
    _emit_modpack_output(output_format, query.info, modpack, preset_content, omitted)

    return 0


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

    if args.command == "filter":
        return _run_filter(args, output_format, client_factory, resolver)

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
    preset_content, omitted = _build_preset(modpack, output_format)

    log_undefined_steam_ids(modpack, omitted)
    if rules.mods:
        log.info("Server requires %d mod entries", len(rules.mods))
    else:
        log.info("Server requires no mods")

    _emit_modpack_output(output_format, query.info, modpack, preset_content, omitted)

    return 0
