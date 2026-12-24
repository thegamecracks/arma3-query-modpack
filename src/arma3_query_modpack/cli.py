"""Command line interface for querying Arma 3 server modpacks."""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import logging
import math
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, Self, cast

from dns.asyncresolver import Resolver
from dns.resolver import NXDOMAIN, NoAnswer
from little_a2s import Arma3Rules, AsyncA2S
from rich import box
from rich.console import Console
from rich.logging import RichHandler
from rich.style import Style
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from .a3ulml import A3ulmlOmittedDlc, A3ulmlOmittedEntry, format_a3ulml
from .dlc import resolve_dlc_name
from .html_preset import format_html_preset
from .modpack import CreatorDlc, Modpack
from .steam import creator_dlc_url, workshop_url

if TYPE_CHECKING:
    from types import TracebackType

    from little_a2s import ClientEventInfo, ClientEventRules
    from rich.console import ConsoleRenderable
    from rich.traceback import Traceback

__all__ = ("main",)

logger = logging.getLogger(__name__)

_FORMATS = ("plain", "rich", "html", "a3ulml")
_DEFAULT_TIMEOUT = 3.0
_DEFAULT_QUERY_PORT = 2303
_DNS_TIMEOUT = 3.0
_RESOLVER = Resolver()


class _RichLogHandler(RichHandler):
    """Render log levels with colors and log messages with highlighting."""

    def render_message(self, record: logging.LogRecord, message: str) -> Text:
        """Style the level separately from the highlighted message body."""
        prefix = f"{record.levelname:<8} > "
        body = message.removeprefix(prefix)
        message_text = Text(record.message)
        suffix = body[len(record.message) :]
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


type _ClientFactory = Callable[[str, int], _A2SClient]


class _SrvRecord(Protocol):
    @property
    def priority(self) -> int: ...

    @property
    def weight(self) -> int: ...

    @property
    def port(self) -> int: ...

    @property
    def target(self) -> object: ...


class _Resolver(Protocol):
    async def resolve(
        self,
        qname: str,
        rdtype: str,
        *,
        lifetime: float,
    ) -> Iterable[_SrvRecord]: ...


class _ResolutionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class _ServerQuery:
    info: ClientEventInfo | None
    rules: Arma3Rules


@dataclass(frozen=True, slots=True)
class _Address:
    host: str
    port: int | None


@dataclass(frozen=True, slots=True)
class _ResolvedAddress:
    host: str
    port: int


def _parse_port(port_text: str) -> int:
    if not port_text.isascii() or not port_text.isdigit():
        msg = f"invalid port {port_text!r}; expected an integer from 1 to 65535"
        raise argparse.ArgumentTypeError(msg)

    port = int(port_text)
    if not 1 <= port <= 65535:
        msg = f"invalid port {port!r}; expected an integer from 1 to 65535"
        raise argparse.ArgumentTypeError(msg)
    return port


def _invalid_address(value: str) -> argparse.ArgumentTypeError:
    return argparse.ArgumentTypeError(
        f"invalid address {value!r}; expected HOST[:PORT] or [IPv6][:PORT]",
    )


def _parse_bracketed_address(value: str) -> _Address:
    host, sep, rest = value[1:].partition("]")
    if not sep or not host:
        raise _invalid_address(value)
    try:
        address = ipaddress.ip_address(host)
    except ValueError as e:
        msg = f"invalid IPv6 address in {value!r}"
        raise argparse.ArgumentTypeError(msg) from e
    if address.version != 6:
        msg = f"bracketed host must be an IPv6 address in {value!r}"
        raise argparse.ArgumentTypeError(msg)
    host = str(address)
    if not rest:
        return _Address(host=host, port=None)
    if not rest.startswith(":") or not rest[1:]:
        raise _invalid_address(value)
    return _Address(host=host, port=_parse_port(rest[1:]))


def _parse_unbracketed_address(value: str) -> _Address:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        pass
    else:
        return _Address(host=str(address), port=None)

    host, sep, port_text = value.rpartition(":")
    if not sep:
        if not value:
            raise _invalid_address(value)
        return _Address(host=value, port=None)
    if not host or not port_text:
        raise _invalid_address(value)
    if ":" in host:
        msg = f"IPv6 addresses must use [HOST]:PORT syntax in {value!r}"
        raise argparse.ArgumentTypeError(msg)
    return _Address(host=host, port=_parse_port(port_text))


def _parse_address(value: str) -> _Address:
    if value.startswith("["):
        return _parse_bracketed_address(value)
    return _parse_unbracketed_address(value)


def _format_host(host: str) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if address.version == 6:
        return f"[{host}]"
    return host


def _format_address(host: str, port: int) -> str:
    return f"{_format_host(host)}:{port}"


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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arma3-query-modpack",
        description="Query Arma 3 servers for their modpacks.",
    )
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
    return parser


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _assume_default_port(host: str) -> _ResolvedAddress:
    logger.info("No port specified, assuming port %d", _DEFAULT_QUERY_PORT)
    return _ResolvedAddress(host=host, port=_DEFAULT_QUERY_PORT)


def _select_srv_record(records: Sequence[_SrvRecord]) -> _SrvRecord:
    valid_records: list[_SrvRecord] = []
    service_unavailable = False
    invalid_port: int | None = None
    for record in records:
        if record.port == 0:
            service_unavailable = True
            continue
        if not 1 <= record.port + 1 <= 65535:
            invalid_port = record.port
            continue
        valid_records.append(record)
    if not valid_records:
        if service_unavailable:
            msg = "SRV record indicates service is unavailable"
            raise _ResolutionError(msg)
        msg = f"SRV record returned invalid port {invalid_port}"
        raise _ResolutionError(msg)
    return min(valid_records, key=lambda record: (record.priority, -record.weight))


async def _resolve_address(
    address: _Address,
    resolver: _Resolver,
) -> _ResolvedAddress:
    if address.port is not None:
        return _ResolvedAddress(host=address.host, port=address.port)
    if _is_ip_address(address.host):
        logger.debug("Skipping SRV lookup for IP address %s", address.host)
        return _assume_default_port(address.host)

    qname = f"_arma3._udp.{address.host}"
    logger.debug("Resolving SRV record for %s", qname)
    try:
        answers = await resolver.resolve(qname, "SRV", lifetime=_DNS_TIMEOUT)
    except NXDOMAIN, NoAnswer:
        return _assume_default_port(address.host)
    records = list(answers)
    if not records:
        return _assume_default_port(address.host)

    record = _select_srv_record(records)
    host = str(record.target).rstrip(".")
    port = record.port + 1
    logger.info("Resolved SRV record, using query port %d", port)
    logger.debug(
        "Selected SRV target %s:%d (priority %d, weight %d)",
        host,
        port,
        record.priority,
        record.weight,
    )
    return _ResolvedAddress(host=host, port=port)


async def _query_server_data(
    address: _ResolvedAddress,
    timeout_seconds: float,
    client_factory: _ClientFactory,
    *,
    include_info: bool,
) -> _ServerQuery:
    logger.debug(
        "Opening A2S query to %s with timeout %s seconds",
        _format_address(address.host, address.port),
        timeout_seconds,
    )
    async with asyncio.timeout(timeout_seconds):
        async with client_factory(address.host, address.port) as client:
            info = await client.info() if include_info else None
            rules = await client.rules()
    return _ServerQuery(info=info, rules=Arma3Rules.from_rules(rules))


async def _query_server(
    address: _Address,
    timeout_seconds: float,
    client_factory: _ClientFactory,
    resolver: _Resolver,
    *,
    include_info: bool,
) -> _ServerQuery | None:
    try:
        resolved = await _resolve_address(address, resolver)
    except _ResolutionError as e:
        logger.log(
            logging.ERROR,
            "Failed to resolve SRV record for %s: %s",
            _format_host(address.host),
            e,
        )
        logger.debug("SRV resolution failure details", exc_info=True)
        return None
    except Exception as e:
        logger.log(
            logging.ERROR,
            "Failed to resolve SRV record for %s: %s: %s",
            _format_host(address.host),
            type(e).__name__,
            e,
        )
        logger.debug("SRV resolution failure details", exc_info=True)
        return None

    display = _format_address(address.host, resolved.port)
    logger.info("Querying %s", display)
    try:
        return await _query_server_data(
            resolved,
            timeout_seconds,
            client_factory,
            include_info=include_info,
        )
    except Exception as e:
        logger.log(
            logging.ERROR,
            "Failed to query %s: %s: %s",
            display,
            type(e).__name__,
            e,
        )
        logger.debug("Query failure details", exc_info=True)
        return None


def _format_plain(modpack: Modpack) -> str:
    lines = []
    for entry in modpack.entries:
        if isinstance(entry, CreatorDlc):
            name = resolve_dlc_name(entry.steam_id)
            lines.append(f"{entry.steam_id:<10} (DLC) {name}")
        else:
            lines.append(f"{entry.steam_id:<10} {entry.name}")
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


def _log_omitted_dlc(steam_id: int) -> None:
    logger.info(
        "Omitted DLC %d (%s)",
        steam_id,
        resolve_dlc_name(steam_id),
    )


def _log_a3ulml_omitted(entries: Iterable[A3ulmlOmittedEntry]) -> None:
    for entry in entries:
        if isinstance(entry, A3ulmlOmittedDlc):
            _log_omitted_dlc(entry.steam_id)
        else:
            logger.warning(
                "Omitted mod '%s' with undefined Steam ID (0)",
                entry.name,
            )


def _warn_undefined_steam_ids(rules: Arma3Rules) -> None:
    for mod in rules.mods:
        if mod.steam_id == 0:
            logger.warning("Mod '%s' has an undefined Steam ID (0)", mod.name)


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
            fmt="{levelname:<8} > {message}",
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
    resolver: _Resolver = _RESOLVER,
) -> int:
    """Run the command line interface and return the exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    _setup_logging(verbose=args.verbose)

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
    _warn_undefined_steam_ids(rules)
    if rules.mods:
        logger.info("Server requires %d mod entries", len(rules.mods))
    else:
        logger.info("Server requires no mods")

    if output_format == "plain":
        output = _format_plain(modpack)
        if output:
            print(output, end="", flush=True)
    elif output_format == "rich":
        assert query.info is not None
        Console().print(_format_rich(query.info, modpack))
    elif output_format == "html":
        html_preset = format_html_preset(modpack)
        _emit_preset(html_preset.content, "html")
        for steam_id in html_preset.omitted_dlcs:
            _log_omitted_dlc(steam_id)
    else:
        a3ulml_preset = format_a3ulml(modpack)
        _emit_preset(a3ulml_preset.content, "json")
        _log_a3ulml_omitted(a3ulml_preset.omitted)
    return 0
