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
    port: int


def _parse_address(value: str) -> _Address:
    if value.startswith("["):
        host, sep, port_text = value[1:].partition("]:")
        if not sep or not host or not port_text:
            msg = f"invalid address {value!r}; expected HOST:PORT or [IPv6]:PORT"
            raise argparse.ArgumentTypeError(msg)
        try:
            address = ipaddress.ip_address(host)
        except ValueError as e:
            msg = f"invalid IPv6 address in {value!r}"
            raise argparse.ArgumentTypeError(msg) from e
        if address.version != 6:
            msg = f"bracketed host must be an IPv6 address in {value!r}"
            raise argparse.ArgumentTypeError(msg)
        host = str(address)
    else:
        host, sep, port_text = value.rpartition(":")
        if not sep or not host or not port_text:
            msg = f"invalid address {value!r}; expected HOST:PORT or [IPv6]:PORT"
            raise argparse.ArgumentTypeError(msg)
        if ":" in host:
            msg = f"IPv6 addresses must use [HOST]:PORT syntax in {value!r}"
            raise argparse.ArgumentTypeError(msg)

    if not port_text.isascii() or not port_text.isdigit():
        msg = f"invalid port {port_text!r}; expected an integer from 1 to 65535"
        raise argparse.ArgumentTypeError(msg)

    port = int(port_text)
    if not 1 <= port <= 65535:
        msg = f"invalid port {port!r}; expected an integer from 1 to 65535"
        raise argparse.ArgumentTypeError(msg)

    return _Address(host=host, port=port)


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
        metavar="HOST:PORT",
        type=_parse_address,
        help="server address; use [IPv6]:PORT for IPv6 hosts",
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


async def _query_rules(
    address: _Address,
    timeout_seconds: float,
    client_factory: _ClientFactory,
) -> Arma3Rules:
    logger.debug(
        "Opening A2S query to %s:%d with timeout %s seconds",
        address.host,
        address.port,
        timeout_seconds,
    )
    async with asyncio.timeout(timeout_seconds):
        async with client_factory(address.host, address.port) as client:
            rules = await client.rules()
    return Arma3Rules.from_rules(rules)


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

    logger.info("Querying %s:%d", args.address.host, args.address.port)
    try:
        rules = asyncio.run(_query_rules(args.address, args.timeout, client_factory))
    except Exception as e:
        logger.log(
            logging.ERROR,
            "Failed to query %s:%d: %s: %s",
            args.address.host,
            args.address.port,
            type(e).__name__,
            e,
        )
        logger.debug("Query failure details", exc_info=True)
        return 1

    output = _format_plain(rules)
    if output:
        logger.info("Server requires %d mod entries", len(rules.mods))
        sys.stdout.write(output)
    else:
        logger.info("Server requires no mods")
    return 0
