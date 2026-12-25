"""Parse, format, and resolve Arma 3 server addresses."""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Generator, Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from dns.resolver import NXDOMAIN, NoAnswer

__all__ = (
    "DEFAULT_QUERY_PORT",
    "Address",
    "AddressError",
    "ResolutionError",
    "ResolvedAddress",
    "Resolver",
    "SrvRecord",
)

log = logging.getLogger(__name__)

DEFAULT_QUERY_PORT = 2303
_DNS_TIMEOUT = 3.0


class AddressError(ValueError):
    """A server address is invalid."""


class ResolutionError(Exception):
    """A server address could not be resolved from SRV records."""


class SrvRecord(Protocol):
    """An SRV answer returned by a DNS resolver."""

    @property
    def priority(self) -> int:
        """Return the SRV record priority."""
        ...

    @property
    def weight(self) -> int:
        """Return the SRV record weight."""
        ...

    @property
    def port(self) -> int:
        """Return the SRV record game port."""
        ...

    @property
    def target(self) -> object:
        """Return the SRV record target host."""
        ...


class Resolver(Protocol):
    """A DNS resolver that can look up SRV records."""

    async def resolve(
        self,
        qname: str,
        rdtype: str,
        *,
        lifetime: float,
    ) -> Iterable[SrvRecord]:
        """Resolve an SRV query within the given lifetime in seconds."""
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class Address:
    """A server address with an optional query port."""

    host: str
    port: int | None = None

    @classmethod
    def parse(cls, value: str) -> Address:
        """Parse HOST[:PORT] or [IPv6][:PORT]."""
        if value.startswith("["):
            return _parse_bracketed_address(value)
        return _parse_unbracketed_address(value)

    async def resolve(self, resolver: Resolver) -> ResolvedAddress:
        """Resolve the query port, using SRV records for host-only names."""
        if self.port is not None:
            return ResolvedAddress(host=self.host, port=self.port)
        if _is_ip_address(self.host):
            log.debug("Skipping SRV lookup for IP address %s", self.host)
            return _assume_default_port(self.host)

        qname = f"_arma3._udp.{self.host}"
        log.debug("Resolving SRV record for %s", qname)

        try:
            answers = await resolver.resolve(qname, "SRV", lifetime=_DNS_TIMEOUT)
        except (NXDOMAIN, NoAnswer):
            return _assume_default_port(self.host)

        records = list(answers)

        if not records:
            return _assume_default_port(self.host)

        record = _select_srv_record(records)
        host = str(record.target).rstrip(".")
        port = record.port + 1
        log.info("Resolved SRV record, using query port %d", port)
        log.debug(
            "Selected SRV target %s:%d (priority %d, weight %d)",
            host,
            port,
            record.priority,
            record.weight,
        )

        return ResolvedAddress(host=host, port=port)

    def __str__(self) -> str:
        """Format the address for display."""
        if self.port is None:
            return _format_host(self.host)
        return f"{_format_host(self.host)}:{self.port}"


@dataclass(frozen=True, slots=True, kw_only=True)
class ResolvedAddress:
    """A server address with a resolved query port."""

    host: str
    port: int

    def __str__(self) -> str:
        """Format the resolved address for display."""
        return f"{_format_host(self.host)}:{self.port}"


def _parse_port(port_text: str) -> int:
    if not port_text.isascii() or not port_text.isdigit():
        msg = f"invalid port {port_text!r}; expected an integer from 1 to 65535"
        raise AddressError(msg)

    port = int(port_text)

    if not 1 <= port <= 65535:
        msg = f"invalid port {port!r}; expected an integer from 1 to 65535"
        raise AddressError(msg)
    return port


def _invalid_address(value: str) -> AddressError:
    return AddressError(
        f"invalid address {value!r}; expected HOST[:PORT] or [IPv6][:PORT]",
    )


def _parse_bracketed_address(value: str) -> Address:
    host, sep, rest = value[1:].partition("]")

    if not sep or not host:
        raise _invalid_address(value)

    try:
        address = ipaddress.ip_address(host)
    except ValueError as e:
        msg = f"invalid IPv6 address in {value!r}"
        raise AddressError(msg) from e

    if address.version != 6:
        msg = f"bracketed host must be an IPv6 address in {value!r}"
        raise AddressError(msg)

    host = str(address)

    if not rest:
        return Address(host=host, port=None)
    if not rest.startswith(":") or not rest[1:]:
        raise _invalid_address(value)
    return Address(host=host, port=_parse_port(rest[1:]))


def _parse_unbracketed_address(value: str) -> Address:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        pass
    else:
        return Address(host=str(address), port=None)

    host, sep, port_text = value.rpartition(":")

    if not sep:
        if not value:
            raise _invalid_address(value)
        return Address(host=value, port=None)
    if not host or not port_text:
        raise _invalid_address(value)
    if ":" in host:
        msg = f"IPv6 addresses must use [HOST]:PORT syntax in {value!r}"
        raise AddressError(msg)
    return Address(host=host, port=_parse_port(port_text))


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _assume_default_port(host: str) -> ResolvedAddress:
    log.info("No port specified, assuming port %d", DEFAULT_QUERY_PORT)

    return ResolvedAddress(host=host, port=DEFAULT_QUERY_PORT)


def _iter_valid_srv_records(
    records: Iterable[SrvRecord],
) -> Generator[SrvRecord]:
    for record in records:
        if record.port == 0:
            continue
        if not 1 <= record.port + 1 <= 65535:
            continue

        yield record


def _select_srv_record(records: Sequence[SrvRecord]) -> SrvRecord:
    valid_records = list(_iter_valid_srv_records(records))

    if not valid_records:
        if any(record.port == 0 for record in records):
            msg = "SRV record indicates service is unavailable"
            raise ResolutionError(msg)

        invalid_port = next(
            (record.port for record in reversed(records) if not 1 <= record.port + 1 <= 65535),
            None,
        )
        msg = f"SRV record returned invalid port {invalid_port}"
        raise ResolutionError(msg)

    return min(valid_records, key=lambda record: (record.priority, -record.weight))


def _format_host(host: str) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host

    if address.version == 6:
        return f"[{host}]"
    return host
