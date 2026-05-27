# Dynamic USB Composite Controller for ESP32-S3 (MicroPython)

[![MicroPython Version](https://img.shields.io/badge/MicroPython-v1.29%2B-blue?logo=python&logoColor=white)](https://micropython.org/)
[![Hardware Platform](https://img.shields.io/badge/Hardware-ESP32--S3-orange?logo=espressif&logoColor=white)](https://www.espressif.com/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Status](https://img.shields.io/badge/Production-Ready-brightgreen)](#)

A high-performance custom MicroPython firmware and wrapper driver library that allows an **ESP32-S3** to act as a **dynamic multi-endpoint USB Composite Device**. 

Normally, MicroPython restricts the USB stack to a single interface, causing Thonny or standard REPL serial ports to crash if you attempt to launch USB keyboard or MIDI endpoints. This project solves that limitation by integrating a custom compiled operating system that safely runs **three concurrent USB interfaces over a single native USB connection**:

1. **Virtual CDC Serial Port**: Keeps the native MicroPython REPL active and available for interactive commands.
2. **HID Keyboard**: Exposes a hardware-level keyboard supporting US-ASCII typing, custom modifiers, and multi-key shortcuts.
3. **USB MIDI**: Exposes an audio-class MIDI instrument capable of sending notes, program changes, pitch bends, and control changes.

---

## 🛠️ System Architecture

The custom driver abstracts complex USB descriptor byte-arrays and TinyUSB settings, providing an elegant API to communicate with multiple endpoints:

```mermaid
graph TD
    PC[Host PC] -- "Native USB Composite Connection" --> ESP[ESP32-S3 Board]
    subgraph ESP [ESP32-S3 MicroPython OS]
        USB[TinyUSB Stack] --> CDC[CDC Serial Interface / REPL]
        USB --> HID[HID Keyboard Interface]
        USB --> MIDI[USB MIDI Interface]
        
        CDC <--> SerialWrapper[SerialWrapper]
        KeyboardWrapper[KeyboardWrapper] -->|Keypress Events| HID
        MIDIWrapper[MIDIWrapper] -->|MIDI Packet Events| MIDI
        
        SerialWrapper --> CD[ControlDeckUSB]
        KeyboardWrapper --> CD
        MIDIWrapper --> CD
    end
    
    App[User Application / Script] --> CD
```

---

## 📂 Repository Directory Structure

```
.
├── Firmware/                # Custom precompiled MicroPython OS binaries
│   ├── bootloader.bin       # Primary ESP32-S3 bootloader
│   ├── partition-table.bin  # Customized partition layout
│   └── micropython.bin      # Custom v1.29 TinyUSB composite kernel
├── Extras/                  # Utilities & demonstration media
│   ├── demo.mp4             # High-definition video showing the complete workflow
│   └── putty-64bit-...msi   # Serial console for testing & interacting with the REPL
├── lib/                     # Precompiled MicroPython dependencies (Offline Install)
│   └── usb/
│       └── device/          # Precompiled `.mpy` device modules
│           ├── __init__.mpy
│           ├── core.mpy
│           ├── hid.mpy
│           ├── keyboard.mpy
│           └── midi.mpy
├── composite_USB.py         # The core ControlDeckUSB driver library
├── test.py                  # Interactive CLI test script
├── .gitignore               # Standard Python & IDE ignore definitions
├── LICENSE                  # Open-source MIT License
└── README.md                # Beautiful GitHub documentation
```

---

## 🚀 Step-by-Step Deployment Walkthrough

### Step 1: Erase and Flash the Custom Firmware
Before proceeding, you must erase the ESP32-S3 flash completely to clear old filesystem structures and prevent boot-loops. 

1. Install `esptool` on your computer:
   ```bash
   pip install esptool
   ```
2. Connect your ESP32-S3 to your PC using the **native USB port** and check its COM port (e.g. `COM6` on Windows, or `/dev/ttyUSB0` on Linux).
3. Put the board into **Download Mode**:
   * Press and hold the **BOOT** button.
   * Press and release the **EN/RST** button.
   * Release the **BOOT** button.
4. Erase the flash memory:
   ```bash
   python -m esptool --chip esp32s3 --port COMPORT erase_flash
   ```
   *(Replace `COMPORT` with your actual port, e.g. `COM6`)*.
5. Put the board back into **Download Mode** again (BOOT + RESET + release BOOT).
6. Flash the precompiled custom firmware by executing this command from inside the project directory:
   ```bash
   python -m esptool --chip esp32s3 --port COMPORT -b 460800 --before default_reset --after hard_reset write_flash --flash_mode dio --flash_size 4MB --flash_freq 80m 0x0 Firmware/bootloader.bin 0x8000 Firmware/partition-table.bin 0x10000 Firmware/micropython.bin
   ```
7. Press the **RESET** button on the board to boot normally.

### Step 2: Upload Files (Offline Mode)
No Wi-Fi connectivity or packages are required to set up this system. Everything has been pre-packaged and pre-compiled into MicroPython `.mpy` files for instant, plug-and-play mass deployment.

1. Open your favorite MicroPython IDE (Thonny is highly recommended) and connect to the board.
2. In Thonny, open the files pane (`View -> Files`).
3. Upload the **entire `lib` directory** directly to the ROOT folder of your ESP32-S3.
4. Upload `composite_USB.py` and `test.py` to the ROOT folder as well.

Your ESP32-S3 filesystem root should look like this:
```
/ (ESP32-S3 Root)
├── lib/
│   └── usb/
│       └── device/
│           ├── __init__.mpy
│           ├── core.mpy
│           ...
├── composite_USB.py
└── test.py
```

---

## 💻 Python Library Usage Examples

### 1. Basic Setup & Initialization
To use the library in your own custom script, import `composite_USB` and initialize `ControlDeckUSB`:

```python
import time
import composite_USB

# Initialize composite USB wrappers
deck = composite_USB.ControlDeckUSB()

# Initialize USB stack and re-enumerate device on host
# Note: Because the hardware re-enumerates, Thonny's IDE connection will reset.
deck.begin()
```

### 2. Typing Text & Keyboard Chords
You can trigger keyboard output or simulate complex system-wide keyboard shortcuts:

```python
# 1. Type plain text with custom character-rate delay
deck.keyboard.type("Hello from ESP32-S3!\n")

# 2. Fire a complex chord (Ctrl + Shift + Escape to open Task Manager)
deck.keyboard.combo(
    composite_USB.KEY_LEFT_CTRL,
    composite_USB.KEY_LEFT_SHIFT,
    composite_USB.KEY_ESC
)

# 3. Simulate pressing a key, waiting, and releasing
deck.keyboard.press(composite_USB.KEY_LEFT_ALT)
deck.keyboard.tap(composite_USB.KEY_TAB)
deck.keyboard.release(composite_USB.KEY_LEFT_ALT)
```

### 3. Emitting MIDI Instruments & Events
Control musical synthesizer applications or digital audio workstations (DAWs) with MIDI:

```python
# Play Middle C (Note 60, Velocity 127) on MIDI Channel 0 for 500ms
deck.midi.note_on(channel=0, note=60, velocity=127)
time.sleep(0.5)
deck.midi.note_off(channel=0, note=60)

# Change Instruments (Program Change) to Violin (Program #40)
deck.midi.program_change(channel=0, program=40)

# Adjust standard volume slider (Control Change CC #7 to 100)
deck.midi.control_change(channel=0, controller=7, value=100)

# Bend pitch (value ranges from -8192 to +8191)
deck.midi.pitch_bend(channel=0, value=3000)
```

### 4. Customizing USB Vendor & Branding Identifiers
For product customization or branding, edit the **USB DESCRIPTOR CONFIGURATION** block at the top of `composite_USB.py` before uploading it to the board:

```python
# Inside composite_USB.py:
USB_VENDOR_ID      = 0xCAFE                 # 16-bit hex USB-IF Vendor ID
USB_PRODUCT_ID     = 0x4011                 # 16-bit hex Product ID
USB_MANUFACTURER   = "Custom Devices"       # Brand Name
USB_PRODUCT_NAME   = "Control Deck USB"     # Device Name in OS
USB_SERIAL_NUMBER  = None                   # None auto-generates unique ID from chip ID
USB_DEVICE_VERSION = 0x0100                 # Release version in BCD (e.g. v1.00)
```

---

## 🔍 Interactive CLI Test Suite

An interactive testing utility is included in `test.py`. It establishes a shell protocol over the virtual CDC Serial endpoint, letting you control the HID Keyboard and MIDI subsystems directly through a terminal program (such as PuTTY or the Arduino IDE Serial Monitor) at **115200 baud**.

1. Run `test.py` from Thonny.
2. **Immediately close Thonny** so it frees the serial port.
3. Connect using PuTTY or another terminal emulator (set **Local echo** and **Local line editing** to `Force ON` in PuTTY settings).
4. Run these interactive commands in the console:

| Command | Action |
|:---|:---|
| `k` | Types out `Hello` inside whichever window has active focus on your PC (e.g., Notepad). |
| `m` | Plays a MIDI note on the host computer. |
| `:combo e0+04` | Fired a modifier combo: Ctrl (0xE0) + 'A' (0x04) to select all text. |
| `:tap 28` | Simulates tapping the **Enter** key. |
| `:note 60 127 500` | Triggers MIDI note 60 with velocity 127 for 500 milliseconds. |
| `:status` | Displays connection states: `active=True`, `kbd_open=True`, `midi_open=True`. |
| `:panic` | Emergency shut down. Safely releases all held keys and mutes all active MIDI channels. |
| `quit` | Terminates test script. |

---

## 🧠 Project Evolution & Engineering Decisions

This codebase evolved over three design cycles based on project requirements and client constraints:

### Phase 1: WiFi Package Installer (`dependency.py`)
* **Initial Strategy**: My initial implementation fetched USB keyboard and MIDI package wrappers on-demand from the official MicroPython repository (`mip`) using a Wi-Fi client routine in `dependency.py`.
* **The Challenge**: In secure commercial facilities or production lines, WiFi credentials are often restricted or unavailable, resulting in network errors (`OSError: -202`) and making mass flashing impossible.

### Phase 2: Offline Precompiled Deployment (`lib/` Bundle)
* **Architectural Pivot**: I removed the Wi-Fi package installer entirely. Instead, the required modules were precompiled into space-saving MicroPython bytecode binary files (`.mpy`) and stored inside a local `lib/` tree.
* **The Result**: 100% offline, zero-network mass deployments that compile instantly and take up minimal RAM/Flash footprint on the ESP32-S3.

### Phase 3: Hardware Branding & Descriptor Configurations
* **Branding Refinement**: In the final iteration, I modified `composite_USB.py` to support custom TinyUSB hardware-level descriptor configurations. This allows setting specific USB Vendor IDs, Product IDs, and product strings rather than relying on standard MicroPython defaults.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
