"""Command line interface for querying Arma 3 server modpacks."""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import logging
import math
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, Self

from little_a2s import Arma3Rules, AsyncA2S

from .dlc import resolve_dlc_name

if TYPE_CHECKING:
    from types import TracebackType

    from little_a2s import ClientEventRules

__all__ = ("main",)

logger = logging.getLogger(__name__)

_FORMATS = ("plain", "rich", "html", "a3ulml")
_DEFAULT_TIMEOUT = 3.0
_DEFAULT_QUERY_PORT = 2303


class _A2SClient(Protocol):
    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def rules(self) -> ClientEventRules: ...


type _ClientFactory = Callable[[str, int], _A2SClient]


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
        help="server address (default port for host-only addresses: 2303)",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=_FORMATS,
        default="plain",
        help="output format (default: plain)",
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


async def _resolve_address(address: _Address) -> _ResolvedAddress:
    if address.port is not None:
        return _ResolvedAddress(host=address.host, port=address.port)
    logger.info("No port specified; assuming port %d", _DEFAULT_QUERY_PORT)
    return _ResolvedAddress(host=address.host, port=_DEFAULT_QUERY_PORT)


async def _query_rules(
    address: _ResolvedAddress,
    timeout_seconds: float,
    client_factory: _ClientFactory,
) -> Arma3Rules:
    logger.debug(
        "Opening A2S query to %s with timeout %s seconds",
        _format_address(address.host, address.port),
        timeout_seconds,
    )
    async with asyncio.timeout(timeout_seconds):
        async with client_factory(address.host, address.port) as client:
            rules = await client.rules()
    return Arma3Rules.from_rules(rules)


async def _query_server(
    address: _Address,
    timeout_seconds: float,
    client_factory: _ClientFactory,
) -> Arma3Rules | None:
    resolved = await _resolve_address(address)
    display = _format_address(address.host, resolved.port)
    logger.info("Querying %s", display)
    try:
        return await _query_rules(resolved, timeout_seconds, client_factory)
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


def _format_plain(rules: Arma3Rules) -> str:
    lines = []
    for mod in rules.mods:
        if mod.dlc:
            name = resolve_dlc_name(mod.steam_id)
            lines.append(f"{mod.steam_id:<10} (DLC) {name}")
        else:
            lines.append(f"{mod.steam_id:<10} {mod.name}")
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def main(
    argv: Sequence[str] | None = None,
    *,
    client_factory: _ClientFactory = AsyncA2S.from_addr,
) -> int:
    """Run the command line interface and return the exit code."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
        force=True,
    )

    if args.format != "plain":
        logger.error("Output format %r is not implemented yet", args.format)
        return 1

    rules = asyncio.run(_query_server(args.address, args.timeout, client_factory))
    if rules is None:
        return 1

    output = _format_plain(rules)
    if output:
        logger.info("Server requires %d mod entries", len(rules.mods))
        sys.stdout.write(output)
    else:
        logger.info("Server requires no mods")
    return 0
