import ipaddress
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

ALWAYS_CLOSED_RANGES = (
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/24",
    "192.0.2.0/24",
    "192.88.99.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "198.51.100.0/24",
    "203.0.113.0/24",
    "224.0.0.0/4",
    "240.0.0.0/4",
)
ALWAYS_CLOSED = (*ALWAYS_CLOSED_RANGES, "@host", "@peers")
VM_GATEWAY = "@host"
_FILTER = "--net-softnet"
_BLOCK = "--net-softnet-block="
_ALLOW = "--net-softnet-allow="


class UnsafeNetworkError(Exception):
    pass


def require_one_address(text: str) -> str:
    try:
        return str(ipaddress.IPv4Address(text))
    except ValueError:
        raise UnsafeNetworkError(
            f"{text!r} is not one address of version 4"
        ) from None


def _block_switches(blocks: Iterable[str]) -> tuple[str, ...]:
    # Tart keeps a single value for this switch, so a repeated switch would
    # drop every rule but one.
    return (_FILTER, _BLOCK + ",".join(blocks))


@dataclass(frozen=True)
class ClosedNetwork:
    blocks: tuple[str, ...]

    @property
    def lifted(self) -> frozenset[str]:
        return frozenset()

    def switches(self) -> tuple[str, ...]:
        return _block_switches(self.blocks)


@dataclass(frozen=True)
class OpenedNetwork:
    """The closed network with a single target opened, for a control run."""

    closed: ClosedNetwork
    target: str
    is_the_vm_gateway: bool = False

    def __post_init__(self) -> None:
        require_one_address(self.target)

    @property
    def lifted(self) -> frozenset[str]:
        own_rule = {f"{self.target}/32"}
        return frozenset(
            own_rule | {VM_GATEWAY} if self.is_the_vm_gateway else own_rule
        )

    def switches(self) -> tuple[str, ...]:
        kept = [rule for rule in self.closed.blocks if rule not in self.lifted]
        return (*_block_switches(kept), f"{_ALLOW}{self.target}/32")


type Network = ClosedNetwork | OpenedNetwork


def closed_network(own: Iterable[str], public_address: str) -> ClosedNetwork:
    own_rules = tuple(own)
    if not own_rules:
        raise UnsafeNetworkError("this Mac has no network address")
    try:
        public_rule = f"{require_one_address(public_address)}/32"
    except UnsafeNetworkError as error:
        raise UnsafeNetworkError(f"no public address: {error}") from None
    return ClosedNetwork(
        tuple(dict.fromkeys((*ALWAYS_CLOSED, *own_rules, public_rule)))
    )


def blocks_in(arguments: Sequence[str]) -> frozenset[str]:
    lists = [word for word in arguments if word.startswith(_BLOCK)]
    if len(lists) != 1:
        raise UnsafeNetworkError("a start needs exactly one list of blocks")
    return frozenset(lists[0].removeprefix(_BLOCK).split(","))


def require_every_block(
    arguments: Sequence[str], lifted: Iterable[str]
) -> None:
    if _FILTER not in arguments:
        raise UnsafeNetworkError("the network filter is off")
    blocked = blocks_in(arguments)
    for rule in ALWAYS_CLOSED:
        if rule not in blocked and rule not in lifted:
            raise UnsafeNetworkError(f"{rule} is not closed")
    allowed = {
        word.removeprefix(_ALLOW)
        for word in arguments
        if word.startswith(_ALLOW)
    }
    if not allowed <= set(lifted):
        raise UnsafeNetworkError("this would allow more than one target")
