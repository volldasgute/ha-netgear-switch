"""A small SNMPv2c agent that answers like a GS724TPv2 would.

The values are made up from the MIB definitions, not recorded from a switch.
"""

from __future__ import annotations

import socket
import threading

NULL, NO_OBJECT, END_OF_VIEW = (0x05, b""), (0x80, b""), (0x82, b"")


def oid(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def tlv(tag: int, body: bytes) -> bytes:
    if len(body) < 128:
        return bytes([tag, len(body)]) + body
    size = len(body).to_bytes((len(body).bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(size)]) + size + body


def number(value: int, tag: int = 0x02) -> tuple[int, bytes]:
    return tag, value.to_bytes(value.bit_length() // 8 + 1, "big", signed=True)


def text(value: str | bytes) -> tuple[int, bytes]:
    return 0x04, value.encode() if isinstance(value, str) else value


def encode_oid(parts: tuple[int, ...]) -> bytes:
    out = bytearray([parts[0] * 40 + parts[1]])
    for part in parts[2:]:
        chunk = [part & 0x7F]
        while part := part >> 7:
            chunk.append(0x80 | part & 0x7F)
        out += bytes(reversed(chunk))
    return tlv(0x06, bytes(out))


def decode_oid(body: bytes) -> tuple[int, ...]:
    parts, value = [body[0] // 40, body[0] % 40], 0
    for byte in body[1:]:
        value = value << 7 | byte & 0x7F
        if not byte & 0x80:
            parts.append(value)
            value = 0
    return tuple(parts)


def read(data: bytes) -> tuple[int, bytes, bytes]:
    """Split off the first element: tag, body, rest."""
    size, start = data[1], 2
    if size & 0x80:
        start += size & 0x7F
        size = int.from_bytes(data[2:start], "big")
    return data[0], data[start : start + size], data[start + size :]


def switch_mib(port_power: bool = False) -> dict[tuple[int, ...], tuple[int, bytes]]:
    """26 ports, one LAG, one VLAN and the CPU interface."""
    mib = {
        "1.3.6.1.2.1.1.1.0": text("GS724TPv2 24-Port Gigabit PoE+ Smart Switch"),
        "1.3.6.1.2.1.1.3.0": number(8_640_000, 0x43),
        "1.3.6.1.2.1.1.5.0": text("keller-switch"),
        "1.3.6.1.2.1.17.1.1.0": text(bytes.fromhex("020000000001")),
        "1.3.6.1.2.1.47.1.1.1.1.10.1": text("2.0.8.21"),
        "1.3.6.1.2.1.105.1.3.1.1.2.1": number(190, 0x42),
        "1.3.6.1.2.1.105.1.3.1.1.4.1": number(16, 0x42),
    }
    rows = [(i, f"g{i}", 6) for i in range(1, 27)]
    rows += [(50, "CPU Interface", 6), (60, "lag 1", 161), (100, "vlan1", 135)]
    for index, name, kind in rows:
        up = index in (1, 2, 26)
        mib |= {
            f"1.3.6.1.2.1.2.2.1.2.{index}": text(name),
            f"1.3.6.1.2.1.2.2.1.3.{index}": number(kind),
            f"1.3.6.1.2.1.2.2.1.8.{index}": number(1 if up else 2),
            f"1.3.6.1.2.1.31.1.1.1.1.{index}": text(name),
            f"1.3.6.1.2.1.31.1.1.1.6.{index}": number(5_000_000_000 * index, 0x46),
            f"1.3.6.1.2.1.31.1.1.1.10.{index}": number(1_000 * index, 0x46),
            f"1.3.6.1.2.1.31.1.1.1.15.{index}": number(1000, 0x42),
            f"1.3.6.1.2.1.31.1.1.1.18.{index}": text("Kamera" if index == 2 else ""),
        }
    for port in range(1, 25):
        mib[f"1.3.6.1.2.1.105.1.1.1.6.1.{port}"] = number(3 if port == 2 else 2)
        if port_power:
            mib[f"1.3.6.1.4.1.4526.11.15.1.1.1.2.1.{port}"] = number(
                4700 if port == 2 else 0, 0x42
            )
    return {oid(key): value for key, value in mib.items()}


class FakeSwitch:
    """Serve a MIB on a local UDP port and record the request types."""

    def __init__(self, mib: dict[tuple[int, ...], tuple[int, bytes]]) -> None:
        self.mib = mib
        self.community = b"lesen"
        self.request_tags: set[int] = set()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.bind(("127.0.0.1", 0))
        self.port: int = self._socket.getsockname()[1]
        self._running = True
        self._thread = threading.Thread(target=self._serve)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        self._socket.sendto(b"", ("127.0.0.1", self.port))
        self._thread.join()
        self._socket.close()

    def _serve(self) -> None:
        while True:
            data, sender = self._socket.recvfrom(65535)
            if not self._running:
                return
            if answer := self.answer(data):
                self._socket.sendto(answer, sender)

    def _next(self, current: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, bytes]]:
        later = [key for key in self.mib if key > current]
        return (min(later), self.mib[min(later)]) if later else (current, END_OF_VIEW)

    def answer(self, data: bytes) -> bytes | None:
        _, message, _ = read(data)
        _, _, message = read(message)
        _, community, message = read(message)
        if community != self.community:
            return None  # Real switches stay silent, too.
        tag, pdu, _ = read(message)
        self.request_tags.add(tag)
        _, request_id, pdu = read(pdu)
        _, _, pdu = read(pdu)
        _, repetitions, pdu = read(pdu)
        _, binds, _ = read(pdu)
        wanted = []
        while binds:
            _, bind, binds = read(binds)
            wanted.append(decode_oid(read(bind)[1]))
        found = []
        if tag == 0xA0:
            found = [(key, self.mib.get(key, NO_OBJECT)) for key in wanted]
        elif tag == 0xA5:
            for key in wanted:
                for _ in range(int.from_bytes(repetitions, "big")):
                    key, value = self._next(key)
                    found.append((key, value))
        body = b"".join(
            tlv(0x30, encode_oid(key) + tlv(*value)) for key, value in found
        )
        zero = tlv(0x02, b"\0")
        response = tlv(0xA2, tlv(0x02, request_id) + zero + zero + tlv(0x30, body))
        return tlv(0x30, tlv(0x02, b"\1") + tlv(0x04, community) + response)
