"""Constants for the DS8100 scanner integration."""

from enum import StrEnum

DOMAIN = "ds8100"

# BLE Service UUIDs
SERVICE_UUID_PRIMARY = "0000fff0-0000-1000-8000-00805f9b34fb"
SERVICE_UUID_ALT = "0000ff00-0000-1000-8000-00805f9b34fb"

# BLE Characteristic UUIDs - Primary service
CHAR_UUID_NOTIFY = "0000fff1-0000-1000-8000-00805f9b34fb"
CHAR_UUID_WRITE = "0000fff2-0000-1000-8000-00805f9b34fb"

# BLE Characteristic UUIDs - Alternate service
CHAR_UUID_NOTIFY_ALT = "0000ff01-0000-1000-8000-00805f9b34fb"
CHAR_UUID_WRITE_ALT = "0000ff02-0000-1000-8000-00805f9b34fb"

# Protocol constants
STX = 0x02  # Start of transmission
ETX = 0x03  # End of transmission
SOC = 0x0A  # Start of command header

# Heartbeat detection
HEARTBEAT_BYTE = 0x0B

# The packet length field is one byte and includes 4 bytes of overhead
MAX_COMMAND_LENGTH = 0xFF - 4

# Commands
CMD_GET_VERSION = "$SW#VER"
CMD_GET_BATTERY = "%BAT_VOL#"
CMD_GET_SLEEP_TIME = "$RF#ST"
CMD_TRIGGER_SCAN = "%SCANTM#3#"  # 3 second scan
CMD_RFID_MODE_BARCODE = "%RFIDMD#0"
CMD_RFID_MODE_RFID = "%RFIDMD#1"
CMD_RFID_MODE_BOTH = "%RFIDMD#2"


# Scan mode enum (RFID/Barcode mode selection)
class ScanMode(StrEnum):
    """Scan mode options for the DS8100 scanner."""

    BARCODE_ONLY = "barcode_only"
    RFID_ONLY = "rfid_only"
    BOTH = "both"


# Scan mode options: (display_name -> (command, enum_value))
SCAN_MODE_OPTIONS = {
    "Barcode Only": (CMD_RFID_MODE_BARCODE, ScanMode.BARCODE_ONLY),
    "RFID Only": (CMD_RFID_MODE_RFID, ScanMode.RFID_ONLY),
    "Both": (CMD_RFID_MODE_BOTH, ScanMode.BOTH),
}

# Vibration motor commands
CMD_VIBRATION_OFF = "$MOTO#0"
CMD_VIBRATION_ON = "$MOTO#1"

# ID Prefix commands (UID:/COD: prefix for distinguishing RFID vs barcode)
CMD_ID_PREFIX_DISABLE = "%RFIDFMT#HI0"
CMD_ID_PREFIX_ENABLE = "%RFIDFMT#HI1"

# General prefix/suffix commands
CMD_DATA_CLEAR_FORMAT = "$DATA#0"
CMD_DATA_ENABLE_SUFFIX = "$DATA#1"
CMD_DATA_ENABLE_PREFIX = "$DATA#2"

# ID Prefix options
ID_PREFIX_DISABLED = "Disabled"
ID_PREFIX_ENABLED = "Enabled (UID:/COD:)"
ID_PREFIX_OPTIONS = {
    ID_PREFIX_DISABLED: CMD_ID_PREFIX_DISABLE,
    ID_PREFIX_ENABLED: CMD_ID_PREFIX_ENABLE,
}

# Sleep time options: (display_name, command, response_value)
SLEEP_TIME_OPTIONS = {
    "1 min": ("$RF#ST02", "1min"),
    "3 min": ("$RF#ST06", "3min"),
    "5 min": ("$RF#ST10", "5min"),
    "10 min": ("$RF#ST20", "10min"),
    "30 min": ("$RF#ST60", "30min"),
    "60 min": ("$RF#ST<0", "60min"),
    "120 min": ("$RF#STH0", "120min"),
    "Never": ("$RF#ST00", "Never"),
}

# Reverse lookup: response_value -> display_name
SLEEP_TIME_RESPONSE_MAP = {v[1]: k for k, v in SLEEP_TIME_OPTIONS.items()}

# Event types
EVENT_BARCODE_SCANNED = f"{DOMAIN}_barcode_scanned"
EVENT_RFID_SCANNED = f"{DOMAIN}_rfid_scanned"

# Config options
CONF_DECODE_PREFIX = "decode_prefix"
CONF_FIRE_HA_TAG_EVENTS = "fire_ha_tag_events"

# Scan type prefixes
PREFIX_NFC = "UID:"
PREFIX_BARCODE = "COD:"

# Scan types
SCAN_TYPE_NFC = "NFC"
SCAN_TYPE_BARCODE = "Barcode"
SCAN_TYPE_UNKNOWN = "Unknown"

# Beep command format: $BUZZ#Bn where n is the beep code character
CMD_BEEP_PREFIX = "$BUZZ#B"

# Beep patterns: name -> command byte (0x30-0x4A)
BEEP_PATTERNS = {
    "1_high_short": 0x30,      # '0'
    "2_high_short": 0x31,      # '1'
    "3_high_short": 0x32,      # '2'
    "4_high_short": 0x33,      # '3'
    "5_high_short": 0x34,      # '4'
    "1_low_short": 0x35,       # '5'
    "2_low_short": 0x36,       # '6'
    "3_low_short": 0x37,       # '7'
    "4_low_short": 0x38,       # '8'
    "5_low_short": 0x39,       # '9'
    "1_high_long": 0x3A,       # ':'
    "2_high_long": 0x3B,       # ';'
    "3_high_long": 0x3C,       # '<'
    "4_high_long": 0x3D,       # '='
    "5_high_long": 0x3E,       # '>'
    "1_low_long": 0x3F,        # '?'
    "2_low_long": 0x40,        # '@'
    "3_low_long": 0x41,        # 'A'
    "4_low_long": 0x42,        # 'B'
    "5_low_long": 0x43,        # 'C'
    "fast_warble": 0x44,       # 'D'
    "slow_warble": 0x45,       # 'E'
    "high_low": 0x46,          # 'F'
    "low_high": 0x47,          # 'G'
    "high_low_high": 0x48,     # 'H'
    "low_high_low": 0x49,      # 'I'
    "high_high_low_low": 0x4A, # 'J'
}

# Service constants
SERVICE_BEEP = "beep"
SERVICE_SEND_COMMAND = "send_command"
ATTR_PATTERN = "pattern"
ATTR_COMMAND = "command"
ATTR_FRAMED = "framed"
