"""Read-only SNMP client. It only ever sends GET and GETBULK requests."""

from __future__ import annotations

from dataclasses import dataclass
import time

from pyasn1.error import PyAsn1Error
import pysnmp.hlapi.v3arch.asyncio as hlapi
from pysnmp.error import PySnmpError
from pysnmp.hlapi.v3arch.asyncio.cmdgen import LCD
from pysnmp.proto.rfc1905 import EndOfMibView, NoSuchInstance, NoSuchObject
from pysnmp.smi import view

from . import model as m

TIMEOUT = 3
RETRIES = 1
BULK_SIZE = 25
MAX_ROWS = 5000

AUTH_PROTOCOLS = {
    "sha": "usmHMACSHAAuthProtocol",
    "sha256": "usmHMAC192SHA256AuthProtocol",
    "sha512": "usmHMAC384SHA512AuthProtocol",
    "md5": "usmHMACMD5AuthProtocol",
}
PRIV_PROTOCOLS = {
    "aes128": "usmAesCfb128Protocol",
    "aes256": "usmAesCfb256Protocol",
    "des": "usmDESPrivProtocol",
    "none": "usmNoPrivProtocol",
}
# Class names of the pysnmp error indications, in lower case.
AUTH_ERRORS = {
    "unknownusername",
    "wrongdigest",
    "decryptionerror",
    "unsupportedsecuritylevel",
    "authenticationfailure",
    "authorizationerror",
}

_MISSING = (NoSuchObject, NoSuchInstance, EndOfMibView)


class SwitchError(Exception):
    """The switch did not answer as expected."""


class SwitchAuthError(SwitchError):
    """The switch rejected the credentials."""


class NotASwitchError(SwitchError):
    """The device answered but has no switch ports."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Credentials:
    """SNMP credentials. A community means v2c, a username means v3."""

    community: str | None = None
    username: str | None = None
    auth_protocol: str = "sha"
    auth_key: str | None = None
    priv_protocol: str = "none"
    priv_key: str | None = None

    def build(self) -> hlapi.CommunityData | hlapi.UsmUserData:
        """Create the pysnmp object."""
        if self.community is not None:
            return hlapi.CommunityData(self.community, mpModel=1)
        private = self.priv_protocol != "none" and bool(self.priv_key)
        return hlapi.UsmUserData(
            self.username,
            authKey=self.auth_key,
            privKey=self.priv_key if private else None,
            authProtocol=getattr(hlapi, AUTH_PROTOCOLS[self.auth_protocol]),
            privProtocol=getattr(
                hlapi, PRIV_PROTOCOLS[self.priv_protocol if private else "none"]
            ),
        )


def create_engine() -> hlapi.SnmpEngine:
    """Create an engine and load its MIBs. Blocking, run it in the executor."""
    engine = hlapi.SnmpEngine()
    controller = view.MibViewController(engine.get_mib_builder())
    engine.cache["mibViewController"] = controller
    controller.mibBuilder.load_modules()
    return engine


def _convert(value: object) -> m.Value:
    """Convert a pysnmp value to a plain Python value."""
    try:
        return int(value)  # type: ignore[call-overload,no-any-return]
    except (TypeError, ValueError, PyAsn1Error):
        pass
    if hasattr(value, "asOctets"):
        return bytes(value.asOctets())
    return str(value)


class SwitchClient:
    """Talk to one switch."""

    def __init__(
        self, engine: hlapi.SnmpEngine, host: str, port: int, credentials: Credentials
    ) -> None:
        """Initialize the client."""
        self._engine = engine
        self._address = (host, port)
        self._auth = credentials.build()
        self._target: hlapi.UdpTransportTarget | None = None
        self._port_power_oid: str | None = None
        self._optional: tuple[str, ...] = ()

    def close(self) -> None:
        """Release the sockets."""
        LCD.unconfigure(self._engine, None)
        self._engine.close_dispatcher()

    async def _request(self, oids: list[str], bulk: int = 0) -> list[tuple[str, object]]:
        """Send one GET (bulk=0) or GETBULK request."""
        objects = [hlapi.ObjectType(hlapi.ObjectIdentity(oid)) for oid in oids]
        try:
            if self._target is None:
                self._target = await hlapi.UdpTransportTarget.create(
                    self._address, timeout=TIMEOUT, retries=RETRIES
                )
            args = (self._engine, self._auth, self._target, hlapi.ContextData())
            if bulk:
                result = await hlapi.bulk_cmd(*args, 0, bulk, *objects, lookupMib=False)
            else:
                result = await hlapi.get_cmd(*args, *objects, lookupMib=False)
        except (PySnmpError, PyAsn1Error, OSError) as err:
            raise SwitchError(str(err)) from err
        indication, status, _, binds = result
        if indication:
            if type(indication).__name__.lower() in AUTH_ERRORS:
                raise SwitchAuthError(str(indication))
            raise SwitchError(str(indication))
        if status:
            raise SwitchError(status.prettyPrint())
        return [(str(bind[0]), bind[1]) for bind in binds]

    async def get(self, *oids: str) -> dict[str, m.Value]:
        """Read scalars. Objects the switch does not know are left out."""
        return {
            oid: _convert(value)
            for oid, value in await self._request(list(oids))
            if not isinstance(value, _MISSING)
        }

    async def walk(self, column: str) -> dict[tuple[int, ...], m.Value]:
        """Read a whole table column, keyed by the row index."""
        prefix = f"{column}."
        rows: dict[tuple[int, ...], m.Value] = {}
        position = column
        while len(rows) < MAX_ROWS:
            binds = await self._request([position], BULK_SIZE)
            if not binds:
                return rows
            for oid, value in binds:
                if not oid.startswith(prefix) or isinstance(value, _MISSING):
                    return rows
                index = tuple(int(part) for part in oid[len(prefix) :].split("."))
                if index in rows:  # A broken agent repeats itself.
                    return rows
                rows[index] = _convert(value)
                position = oid
        return rows

    async def async_discover(self) -> m.SwitchInfo:
        """Read everything that does not change between polls."""
        system = await self.get(m.SYS_DESCR, m.SYS_NAME)
        bridge = await self.get(m.BRIDGE_ADDRESS)
        ports = m.build_ports(
            await self.walk(m.IF_TYPE),
            await self.walk(m.IF_NAME),
            await self.walk(m.IF_DESCR),
            await self.walk(m.IF_ALIAS),
        )
        if not ports:
            raise NotASwitchError("No Ethernet ports found")

        optional = [
            oid
            for oid in (m.POE_DETECTION, m.POE_MAIN_BUDGET, m.POE_MAIN_USAGE)
            if await self.walk(oid)
        ]
        self._port_power_oid = None
        for oid in m.POE_PORT_POWER_CANDIDATES:
            if await self.walk(oid):
                self._port_power_oid = oid
                optional.append(oid)
                break
        self._optional = tuple(optional)

        description = m.as_text(system.get(m.SYS_DESCR))
        software = await self.walk(m.ENT_SOFTWARE_REV)
        return m.SwitchInfo(
            model=m.parse_model(description) or description[:60] or "Switch",
            name=m.as_text(system.get(m.SYS_NAME)),
            firmware=m.first_text(software),
            mac=m.as_mac(bridge.get(m.BRIDGE_ADDRESS)),
            ports=ports,
        )

    async def async_poll(
        self, info: m.SwitchInfo, previous: m.SwitchState | None
    ) -> m.SwitchState:
        """Read all changing values."""
        uptime = m.as_int((await self.get(m.SYS_UPTIME)).get(m.SYS_UPTIME))
        taken_at = time.monotonic()
        columns = (m.IF_HC_IN, m.IF_HC_OUT, m.IF_OPER_STATUS, m.IF_HIGH_SPEED)
        tables = {oid: await self.walk(oid) for oid in (*columns, *self._optional)}
        return m.build_state(
            info, taken_at, uptime, tables, self._port_power_oid, previous
        )
