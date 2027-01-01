"""Run the integration in Home Assistant against the fake switch."""

import socket

from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.netgear_smart_switch import client as c
from custom_components.netgear_smart_switch.const import DOMAIN
from custom_components.netgear_smart_switch.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .fake_switch import switch_mib


async def start(hass, switch, community="lesen"):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {"host": "127.0.0.1", "port": switch.port, "snmp_version": "2c"},
    )
    assert flow["step_id"] == "v2c"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"community": community}
    )
    await hass.async_block_till_done()
    return result


def state(hass, platform, key):
    from homeassistant.helpers import entity_registry as er

    entity_id = er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"02:00:00:00:00:01_{key}"
    )
    return hass.states.get(entity_id) if entity_id else None


async def test_setup_and_unload(hass, switch):
    result = await start(hass, switch)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "keller-switch"
    entry = result["result"]
    assert entry.state is ConfigEntryState.LOADED

    info = entry.runtime_data.info
    assert (info.model, info.firmware, len(info.ports)) == ("GS724TPv2", "2.0.8.21", 26)
    assert state(hass, "binary_sensor", "port1_link").state == "on"
    assert state(hass, "binary_sensor", "port3_link").state == "off"
    link = state(hass, "binary_sensor", "port2_link")
    assert link.attributes["friendly_name"] == "keller-switch Port 2 (Kamera) link"
    assert state(hass, "sensor", "port2_poe_status").state == "delivering"
    assert state(hass, "sensor", "port25_poe_status") is None
    assert state(hass, "sensor", "port2_poe_power") is None
    assert state(hass, "sensor", "ports_up").state == "3"
    assert state(hass, "sensor", "poe_usage").state == "16"

    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(state(hass, "sensor", "port1_rx_rate").state) == 0

    diagnostics = str(await async_get_config_entry_diagnostics(hass, entry))
    for secret in ("lesen", "127.0.0.1", "keller", "Kamera", "02:00:00"):
        assert secret not in diagnostics

    # GET and GETBULK only, never SET.
    assert switch.request_tags == {0xA0, 0xA5}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_port_power_when_available(hass, switch):
    switch.mib = switch_mib(port_power=True)
    await start(hass, switch)
    assert float(state(hass, "sensor", "port2_poe_power").state) == 4.7


async def test_wrong_community_then_right(hass, switch, monkeypatch):
    monkeypatch.setattr(c, "TIMEOUT", 0.2)
    result = await start(hass, switch, "falsch")
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"community": "lesen"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_same_switch_twice(hass, switch):
    await start(hass, switch)
    result = await start(hass, switch)
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize("auth", list(c.AUTH_PROTOCOLS))
@pytest.mark.parametrize("priv", list(c.PRIV_PROTOCOLS))
def test_v3_credentials(auth, priv):
    c.Credentials(
        username="ha",
        auth_protocol=auth,
        auth_key="authentication",
        priv_protocol=priv,
        priv_key="encryption",
    ).build()


@pytest.fixture
async def v3_port(hass, socket_enabled):
    """A pysnmp agent with one SNMPv3 user."""
    from pysnmp.carrier.asyncio.dgram import udp
    from pysnmp.entity import config, engine
    from pysnmp.entity.rfc3413 import cmdrsp, context

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    agent = await hass.async_add_executor_job(engine.SnmpEngine)
    config.add_transport(
        agent,
        udp.DOMAIN_NAME,
        udp.UdpTransport().open_server_mode(("127.0.0.1", port)),
    )
    config.add_v3_user(
        agent,
        "ha",
        config.USM_AUTH_HMAC96_SHA,
        "authentication",
        config.USM_PRIV_CFB128_AES,
        "encryption",
    )
    config.add_vacm_user(agent, 3, "ha", "authPriv", (1, 3, 6), (1, 3, 6))
    snmp_context = context.SnmpContext(agent)
    cmdrsp.GetCommandResponder(agent, snmp_context)
    cmdrsp.BulkCommandResponder(agent, snmp_context)
    yield port
    agent.close_dispatcher()


@pytest.mark.parametrize(
    ("auth_key", "priv_key", "works"),
    [
        ("authentication", "encryption", True),
        ("wrong-password", "encryption", False),
    ],
)
async def test_v3_login(hass, v3_port, auth_key, priv_key, works, monkeypatch):
    monkeypatch.setattr(c, "TIMEOUT", 1)
    engine = await hass.async_add_executor_job(c.create_engine)
    client = c.SwitchClient(
        engine,
        "127.0.0.1",
        v3_port,
        c.Credentials(
            username="ha",
            auth_key=auth_key,
            priv_protocol="aes128",
            priv_key=priv_key,
        ),
    )
    try:
        if works:
            assert await client.get(c.m.SYS_DESCR)
        else:
            with pytest.raises(c.SwitchAuthError):
                await client.get(c.m.SYS_DESCR)
    finally:
        client.close()
