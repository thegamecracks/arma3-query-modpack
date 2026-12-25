"""Command line interface for querying Arma 3 server modpacks."""

from __future__ import annotations

import argparse
import logging
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from dns.asyncresolver import Resolver as _DnsResolver
from little_a2s import Arma3Rules, AsyncA2S
from rich.console import Console
from rich.logging import RichHandler
from rich.text import Text

from .address import Address, AddressError, Resolver
from .library import (
    FilterResult,
    InvalidModLibraryPath,
    NoModLibrariesAvailable,
    UnsupportedPlatform,
    filter_mod_libraries,
    resolve_mod_libraries,
)
from .modpack import CreatorDlc, Mod, Modpack
from .workflow import ClientFactory, OutputFormat, run_workflow

if TYPE_CHECKING:
    from rich.console import ConsoleRenderable
    from rich.traceback import Traceback

__all__ = ("main",)

log = logging.getLogger(__name__)

_FORMATS = tuple(output_format.value for output_format in OutputFormat)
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
            "action": "count",
            "default": 0,
            "help": "enable package DEBUG logging (-vv enables it globally)",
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


def _setup_logging(*, verbosity: int) -> None:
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

    package_logger = logging.getLogger(__name__.partition(".")[0])
    if verbosity >= 2:
        root_level = logging.DEBUG
        package_level = logging.NOTSET
    elif verbosity == 1:
        root_level = logging.INFO
        package_level = logging.DEBUG
    else:
        root_level = logging.INFO
        package_level = logging.NOTSET

    logging.basicConfig(
        level=root_level,
        handlers=[handler],
        force=True,
    )
    package_logger.setLevel(package_level)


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
            "Excluded %s %d (%s):",
            _entry_kind(entry),
            entry.steam_id,
            entry.name,
        )
        for reason in excluded_mod.reasons:
            log.debug("  %s", reason)


def _run_filter(
    args: argparse.Namespace,
    output_format: OutputFormat,
    client_factory: ClientFactory,
    resolver: Resolver,
) -> int:
    resolution = resolve_mod_libraries(args.mod_libraries)

    if isinstance(resolution, InvalidModLibraryPath):
        log.error("Invalid Mod library path %s", resolution.path)
        return 1
    if isinstance(resolution, UnsupportedPlatform):
        log.error(
            "No default Mod library paths for %s; specify MOD_LIBRARY paths explicitly",
            resolution.system,
        )
        return 1
    if isinstance(resolution, NoModLibrariesAvailable):
        log.error("No Mod libraries available; specify MOD_LIBRARY paths explicitly")
        return 1

    library_paths = resolution.paths

    def transform(rules: Arma3Rules) -> Modpack | None:
        if not rules.signatures:
            log.error(
                "Server returned no server signatures; either signature verification is "
                "disabled (verifySignatures = 0) or the server has more than 255 keys, "
                "which Arma 3 reports as an empty list instead of truncating",
            )
            return None

        result = filter_mod_libraries(library_paths, rules.signatures)
        _log_filter_result(result)

        return Modpack(entries=result.allowed)

    success = run_workflow(
        args.address,
        args.timeout,
        output_format,
        client_factory,
        resolver,
        transform=transform,
    )

    return 0 if success else 1


def main(
    argv: Sequence[str] | None = None,
    *,
    client_factory: ClientFactory = AsyncA2S.from_addr,
    resolver: Resolver | None = None,
) -> int:
    """Run the command line interface and return the exit code."""
    parser = _build_parser()
    args = parser.parse_args(_normalize_argv(argv))
    _setup_logging(verbosity=args.verbose)

    if resolver is None:
        resolver = _DnsResolver()

    if args.format:
        output_format = OutputFormat(args.format)
    else:
        output_format = OutputFormat.RICH if sys.stdout.isatty() else OutputFormat.PLAIN

    if args.command == "filter":
        return _run_filter(args, output_format, client_factory, resolver)

    def transform(rules: Arma3Rules) -> Modpack:
        modpack = Modpack.from_rules(rules)
        if rules.mods:
            log.info("Server requires %d mod entries", len(rules.mods))
        else:
            log.info("Server requires no mods")

        return modpack

    success = run_workflow(
        args.address,
        args.timeout,
        output_format,
        client_factory,
        resolver,
        transform=transform,
    )

    return 0 if success else 1
