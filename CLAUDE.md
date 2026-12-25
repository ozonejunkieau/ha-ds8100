# CLAUDE.md - Project Context for AI Assistant

## Project Overview

This project aims to create a Python library for communicating with the **Netum DS8100 BLE Barcode/NFC Scanner** on Mac/Linux. The device supports both barcode scanning and NFC/RFID tag reading, with the goal of implementing PC/SC-like functionality over Bluetooth Low Energy.

## Source Materials

### Reference SDK - BLE Mode (`ble-sdk/`)
- Android/Java SDK from Netum for BLE (Bluetooth Low Energy) communication
- **DO NOT RUN** - Reference only for understanding the protocol
- Key files:
  - `device/src/main/java/com/netum/device/instruction/Scanner.java` - Scanner command strings
  - `device/src/main/java/com/netum/device/instruction/ScannerUtil.java` - Command packaging with checksum
  - `device/src/main/java/com/netum/device/instruction/ServiceList.java` - BLE UUIDs
  - `device/src/main/java/com/netum/device/BLEManager.java` - BLE connection management

### Reference SDK - SPP Mode (`spp-sdk/`)
- Android/Java SDK from Netum for SPP (Serial Port Profile / Classic Bluetooth) communication
- **DO NOT RUN** - Reference only for understanding the protocol
- Key files:
  - `device/src/main/java/com/netum/device/SPPManager.java` - SPP connection management
  - `device/src/main/java/com/netum/device/bluetooth/SppBluetooth.java` - RFCOMM socket handling
  - `device/src/main/java/com/netum/device/instruction/Scanner.java` - Same commands as BLE
  - `device/src/main/java/com/netum/device/instruction/ScannerUtil.java` - Same packet format as BLE

### Reference SDK - iOS (`ios-sdk/SdkDemon/`)
- iOS Objective-C demo app from Netum
- **DO NOT RUN** - Reference only for understanding the protocol
- Key files:
  - `SdkDemon/BluetoothTool.m` - CoreBluetooth BLE implementation
  - `SdkDemon/Model/CommandModel.m` - Comprehensive command list (144+ commands)
- **Important**: iOS SDK sends commands as raw strings without packet wrapping in some cases

### Reference Documentation (`reference/`)
- `NetumAPP_Development_Help_Document.pdf` - Official Netum SDK documentation
- `commands.txt` - Vendor command reference (Chinese, partial)

### Reference SDK - Windows/C# (`windows-examples/`)
- Xamarin/C# SDK for Windows, Android, iOS, and UWP
- **DO NOT RUN** - Reference only
- Contains compiled `ScanModule.dll` with protocol implementation
- Uses [InTheHand.Bluetooth (32feet.NET)](https://github.com/inthehand/32feet) for BLE
- Key files:
  - `BluetoothClientApp/bin/Debug/netstandard2.0/ScanModule.dll` - Compiled SDK
  - `BluetoothClientApp/bin/Debug/netstandard2.0/ScanModule.xml` - API documentation
  - `Development Help.docx` - Chinese SDK documentation

### Decompiled Source (`reference/decompiled/`)
- `1.txt` - Decompiled `ScanModule.Scanner` class (JetBrains decompiler)
  - Contains clean implementations of `CheckSum()` and `ToPackage()` methods
  - Confirms heartbeat filtering logic (2-byte messages with byte[1]==0x0B)
  - Shows BLE characteristic discovery by properties rather than hardcoded UUIDs
- `2.txt` - Decompiled `ScanModule.ModuleType` enum
  - Lists all 7 supported scanner module types (M_212X through M_RFID)

## Communication Protocols

The DS8100 supports two Bluetooth transport modes with the same command protocol:

1. **BLE Mode** (Bluetooth Low Energy) - Uses GATT characteristics
2. **SPP Mode** (Serial Port Profile) - Uses RFCOMM sockets (Classic Bluetooth)

Both modes use identical command packet format and checksum algorithm.

---

## BLE Communication Protocol

### Service & Characteristic UUIDs

| Purpose | UUID (Short) | UUID (Full) |
|---------|--------------|-------------|
| BLE Service | `FFF0` | `0000FFF0-0000-1000-8000-00805F9B34FB` |
| Notify (Read) | `FFF1` | `0000FFF1-0000-1000-8000-00805F9B34FB` |
| Write | `FFF2` | `0000FFF2-0000-1000-8000-00805F9B34FB` |
| Alt BLE Service | `FF00` | `0000FF00-0000-1000-8000-00805F9B34FB` |
| Alt Notify | `FF01` | `0000FF01-0000-1000-8000-00805F9B34FB` |
| Alt Write | `FF02` | `0000FF02-0000-1000-8000-00805F9B34FB` |
| Alt BLE (BT246) | `18F0` | `000018F0-0000-1000-8000-00805F9B34FB` |

**Note**: iOS SDK checks for both `FF00`/`FF01`/`FF02` AND `FFF0`/`FFF1`/`FFF2` services.

### BLE Data Flow
1. Connect to device advertising as "RS barcode scanner" or with name prefix "E"
2. Discover services and enumerate characteristics
3. Find characteristic with Properties == 0x10 (Notify) → subscribe for notifications
4. Find characteristic with Properties including 0x08 (Write) → use for commands
5. Receive responses/data via notifications

### BLE Connection Details (from decompiled C# SDK)

The C# SDK uses [32feet.NET / InTheHand.Bluetooth](https://github.com/inthehand/32feet) library:

```csharp
// Device discovery - filter by name prefix "E"
BluetoothLEScanOptions options = new BluetoothLEScanOptions();
options.Filters.Add(new BluetoothLEScanFilter() { NamePrefix = "E" });

// Characteristic detection by properties
if (chars.Properties == 0x10)  // Notify only
{
    chars.CharacteristicValueChanged += handler;
    await chars.StartNotificationsAsync();
    this.notify = chars;
}
if (chars.Properties.HasFlag(GattCharacteristicProperties.Write))  // 0x08
{
    this.write = chars;
}
```

**Note**: The SDK doesn't hardcode UUIDs - it discovers characteristics by their properties.

---

## SPP Communication Protocol

### SPP UUID
| Purpose | UUID |
|---------|------|
| SPP Service | `00001101-0000-1000-8000-00805F9B34FB` |

### SPP Data Flow (from `SppBluetooth.java`)
1. Pair with device via Classic Bluetooth
2. Create RFCOMM socket: `device.createRfcommSocketToServiceRecord(SPP_UUID)`
3. Connect socket and obtain InputStream/OutputStream
4. Write commands via OutputStream
5. Read responses via InputStream in a loop

### Heartbeat/Keepalive Filtering (Both BLE and SPP)

All SDKs filter out 2-byte messages where `buffer[1] == 0x0B` (11), which are heartbeat/keepalive packets:

```java
// From SppBluetooth.java (Android SPP)
if(available==2 && buffer[1]==11) {
    // Heartbeat - filtered out, not passed to callback
} else {
    // Normal data - passed to callback
}
```

```csharp
// From decompiled ScanModule.dll (C#/.NET)
private void Chars_CharacteristicValueChanged(object sender, GattCharacteristicValueChangedEventArgs e)
{
    if (e.Value.Length == 2 && e.Value[1] == (byte) 11)
    {
        Debug.WriteLine(ByteArrayToString(e.Value));  // Log but ignore
    }
    else
    {
        // Pass to ReceivedEvent handler
    }
}
```

**Important**: Filter these keepalive messages in your implementation to avoid processing them as barcode data.

## Command Packet Structure (Both BLE and SPP)

All commands must be wrapped in a packet structure before sending:

```
[STX][LENGTH][0x0A][PAYLOAD][CHECKSUM_HI][CHECKSUM_LO][ETX]
```

| Field | Value | Description |
|-------|-------|-------------|
| STX | `0x02` | Start of transmission |
| LENGTH | `payload_len + 4` | Total length including header bytes |
| Header | `0x0A` | Fixed header byte |
| PAYLOAD | varies | Command bytes (ASCII string converted to bytes) |
| CHECKSUM | 2 bytes | 16-bit checksum (big-endian) |
| ETX | `0x03` | End of transmission |

### Checksum Algorithm (from decompiled `ScanModule.dll`)

The checksum algorithm was confirmed by decompiling the C# SDK. The C# implementation is cleaner:

```csharp
// From ScanModule.Scanner.CheckSum()
private byte[] CheckSum(byte[] data)
{
    int sum = 0;
    for (int index = 0; index < data.Length; ++index)
        sum += data[index] * (data.Length - index);
    int crc = 0x10000 - sum;
    return new byte[2] {
        (byte)(crc >> 8 & 0xFF),
        (byte)(crc & 0xFF)
    };
}
```

**Note**: The `data` passed to `CheckSum()` is `[LENGTH, 0x0A, ...payload]` (not just payload).

Python equivalent:

```python
def calculate_checksum(payload: bytes) -> bytes:
    """
    Calculate the checksum for a command payload.

    The data for checksum includes: [length_byte, 0x0A, payload...]
    For each byte: sum += byte_value * (remaining_positions)
    Checksum = 0x10000 - sum
    """
    length_byte = len(payload) + 4
    data = bytes([length_byte, 0x0A]) + payload

    total = 0
    for i, byte_val in enumerate(data):
        total += byte_val * (len(data) - i)

    crc = 0x10000 - total
    return bytes([(crc >> 8) & 0xFF, crc & 0xFF])
```

### Command Packaging (from decompiled `ScanModule.dll`)

The C# `ToPackage()` method shows the complete packet assembly:

```csharp
// From ScanModule.Scanner.ToPackage()
private byte[] ToPackage(byte[] data)
{
    List<byte> byteList = new List<byte>();
    byteList.Add((byte)(data.Length + 4));  // LENGTH
    byteList.Add((byte)10);                  // 0x0A header
    byteList.AddRange(data);                 // payload
    byte[] checksum = this.CheckSum(byteList.ToArray());

    byteList.Clear();
    byteList.Add((byte)2);                   // STX
    byteList.Add((byte)(data.Length + 4));   // LENGTH
    byteList.Add((byte)10);                  // 0x0A header
    byteList.AddRange(data);                 // payload
    byteList.AddRange(checksum);             // checksum
    byteList.Add((byte)3);                   // ETX
    return byteList.ToArray();
}
```

Python equivalent:

```python
def package_command(cmd_string: str) -> bytes:
    """Package a command string into a transmission packet."""
    payload = cmd_string.encode('utf-8')  # Note: C# SDK uses UTF-8
    length = len(payload) + 4
    checksum = calculate_checksum(payload)

    packet = bytes([0x02, length, 0x0A]) + payload + checksum + bytes([0x03])
    return packet
```

### Worked Checksum Example

**Command**: `%ACKBEEP#1` (enable SDK ACK sound)

| Position (W) | Byte | Hex | Weight | Value × Weight |
|--------------|------|-----|--------|----------------|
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

```
[STX] [LEN] [SOC] [-------- PAYLOAD --------] [CHK_H] [CHK_L] [ETX]
 02    0E    0A   25 41 43 4B 42 45 45 50 23 31  F1      AA     03
```

## Scanner Commands Reference

### Device Information
| Command | String | Description |
|---------|--------|-------------|
| Read Firmware Version | `$SW#VER` | Get software version |
| Read Interface Setting | `%#IFSNO$` | Get current interface mode |
| Restore Factory | `%#IFSNO$B` | Reset to factory defaults |
| Get Battery | `%BAT_VOL#` | Get battery voltage |

### Work Modes
| Command | String | Description |
|---------|--------|-------------|
| Normal Mode | `%#NORMD` | Standard scanning mode |
| Storage Mode | `%#INVMD` | Store scans locally |
| Upload Stored | `%#TXMEM` | Upload stored data |
| Clear Storage | `%#*NEW*` | Clear stored barcodes |

### Scanning Control
| Command | String | Description |
|---------|--------|-------------|
| Software Trigger | `%SCANTM#{n}#` | Trigger scan (n=1-7 seconds) |
| Key Hold Mode | `%SCMD#00#` | Scan while button held |
| Continuous Mode | `%SCMD#01#` | Continuous scanning |
| Key Pulse Mode | `%SCMD#02#` | Single scan per press |
| Host Trigger Mode | `%SCMD#03#` | Software-triggered only |

### Audio/Feedback
| Command | String | Description |
|---------|--------|-------------|
| Mute | `$BUZZ#0` | Disable beeper |
| High Volume | `$BUZZ#1` | High beep volume |
| Medium Volume | `$BUZZ#2` | Medium beep volume |
| Low Volume | `$BUZZ#3` | Low beep volume |
| Vibration Off | `$MOTO#0` | Disable vibration |
| Vibration On | `$MOTO#1` | Enable vibration (confirmed on device; iOS SDK and `commands.txt` have these reversed) |
| Custom Beep | `$BUZZ#Bn` | Custom beep (n=0-26, add 0x30 to get byte) |

### Power Management
| Command | String | Description |
|---------|--------|-------------|
| Read Sleep Time | `$RF#ST` | Get current sleep setting |
| Power Off | `$POWER#OFF` | Immediate shutdown |
| Sleep 1 min | `$RF#ST02` | Sleep after 1 minute |
| Sleep 5 min | `$RF#ST10` | Sleep after 5 minutes |
| Never Sleep | `$RF#ST00` | Disable auto-sleep |

## Module Types

The device supports multiple scanning modules (from decompiled `ScanModule.ModuleType` enum):

| Enum Value | Module | Description |
|------------|--------|-------------|
| 0 | `M_212X` / `NT212X` | 2D scanner module |
| 1 | `M_C06C` / `NTC06H` | CCD module |
| 2 | `M_4710` / `SE4750` | Symbol SE4750 scanner engine |
| 3 | `M_280H` / `NT280H` | Scanner module |
| 4 | `M_4680` / `N4680X` | Scanner module |
| 5 | `M_EX25` / `EX25XX` | Extended range module |
| 6 | `M_RFID` | RFID/NFC module |

**Commands**:
- Get module type: `%MODULESN#`
- Set module type: `%MODULESN#n#` where n = 0-6

## Bluetooth Module AT Commands (from iOS SDK)

The Bluetooth module itself accepts AT commands for configuration:

| Command | Description |
|---------|-------------|
| `AT+MODE=1` | Set SPP mode |
| `AT+MODE=2` | Set HID mode |
| `AT+MODE=3` | Set BLE mode |
| `AT+VER` | Query Bluetooth firmware version |
| `AT+NAME` | Query Bluetooth device name |
| `AT+ADDR` | Query Bluetooth MAC address |
| `AT+REBOOT` | Restart Bluetooth module |
| `AT+RESTORE` | Bluetooth factory reset |
| `AT+DISC` | Disconnect current connection (keep pairing) |
| `AT+HIDDLY` | Query HID delay setting |
| `AT+HIDDLY=2` | Set HID low latency |
| `AT+HIDDLY=10` | Set HID medium latency |
| `AT+HIDDLY=30` | Set HID high latency |

## Additional Commands (from iOS SDK)

### Interface Mode
| Command | Description |
|---------|-------------|
| `%#IFSNO$2` | Wired USB HID mode |
| `%#IFSNO$3` | Wired USB serial port mode |
| `%#IFSNO$4` | Bluetooth transmission |
| `%#IFSNO$6` | Wired HID multi-key on |
| `%#IFSNO$7` | Wired HID multi-key off |

### Bluetooth Control
| Command | Description |
|---------|-------------|
| `%%ALL-CH` | Disconnect and clear pairing |
| `%%0S` | iOS popup/hide keyboard |
| `%%0H3` | Toggle long-press trigger 3s for iOS keyboard |
| `%%0HH` | Toggle double-click trigger for iOS keyboard |
| `%%0HL` | Toggle BT HID Caps Lock ignore (Windows) |
| `%%0H8` | Toggle long-press 8s to switch BT/2.4G |

### Terminator Settings
| Command | Description |
|---------|-------------|
| `$TERM#0` | None (default) |
| `$TERM#1` | CR (`\r`) |
| `$TERM#2` | TAB (`\t`) |
| `$TERM#3` | CRLF (`\r\n`) |
| `$TERM#4` | LF (`\n`) |

### Character/Case Settings
| Command | Description |
|---------|-------------|
| `%LKLED#0` | Normal case |
| `%LKLED#1` | Case swap |
| `%LKLED#2` | All uppercase |
| `%LKLED#3` | All lowercase |
| `%LKLED#4` | No keypad |
| `%LKLED#5` | Keypad enabled |

### Device Type
| Command | Description |
|---------|-------------|
| `$KB#OS` | Read current device type |
| `$KB#OS0` | Windows |
| `$KB#OS1` | iPhone/iPad/Mac |
| `$KB#OS2` | Android |

### Wired Transmission Speed
| Command | Description |
|---------|-------------|
| `%KB#SP0` | Low latency |
| `%KB#SP7` | Medium latency |
| `%KB#SP?` | High latency |

## NFC/RFID Commands

RFID commands have been discovered from multiple sources: reverse engineering the Windows configuration tool (Ghidra), and the official "DS HF configure.pdf" document.

### RFID Scan Mode (`%RFIDMD#n`)

Controls whether the scanner reads barcodes, RFID tags, or both.

| Command | Mode | Description |
|---------|------|-------------|
| `%RFIDMD#0` | Barcode Only | Disable RFID, only scan barcodes (default: "Only 2D") |
| `%RFIDMD#1` | RFID Only | Disable barcode, only read RFID tags |
| `%RFIDMD#2` | Both | Enable both barcode and RFID ("2D&RFID" mode) |

### RFID Format Commands (`%RFIDFMT#`)

Control the output format of RFID tag data.

| Command | Tag Type | Description |
|---------|----------|-------------|
| `%RFIDFMT#LE` | EMID (EM4100) | Little Endian format for 125kHz EM4100 tags |
| `%RFIDFMT#LF` | FDX-B | Format for 134.2kHz FDX-B animal ID tags (ISO 11784/11785) |
| `%RFIDFMT#HF` | HF RFID | Format for 13.56MHz tags (ISO14443 / ISO15693) |
| `%RFIDFMT#HT` | UHF Transparent | Transparent mode for UHF RFID tags |

### HF RFID Output Format Options (from DS HF configure.pdf)

For a tag UID `E0:00:12:34`, the output formats are:

| Format | Command | Example Output | Description |
|--------|---------|----------------|-------------|
| **ASCII** (default) | `%RFIDFMT#HF0` | `E0001234` | Hex as ASCII, MSB first |
| **ASCII (LSB first)** | `%RFIDFMT#HF5` | `341200E0` | Hex as ASCII, LSB first |
| **Original (hex)** | `%RFIDFMT#HF2` | `0xE0,0x00,0x12,0x34` | Raw hex bytes |
| **Decimal (MSB first)** | `%RFIDFMT#HF3` | `3758101044` | Decimal, MSB first |
| **Decimal (LSB first)** | `%RFIDFMT#HF4` | `0873595104` | Decimal, LSB first |

### ID Prefix Settings

| Command | Setting | Description |
|---------|---------|-------------|
| `%RFIDFMT#HI0` | Disable (default) | No prefix added to output |
| `%RFIDFMT#HI1` | Enable | Adds `UID:` prefix for RFID tags, `COD:` prefix for barcodes |

### ISO15693 Support (HF Vicinity Cards)

The DS8100 HF model supports **ISO15693** tags (13.56 MHz vicinity cards) with configurable block reading:

| Command | Setting | Description |
|---------|---------|-------------|
| `%RFIDFMT#HV0` | Only UID (default) | Read only the tag UID |
| `%RFIDFMT#HV1` | Only User | Read only user block data |

**User block read configuration:**

| Command | Function | Description |
|---------|----------|-------------|
| `$SCAN#:` | Set block start | Sets the starting block for user data read |
| `$SCAN#;` | Set block count | Sets the number of blocks to read |

**To set block parameters:**
1. Send the block start command (`$SCAN#:`) or block count command (`$SCAN#;`)
2. Send two hex digits using `$NO#n` commands (e.g., for block 12 = 0x0C: `$NO#0` then `$NO#C`)

### Numeric Setting Codes

For parameters requiring hex values:

| Command | Value |
|---------|-------|
| `$NO#0` | 0 |
| `$NO#1` | 1 |
| ... | ... |
| `$NO#9` | 9 |
| `$NO#A` | A (10) |
| `$NO#B` | B (11) |
| `$NO#C` | C (12) |
| `$NO#D` | D (13) |
| `$NO#E` | E (14) |
| `$NO#F` | F (15) |

### Supported RFID Frequencies

| Frequency | Protocol | Tag Types | Command Prefix |
|-----------|----------|-----------|----------------|
| 125 kHz | EM4100/EMID | EM4100, EM4102 proximity cards | `%RFIDFMT#LE` |
| 134.2 kHz | FDX-B | ISO 11784/11785 animal ID tags | `%RFIDFMT#LF` |
| 13.56 MHz | ISO14443 | MIFARE Classic, Ultralight, NTAG | `%RFIDFMT#HF` |
| 13.56 MHz | ISO15693 | Vicinity cards (I-Code, Tag-it) | `%RFIDFMT#HF` |
| UHF (860-960 MHz) | Various | UHF RFID tags | `%RFIDFMT#HT` |

### USB HID Identifiers

From the configuration tool:
- **VID**: `0x28E9`
- **PID**: `0x04D9`

### RFID Capabilities Summary

**Confirmed capabilities (from official documentation):**
- UID reading for ISO14443 and ISO15693 tags
- User block reading for ISO15693 tags (configurable start block and count)
- Multiple output formats (ASCII, hex, decimal with byte order options)
- ID prefix support to distinguish RFID from barcode data

**Not supported:**
- MIFARE authentication (key A/B)
- ISO14443 block/sector reading (only UID)
- APDU passthrough
- PC/SC protocol

**Conclusion**: The DS8100 supports **UID reading for ISO14443** tags and **UID + user block reading for ISO15693** tags. It does NOT support authenticated MIFARE operations or PC/SC commands.

## Python Implementation Strategy

### Dependencies
- `bleak` - Cross-platform BLE library for Python (Mac/Linux/Windows)
- `asyncio` - For async BLE operations
- `PyBluez` or system Bluetooth APIs - For SPP/RFCOMM support (optional)

### Architecture
1. **Transport Layer** - Abstract interface for BLE GATT or SPP RFCOMM
   - BLE: Use `bleak` for GATT operations
   - SPP: Use `socket` with `bluetooth` module or PyBluez
2. **Protocol Layer** - Command packaging, checksum calculation, response parsing
3. **Scanner API** - High-level scanner control commands
4. **NFC/RFID API** - Tag reading and PC/SC-like operations (TBD)

### Key Implementation Notes - BLE Mode
- BLE write operations should split data at 20 bytes (default MTU - 3)
- Notifications should be enabled on `FFF1` characteristic before sending commands
- Commands are ASCII strings wrapped in the packet format
- Response data arrives via notifications

### Key Implementation Notes - SPP Mode
- Uses RFCOMM sockets (stream-based, like TCP)
- No MTU fragmentation needed - data sent as stream
- Filter out 2-byte keepalive messages (byte[1] == 0x0B)
- Same command packet format as BLE mode

## Development Guidelines

1. **No execution of ble-sdk or spp-sdk code** - They're Android-only and for reference
2. **Test on real hardware** - BLE protocol details may vary
3. **Start with basic commands** - Verify packet format before complex features
4. **Document all findings** - Especially any undocumented NFC behavior

## Files in This Project

```
DS8100/
├── CLAUDE.md          # This file - AI assistant context
├── README.md          # User/developer documentation
├── main.py            # Entry point (placeholder)
├── pyproject.toml     # Python project config
├── ble-sdk/           # Reference Android SDK for BLE mode (DO NOT RUN)
├── spp-sdk/           # Reference Android SDK for SPP mode (DO NOT RUN)
├── ios-sdk/           # Reference iOS SDK demo app (DO NOT RUN)
└── reference/         # PDF documentation
```

## Current Project State

- **Phase**: Research and documentation
- **RFID Investigation**: Complete - device supports UID reading only, no PC/SC
- **Next Steps**:
  1. Implement basic BLE connection with bleak
  2. Test command packet format
  3. Enumerate device services/characteristics
  4. Test RFID mode commands (`%RFIDMD#`, `%RFIDFMT#`)
  5. Verify UID output formats for different tag types
