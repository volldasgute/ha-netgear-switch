"""Fixtures."""

import pytest

from .fake_switch import FakeSwitch, switch_mib


@pytest.fixture(autouse=True)
def _custom_integrations(request):
    if "hass" in request.fixturenames:
        request.getfixturevalue("enable_custom_integrations")


@pytest.fixture
def switch(socket_enabled):
    """A running fake switch."""
    fake = FakeSwitch(switch_mib())
    yield fake
    fake.stop()
