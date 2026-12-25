# DS8100 Communication Protocol Reference

Technical documentation for communicating with the Netum DS8100 BLE Barcode/NFC Scanner.

## Bluetooth Modes

The DS8100 supports two Bluetooth communication modes with the same command protocol:

- **BLE Mode** (Bluetooth Low Energy) - Uses GATT characteristics
- **SPP Mode** (Serial Port Profile) - Uses RFCOMM sockets (Classic Bluetooth)

## BLE Connection Details

| Parameter | Value |
|-----------|-------|
| Device Name | `DS RFID barcode scanner` or `RS barcode scanner` |
| Service UUID | `0000FFF0-0000-1000-8000-00805F9B34FB` |
| Notify Characteristic | `0000FFF1-0000-1000-8000-00805F9B34FB` |
| Write Characteristic | `0000FFF2-0000-1000-8000-00805F9B34FB` |

**Alternative UUIDs** (some devices use):

| Service UUID | `0000FF00-0000-1000-8000-00805F9B34FB` |
|--------------|----------------------------------------|
| Notify | `0000FF01-0000-1000-8000-00805F9B34FB` |
| Write | `0000FF02-0000-1000-8000-00805F9B34FB` |

## SPP Connection Details

| Parameter | Value |
|-----------|-------|
| SPP Service UUID | `00001101-0000-1000-8000-00805F9B34FB` |
| Transport | RFCOMM Socket |
| Data Flow | InputStream/OutputStream |

**Note**: SPP mode sends 2-byte keepalive messages (`byte[1] == 0x0B`) that should be filtered out.

## Receiving Data

Scans and command replies arrive as plain text, not in the packet format below. The one reply captured so far, to `%BAT_VOL#`, was `BAT_VOL=4.14V 100%\r`.

Data longer than one BLE notification is split across several, with no length field or end marker. Join the raw bytes until notifications pause, then decode. Do not use CR/LF as an end marker, since barcodes can contain them, and do not decode each notification separately, since a multi-byte character may be split.

## Command Packet Format

Commands are sent as packaged bytes with the following structure (identical for BLE and SPP):

```
[STX] [LENGTH] [HEADER] [PAYLOAD] [CHECKSUM] [ETX]
0x02   1 byte   0x0A    N bytes    2 bytes   0x03
```

| Field | Value | Description |
|-------|-------|-------------|
| STX | `0x02` | Start byte |
| LENGTH | `len(payload) + 4` | Payload length plus header overhead |
| HEADER | `0x0A` | Fixed value |
| PAYLOAD | varies | ASCII command string as bytes |
| CHECKSUM | 2 bytes | 16-bit weighted checksum (big-endian) |
| ETX | `0x03` | End byte |

**Note**: Write commands with response, as Netum's C# and iOS code does. Beeps have only been confirmed working on a device this way. The iOS app also sends them as plain text, without this packet format.

## Checksum Algorithm

The checksum uses a weighted sum algorithm:

```python
def calculate_checksum(payload: bytes) -> bytes:
    """Calculate checksum for command payload."""
    length_byte = len(payload) + 4
    data = bytes([length_byte, 0x0A]) + payload

    total = 0
    for i, byte_val in enumerate(data):
        total += byte_val * (len(data) - i)

    crc = 0x10000 - total
    return bytes([(crc >> 8) & 0xFF, crc & 0xFF])


def package_command(cmd_string: str) -> bytes:
    """Package a command string into a transmission packet."""
    payload = cmd_string.encode('utf-8')
    length = len(payload) + 4
    checksum = calculate_checksum(payload)
    return bytes([0x02, length, 0x0A]) + payload + checksum + bytes([0x03])
```

### Worked Example

**Command**: `%ACKBEEP#1` (enable SDK ACK sound)

| Position | Byte | Hex | Weight | Value x Weight |
|----------|------|-----|--------|----------------|
| 12 | LEN (14) | 0x0E | 12 | 168 |
| 11 | SOC (10) | 0x0A | 11 | 110 |
| 10 | % | 0x25 | 10 | 370 |
| 9 | A | 0x41 | 9 | 585 |
| 8 | C | 0x43 | 8 | 536 |
| 7 | K | 0x4B | 7 | 525 |
| 6 | B | 0x42 | 6 | 396 |
| 5 | E | 0x45 | 5 | 345 |
| 4 | E | 0x45 | 4 | 276 |
| 3 | P | 0x50 | 3 | 240 |
| 2 | # | 0x23 | 2 | 70 |
| 1 | 1 | 0x31 | 1 | 49 |
| | | | **Sum** | **3670 (0x0E56)** |

**Checksum**: `0x10000 - 0x0E56 = 0xF1AA`

**Final packet**: `02 0E 0A 25 41 43 4B 42 45 45 50 23 31 F1 AA 03`

---

## Command Reference

### Device Information

| Function | Command | Description |
|----------|---------|-------------|
| Firmware Version | `$SW#VER` | Returns firmware version string |
| Interface Setting | `%#IFSNO$` | Returns current interface mode |
| Battery Level | `%BAT_VOL#` | Returns `BAT_VOL=4.00V 67%` |
| Factory Reset | `%#IFSNO$B` | Resets all settings to default |

### Scanning Control

| Function | Command | Description |
|----------|---------|-------------|
| Software Trigger | `%SCANTM#{n}#` | Trigger scan for n seconds (1-7) |
| Key Hold Mode | `%SCMD#00#` | Scan while button is held |
| Continuous Mode | `%SCMD#01#` | Continuous automatic scanning |
| Key Pulse Mode | `%SCMD#02#` | One scan per button press |
| Host Trigger | `%SCMD#03#` | Software-triggered scanning only |

### Audio/Feedback Control

| Function | Command | Description |
|----------|---------|-------------|
| Mute | `$BUZZ#0` | Disable all beeps |
| High Volume | `$BUZZ#1` | Loud beep |
| Medium Volume | `$BUZZ#2` | Medium beep |
| Low Volume | `$BUZZ#3` | Quiet beep |
| Custom Beep | `$BUZZ#Bn` | Beep pattern (n = chr(0x30 + value)) |
| Custom Tone | `$BUZZ#BK{time}{type}{freq}` | time = hex((ms + 10) / 10); type = 0 beep and vibrate, 1 beep, 2 vibrate; freq = hex((Hz - 100) / 20) |
| Vibration Off | `$MOTO#0` | Disable vibration motor |
| Vibration On | `$MOTO#1` | Enable vibration motor (confirmed on a device) |

**Note**: Netum's iOS SDK and command list have the two vibration commands the wrong way round.

### Custom Beep Patterns

| Value | Char | Pattern |
|-------|------|---------|
| 0 | `0` | 1 high short beep |
| 1-4 | `1-4` | 2-5 high short beeps |
| 5-9 | `5-9` | 1-5 low short beeps |
| 10-14 | `:->` | 1-5 high long beeps |
| 15-19 | `?-C` | 1-5 low long beeps |
| 20 | `D` | Fast warble beep |
| 21 | `E` | Slow warble beep |
| 22 | `F` | High-low beep |
| 23 | `G` | Low-high beep |
| 24 | `H` | High-low-high beep |
| 25 | `I` | Low-high-low beep |
| 26 | `J` | High-high-low-low beep |

### Power Management

| Function | Command | Response |
|----------|---------|----------|
| Read Sleep Time | `$RF#ST` | `Sleeptime=3min` |
| Power Off | `$POWER#OFF` | Immediate shutdown |
| Sleep 1 min | `$RF#ST02` | `1min` |
| Sleep 3 min | `$RF#ST06` | `3min` |
| Sleep 5 min | `$RF#ST10` | `5min` |
| Sleep 10 min | `$RF#ST20` | `10min` |
| Sleep 30 min | `$RF#ST60` | `30min` |
| Sleep 1 hour | `$RF#ST<0` | `60min` |
| Sleep 2 hours | `$RF#STH0` | `120min` |
| Never Sleep | `$RF#ST00` | `Never` |

### Storage Mode

| Function | Command | Description |
|----------|---------|-------------|
| Normal Mode | `%#NORMD` | Real-time data transmission |
| Storage Mode | `%#INVMD` | Store scans in memory |
| Upload Data | `%#TXMEM` | Upload all stored barcodes |
| Upload & Clear | `%#TXMEM#C` | Upload then clear storage |
| Get Count | `%#+TCNT` | Get stored barcode count |
| Clear Storage | `%#*NEW*` | Delete all stored barcodes |

### Terminator Settings

| Function | Command | Description |
|----------|---------|-------------|
| None (default) | `$TERM#0` | No terminator |
| CR | `$TERM#1` | Carriage return (`\r`) |
| TAB | `$TERM#2` | Tab character (`\t`) |
| CRLF | `$TERM#3` | CR+LF (`\r\n`) |
| LF | `$TERM#4` | Line feed (`\n`) |

### Keyboard/Language Settings

| Function | Command |
|----------|---------|
| Read Language | `$LAN#` |
| US English | `$LAN#EN` |
| UK English | `$LAN#UK` |
| German | `$LAN#GE` |
| French | `$LAN#FR` |
| Spanish | `$LAN#ES` |
| Italian | `$LAN#IT` |
| Japanese | `$LAN#JP` |

### Bluetooth Module AT Commands

| Function | Command | Description |
|----------|---------|-------------|
| Set SPP Mode | `AT+MODE=1` | Switch to SPP mode |
| Set HID Mode | `AT+MODE=2` | Switch to HID mode |
| Set BLE Mode | `AT+MODE=3` | Switch to BLE mode |
| Query BT Version | `AT+VER` | Get Bluetooth firmware version |
| Query BT Name | `AT+NAME` | Get device Bluetooth name |
| Query BT Address | `AT+ADDR` | Get Bluetooth MAC address |
| Restart BT | `AT+REBOOT` | Restart Bluetooth module |
| BT Factory Reset | `AT+RESTORE` | Reset Bluetooth settings |

---

## NFC/RFID Protocol

### RFID Scan Mode

| Function | Command | Description |
|----------|---------|-------------|
| Barcode Only | `%RFIDMD#0` | Disable RFID, only scan barcodes |
| RFID Only | `%RFIDMD#1` | Disable barcode, only read RFID tags |
| Both | `%RFIDMD#2` | Enable both barcode and RFID |

### RFID Format Commands

| Function | Command | Description |
|----------|---------|-------------|
| HF RFID Format | `%RFIDFMT#HF` | Format for 13.56MHz tags |

### HF RFID Output Formats

For a tag UID `E0:00:12:34`:

| Format | Command | Example Output |
|--------|---------|----------------|
| ASCII (default) | `%RFIDFMT#HF0` | `E0001234` |
| ASCII (LSB first) | `%RFIDFMT#HF5` | `341200E0` |
| Original (hex) | `%RFIDFMT#HF2` | `0xE0,0x00,0x12,0x34` |
| Decimal (MSB first) | `%RFIDFMT#HF3` | `3758101044` |
| Decimal (LSB first) | `%RFIDFMT#HF4` | `0873595104` |

### ID Prefix Settings

| Command | Setting | Description |
|---------|---------|-------------|
| `%RFIDFMT#HI0` | Disable | No prefix added to output |
| `%RFIDFMT#HI1` | Enable | Adds `UID:` for RFID, `COD:` for barcodes |

### ISO15693 Support

| Command | Setting | Description |
|---------|---------|-------------|
| `%RFIDFMT#HV0` | Only UID | Read only the tag UID |
| `%RFIDFMT#HV1` | Only User | Read only user block data |

### Supported RFID Tags (13.56 MHz)

| Protocol | Tag Types | Capabilities |
|----------|-----------|--------------|
| ISO14443 | MIFARE Classic, Ultralight, NTAG | UID only |
| ISO15693 | Vicinity cards (I-Code, Tag-it) | UID + user blocks |

### RFID Limitations

**Supported:**
- UID reading for ISO14443 and ISO15693 tags
- User block reading for ISO15693 tags
- Multiple output formats
- ID prefix for type identification

**Not Supported:**
- MIFARE authentication (key A/B)
- ISO14443 block/sector reading (UID only)
- APDU passthrough
- PC/SC protocol

---

## USB Identifiers

| Parameter | Value |
|-----------|-------|
| VID | `0x28E9` |
| PID | `0x04D9` |

---

## References

- [CLAUDE.md](CLAUDE.md) - Detailed AI assistant context and additional protocol notes
- Netum "NetumAPP Development Help Document" and "DS HF configure" PDFs - Official documentation (not included in this repository)
- [Bleak Documentation](https://bleak.readthedocs.io/) - Python BLE library
