"""Tests for the parsing. They run without Home Assistant and pysnmp."""

import importlib.util
from pathlib import Path
import sys

PATH = Path(__file__).parents[1] / "custom_components/netgear_smart_switch/model.py"
spec = importlib.util.spec_from_file_location("switch_model", PATH)
m = importlib.util.module_from_spec(spec)
sys.modules["switch_model"] = m
spec.loader.exec_module(m)


def info(first_index=1):
    indexes = range(first_index, first_index + 3)
    return m.SwitchInfo(
        "GS724TPv2", "", None, None,
        m.build_ports({(i,): 6 for i in indexes}, {(i,): f"g{i}".encode() for i in indexes}, {}, {}),
    )


def test_model_number():
    assert m.parse_model("GS724TPv2 24-Port Gigabit") == "GS724TPv2"
    assert m.parse_model("NETGEAR GS728TPP, 1.0") == "GS728TPP"
    assert m.parse_model("Linux router") is None


def test_only_front_ports():
    types = {(1,): 6, (2,): 117, (3,): 6, (4,): 161, (5,): 135}
    names = {(1,): b"g1", (2,): b"g2", (3,): b"CPU Interface"}
    ports = m.build_ports(types, names, {}, {(2,): b"Kamera "})
    assert [p.label for p in ports] == ["1", "2 (Kamera)"]


def test_rates_and_counter_reset():
    def poll(at, rx, previous):
        tables = {m.IF_HC_IN: {(1,): rx}, m.IF_OPER_STATUS: {(1,): 1}}
        return m.build_state(info(), at, 100, tables, None, previous)

    first = poll(0.0, 1_000_000, None)
    assert first.ports[1].rx_rate is None
    second = poll(10.0, 2_250_000, first)
    assert second.ports[1].rx_rate == 1.0
    assert poll(20.0, 5, second).ports[1].rx_rate is None


def test_poe_uses_port_number_not_ifindex():
    tables = {m.POE_DETECTION: {(1, 2): 3}, "p": {(1, 2): 4700}}
    state = m.build_state(info(49), 0.0, None, tables, "p", None)
    assert state.ports[2].poe_status == "delivering"
    assert state.ports[2].poe_power == 4.7
    assert state.ports[1].poe_status is None


def test_missing_link_state_is_unknown():
    state = m.build_state(info(), 0.0, None, {}, None, None)
    assert state.ports[1].link is None and state.ports[1].speed is None


def test_mac():
    assert m.as_mac(bytes.fromhex("020000000001")) == "02:00:00:00:00:01"
    assert m.as_mac(bytes(6)) is None
