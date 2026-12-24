"""Parse and format Arma 3 server addresses."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

__all__ = (
    "DEFAULT_QUERY_PORT",
    "Address",
    "AddressError",
    "ResolvedAddress",
)

DEFAULT_QUERY_PORT = 2303


class AddressError(ValueError):
    """A server address is invalid."""


@dataclass(frozen=True, slots=True)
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

    def __str__(self) -> str:
        """Format the address for display."""
        if self.port is None:
            return _format_host(self.host)
        return f"{_format_host(self.host)}:{self.port}"


@dataclass(frozen=True, slots=True)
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


def _format_host(host: str) -> str:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if address.version == 6:
        return f"[{host}]"
    return host
