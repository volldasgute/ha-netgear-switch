"""Turn raw SNMP tables into switch data. No Home Assistant or pysnmp imports."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import re

# Scalars
SYS_DESCR = "1.3.6.1.2.1.1.1.0"
SYS_OBJECT_ID = "1.3.6.1.2.1.1.2.0"
SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
SYS_NAME = "1.3.6.1.2.1.1.5.0"
BRIDGE_ADDRESS = "1.3.6.1.2.1.17.1.1.0"

# IF-MIB columns
IF_DESCR = "1.3.6.1.2.1.2.2.1.2"
IF_TYPE = "1.3.6.1.2.1.2.2.1.3"
IF_OPER_STATUS = "1.3.6.1.2.1.2.2.1.8"
IF_NAME = "1.3.6.1.2.1.31.1.1.1.1"
IF_HC_IN = "1.3.6.1.2.1.31.1.1.1.6"
IF_HC_OUT = "1.3.6.1.2.1.31.1.1.1.10"
IF_HIGH_SPEED = "1.3.6.1.2.1.31.1.1.1.15"
IF_ALIAS = "1.3.6.1.2.1.31.1.1.1.18"

# ENTITY-MIB
ENT_SOFTWARE_REV = "1.3.6.1.2.1.47.1.1.1.1.10"

# POWER-ETHERNET-MIB (RFC 3621), index: group.port
POE_DETECTION = "1.3.6.1.2.1.105.1.1.1.6"
POE_MAIN_BUDGET = "1.3.6.1.2.1.105.1.3.1.1.2"
POE_MAIN_USAGE = "1.3.6.1.2.1.105.1.3.1.1.4"

# NETGEAR-POWER-ETHERNET-MIB agentPethOutputPower (mW). The second one is the
# same table below the smart switch branch. Many smart switches have neither.
POE_PORT_POWER_CANDIDATES = (
    "1.3.6.1.4.1.4526.10.15.1.1.1.2",
    "1.3.6.1.4.1.4526.11.15.1.1.1.2",
)

ETHERNET_TYPES = {6, 117}
POE_STATES = {
    1: "disabled",
    2: "searching",
    3: "delivering",
    4: "fault",
    5: "test",
    6: "other_fault",
}

type Value = int | bytes | str
type Table = Mapping[tuple[int, ...], Value]


@dataclass(frozen=True, slots=True)
class PortInfo:
    """Static description of a front panel port."""

    number: int
    if_index: int
    name: str
    alias: str

    @property
    def label(self) -> str:
        """Port number, plus the description configured on the switch."""
        return f"{self.number} ({self.alias})" if self.alias else str(self.number)


@dataclass(frozen=True, slots=True)
class SwitchInfo:
    """Static description of a switch."""

    model: str
    name: str
    firmware: str | None
    mac: str | None
    ports: tuple[PortInfo, ...]


@dataclass(slots=True)
class PortState:
    """Values of one port from one poll."""

    link: bool | None = None
    speed: int | None = None
    rx_bytes: int | None = None
    tx_bytes: int | None = None
    rx_rate: float | None = None
    tx_rate: float | None = None
    poe_status: str | None = None
    poe_power: float | None = None


@dataclass(slots=True)
class SwitchState:
    """Values of the switch from one poll."""

    taken_at: float
    uptime: float | None = None
    poe_budget: int | None = None
    poe_usage: int | None = None
    ports: dict[int, PortState] = field(default_factory=dict)


def as_text(value: Value | None) -> str:
    """Decode an SNMP string."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return str(value).replace("\x00", "").strip()


def as_int(value: Value | None) -> int | None:
    """Return an integer, or None for anything else."""
    return value if isinstance(value, int) else None


def as_mac(value: Value | None) -> str | None:
    """Format a six byte hardware address."""
    if not isinstance(value, bytes) or len(value) != 6 or not any(value):
        return None
    return ":".join(f"{byte:02x}" for byte in value)


def parse_model(sys_descr: str) -> str | None:
    """Find a Netgear model number such as GS724TPv2."""
    match = re.search(r"\b((?:GS|GSM|XS|MS|JGS|FS|XSM)\d{3}[A-Z]*(?:v\d)?)", sys_descr)
    return match[1] if match else None


def build_ports(types: Table, names: Table, descrs: Table, aliases: Table) -> tuple[PortInfo, ...]:
    """Pick the physical ports and number them in interface order."""
    ports: list[PortInfo] = []
    for index in sorted(types):
        if as_int(types[index]) not in ETHERNET_TYPES:
            continue
        name = as_text(names.get(index)) or as_text(descrs.get(index))
        if re.search(r"cpu|vlan|lag|loopback|tunnel", name, re.IGNORECASE):
            continue
        ports.append(
            PortInfo(len(ports) + 1, index[0], name, as_text(aliases.get(index)))
        )
    return tuple(ports)


def first_text(table: Table) -> str | None:
    """Return the first non-empty string of a column."""
    return next((text for key in sorted(table) if (text := as_text(table[key]))), None)


def _rate(new: int | None, old: int | None, seconds: float) -> float | None:
    """Return Mbit/s, or None when the counter was reset."""
    if new is None or old is None or seconds <= 0 or new < old:
        return None
    return round((new - old) * 8 / seconds / 1_000_000, 2)


def build_state(
    info: SwitchInfo,
    taken_at: float,
    uptime_ticks: int | None,
    tables: Mapping[str, Table],
    port_power_oid: str | None,
    previous: SwitchState | None,
) -> SwitchState:
    """Combine the polled tables into one state."""

    def column(oid: str | None) -> Table:
        return tables.get(oid, {}) if oid else {}

    budgets = [v for v in map(as_int, column(POE_MAIN_BUDGET).values()) if v is not None]
    usages = [v for v in map(as_int, column(POE_MAIN_USAGE).values()) if v is not None]
    state = SwitchState(
        taken_at=taken_at,
        uptime=None if uptime_ticks is None else uptime_ticks / 100,
        poe_budget=sum(budgets) if budgets else None,
        poe_usage=sum(usages) if usages else None,
    )
    for port in info.ports:
        key = (port.if_index,)
        oper = as_int(column(IF_OPER_STATUS).get(key))
        link = None if oper is None else oper == 1
        current = PortState(
            link=link,
            speed=as_int(column(IF_HIGH_SPEED).get(key)) if link else (None if link is None else 0),
            rx_bytes=as_int(column(IF_HC_IN).get(key)),
            tx_bytes=as_int(column(IF_HC_OUT).get(key)),
        )
        # PoE tables are indexed by unit and front panel port, not by ifIndex.
        detection = as_int(column(POE_DETECTION).get((1, port.number)))
        current.poe_status = POE_STATES.get(detection) if detection is not None else None
        power = as_int(column(port_power_oid).get((1, port.number)))
        current.poe_power = None if power is None else round(power / 1000, 1)
        if previous and (old := previous.ports.get(port.number)):
            seconds = taken_at - previous.taken_at
            current.rx_rate = _rate(current.rx_bytes, old.rx_bytes, seconds)
            current.tx_rate = _rate(current.tx_bytes, old.tx_bytes, seconds)
        state.ports[port.number] = current
    return state
