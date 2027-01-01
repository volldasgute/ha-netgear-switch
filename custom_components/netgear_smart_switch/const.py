"""Constants for the Netgear Smart Switch integration."""

from datetime import timedelta

DOMAIN = "netgear_smart_switch"
MANUFACTURER = "NETGEAR"

CONF_SNMP_VERSION = "snmp_version"
CONF_COMMUNITY = "community"
CONF_AUTH_PROTOCOL = "auth_protocol"
CONF_AUTH_KEY = "auth_key"
CONF_PRIV_PROTOCOL = "priv_protocol"
CONF_PRIV_KEY = "priv_key"
CONF_SHOW_PANEL = "show_panel"

VERSION_2C = "2c"
VERSION_3 = "3"

DEFAULT_PORT = 161
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 3600

# The boot time is derived from "now minus uptime" and jitters a little.
BOOT_TIME_TOLERANCE = timedelta(minutes=2)
