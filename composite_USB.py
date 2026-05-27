"""
composite_USB.py - Composite USB device driver for MicroPython on ESP32-S3.

A single native USB connection exposes three concurrent interfaces to the host:
* CDC serial   - the built-in REPL is preserved and reused for command I/O
* HID keyboard - full US-ASCII typing, named keys, multi-key chords
* USB MIDI     - note on/off, control change, program change, pitch bend

Quick start:
    import control_deck as cd
    deck = cd.ControlDeckUSB()
    deck.begin()
    deck.keyboard.type("Hello, World!\\n")
    deck.keyboard.combo(cd.KEY_LEFT_CTRL, cd.key('a'))
    deck.midi.note_on(0, 60, 127)

USB DEVICE IDENTITY:
    The host-visible descriptors (VID, PID, Manufacturer, Product Name,
    Serial Number, Device Version) are defined in the USB DESCRIPTOR
    CONFIGURATION block immediately below the imports. Edit those
    constants to brand the device before flashing for mass production.
"""

import sys
import select
import time
import usb.device
from usb.device.keyboard import KeyboardInterface
from usb.device.midi import MIDIInterface


# =============================================================================
# USB DESCRIPTOR CONFIGURATION  --  EDIT THESE FOR YOUR PRODUCT
# -----------------------------------------------------------------------------
# These descriptors identify the composite device to the host operating
# system. All three interfaces (CDC serial, HID keyboard, MIDI) share a
# single Vendor ID, Product ID, Manufacturer string, and Product string;
# this is how composite USB devices work -- the device-level descriptors
# apply to the whole device, while each interface contributes its own
# class-specific descriptors automatically.
#
# Change these values BEFORE flashing boards for mass production. Any
# value left as None tells MicroPython to use its built-in default.
#
# Notes on values:
#   * VID and PID are 16-bit integers. For commercial distribution you
#     must obtain a Vendor ID from USB-IF (https://www.usb.org).
#     0xCAFE is a common placeholder used by TinyUSB examples and is
#     suitable for development and in-house deployments.
#   * USB_SERIAL_NUMBER = None auto-generates a unique serial from the
#     chip's hardware ID, which keeps each individual board uniquely
#     identifiable on the host (recommended for production).
#   * USB_DEVICE_VERSION is a Binary-Coded Decimal release number,
#     e.g. 0x0100 = v1.00, 0x0210 = v2.10.
# =============================================================================

USB_VENDOR_ID      = 0xCAFE                 # 16-bit hex VID (e.g. 0x239A Adafruit, 0x2E8A RPi)
USB_PRODUCT_ID     = 0x4011                 # 16-bit hex PID, unique per product line
USB_MANUFACTURER   = "Custom Devices"       # Manufacturer string descriptor
USB_PRODUCT_NAME   = "Control Deck USB"     # Product name string descriptor
USB_SERIAL_NUMBER  = None                   # None = auto-generate from chip unique ID
USB_DEVICE_VERSION = 0x0100                 # Device release in BCD (0x0100 = v1.00)

# =============================================================================
# END USB DESCRIPTOR CONFIGURATION
# =============================================================================


# HID usage IDs
KEY_LEFT_CTRL = 0xE0
KEY_LEFT_SHIFT = 0xE1
KEY_LEFT_ALT = 0xE2
KEY_LEFT_GUI = 0xE3
KEY_RIGHT_CTRL = 0xE4
KEY_RIGHT_SHIFT = 0xE5
KEY_RIGHT_ALT = 0xE6
KEY_RIGHT_GUI = 0xE7

KEY_ENTER = 0x28
KEY_ESC = 0x29
KEY_BACKSPACE = 0x2A
KEY_TAB = 0x2B
KEY_SPACE = 0x2C
KEY_CAPS_LOCK = 0x39
KEY_F1 = 0x3A
KEY_F2 = 0x3B
KEY_F3 = 0x3C
KEY_F4 = 0x3D
KEY_F5 = 0x3E
KEY_F6 = 0x3F
KEY_F7 = 0x40
KEY_F8 = 0x41
KEY_F9 = 0x42
KEY_F10 = 0x43
KEY_F11 = 0x44
KEY_F12 = 0x45
KEY_PRINT_SCR = 0x46
KEY_SCROLL_LOCK = 0x47
KEY_PAUSE = 0x48
KEY_INSERT = 0x49
KEY_HOME = 0x4A
KEY_PAGE_UP = 0x4B
KEY_DELETE = 0x4C
KEY_END = 0x4D
KEY_PAGE_DOWN = 0x4E
KEY_RIGHT = 0x4F
KEY_LEFT = 0x50
KEY_DOWN = 0x51
KEY_UP = 0x52
KEY_NUM_LOCK = 0x53
KEY_APPLICATION = 0x65


_ASCII_PUNCT = {
    ' ': (0, 0x2C), '!': (KEY_LEFT_SHIFT, 0x1E),
    '"': (KEY_LEFT_SHIFT, 0x34), '#': (KEY_LEFT_SHIFT, 0x20),
    '$': (KEY_LEFT_SHIFT, 0x21), '%': (KEY_LEFT_SHIFT, 0x22),
    '&': (KEY_LEFT_SHIFT, 0x24), "'": (0, 0x34),
    '(': (KEY_LEFT_SHIFT, 0x26), ')': (KEY_LEFT_SHIFT, 0x27),
    '*': (KEY_LEFT_SHIFT, 0x25), '+': (KEY_LEFT_SHIFT, 0x2E),
    ',': (0, 0x36), '-': (0, 0x2D),
    '.': (0, 0x37), '/': (0, 0x38),
    ':': (KEY_LEFT_SHIFT, 0x33), ';': (0, 0x33),
    '<': (KEY_LEFT_SHIFT, 0x36), '=': (0, 0x2E),
    '>': (KEY_LEFT_SHIFT, 0x37), '?': (KEY_LEFT_SHIFT, 0x38),
    '@': (KEY_LEFT_SHIFT, 0x1F), '[': (0, 0x2F),
    '\\': (0, 0x31), ']': (0, 0x30),
    '^': (KEY_LEFT_SHIFT, 0x23), '_': (KEY_LEFT_SHIFT, 0x2D),
    '`': (0, 0x35), '{': (KEY_LEFT_SHIFT, 0x2F),
    '|': (KEY_LEFT_SHIFT, 0x31), '}': (KEY_LEFT_SHIFT, 0x30),
    '~': (KEY_LEFT_SHIFT, 0x35), '\n': (0, KEY_ENTER),
    '\r': (0, KEY_ENTER), '\t': (0, KEY_TAB),
    '\b': (0, KEY_BACKSPACE),
}


def char_to_hid(ch):
    """Map a single ASCII character to (modifier, usage_id). (0, 0) if unsupported."""
    c = ord(ch)
    if 0x61 <= c <= 0x7A:
        return 0, c - 0x61 + 0x04
    if 0x41 <= c <= 0x5A:
        return KEY_LEFT_SHIFT, c - 0x41 + 0x04
    if 0x31 <= c <= 0x39:
        return 0, c - 0x31 + 0x1E
    if c == 0x30:
        return 0, 0x27
    return _ASCII_PUNCT.get(ch, (0, 0))


def key(ch):
    """Return the bare HID usage ID for an ASCII character (no modifier)."""
    return char_to_hid(ch)[1]


# CDC serial wrapper
class SerialWrapper:
    def __init__(self):
        self._poll = select.poll()
        self._poll.register(sys.stdin, select.POLLIN)
        self._line_buf = ""

    def available(self):
        return len(self._poll.poll(0)) > 0

    def read_char(self):
        return sys.stdin.read(1) if self.available() else None

    def read_string(self):
        out = ""
        while self.available():
            out += sys.stdin.read(1)
        return out.strip()

    def readline(self):
        """Non-blocking. Returns a complete CR/LF-terminated line, or None."""
        while self.available():
            ch = sys.stdin.read(1)
            if ch in ("\r", "\n"):
                if self._line_buf:
                    line = self._line_buf
                    self._line_buf = ""
                    return line
            else:
                self._line_buf += ch
        return None

    def read_until(self, terminator="\n", timeout_ms=1000):
        deadline = time.ticks_add(time.ticks_ms(), timeout_ms)
        out = ""
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            ch = self.read_char()
            if ch is None:
                time.sleep_ms(1)
                continue
            if ch == terminator:
                return out
            out += ch
        return out if out else None

    def write(self, data):
        if isinstance(data, (bytes, bytearray)):
            data = data.decode("utf-8", "replace")
        sys.stdout.write(data)

    def print(self, text=""):
        sys.stdout.write(str(text))

    def println(self, text=""):
        sys.stdout.write(str(text) + "\r\n")

    def flush(self):
        try:
            sys.stdout.flush()
        except AttributeError:
            pass


# HID keyboard wrapper
class KeyboardWrapper:
    def __init__(self):
        self.intf = KeyboardInterface()
        self._held = []

    def _send(self):
        try:
            self.intf.send_keys(list(self._held))
        except Exception as e:
            sys.stdout.write("[KBD] send error: {}\r\n".format(e))

    def is_open(self):
        try:
            return self.intf.is_open()
        except AttributeError:
            return True

    def press(self, *keys):
        for k in keys:
            if k and k not in self._held:
                self._held.append(k)
        self._send()

    def release(self, *keys):
        changed = False
        for k in keys:
            if k in self._held:
                self._held.remove(k)
                changed = True
        if changed:
            self._send()

    def release_all(self):
        if self._held:
            self._held = []
            self._send()

    def tap(self, key_code, modifier=0, hold_ms=15):
        if modifier:
            self.press(modifier, key_code)
        else:
            self.press(key_code)
        time.sleep_ms(hold_ms)
        if modifier:
            self.release(key_code, modifier)
        else:
            self.release(key_code)

    def combo(self, *keys, hold_ms=30):
        added = [k for k in keys if k and k not in self._held]
        for k in added:
            self._held.append(k)
        self._send()
        time.sleep_ms(hold_ms)
        for k in added:
            if k in self._held:
                self._held.remove(k)
        self._send()

    def type(self, text, per_char_ms=15):
        for ch in text:
            mod, code = char_to_hid(ch)
            if not code:
                continue
            self.tap(code, mod, hold_ms=per_char_ms)
            time.sleep_ms(per_char_ms)

    def write(self, text):
        self.type(text)

    def print(self, text):
        self.type(text)

    def println(self, text=""):
        self.type(text + "\n")


# USB MIDI wrapper
class _MIDIBackend(MIDIInterface):
    def __init__(self, owner):
        super().__init__()
        self._owner = owner

    def on_open(self):
        super().on_open()
        if self._owner._on_open:
            try:
                self._owner._on_open()
            except Exception as e:
                sys.stdout.write("[MIDI] on_open cb error: {}\r\n".format(e))

    def on_note_on(self, channel, pitch, vel):
        if self._owner._on_note_on:
            try:
                self._owner._on_note_on(channel, pitch, vel)
            except Exception as e:
                sys.stdout.write("[MIDI] on_note_on cb error: {}\r\n".format(e))

    def on_note_off(self, channel, pitch, vel):
        if self._owner._on_note_off:
            try:
                self._owner._on_note_off(channel, pitch, vel)
            except Exception as e:
                sys.stdout.write("[MIDI] on_note_off cb error: {}\r\n".format(e))

    def on_control_change(self, channel, controller, value):
        if self._owner._on_control_change:
            try:
                self._owner._on_control_change(channel, controller, value)
            except Exception as e:
                sys.stdout.write("[MIDI] on_cc cb error: {}\r\n".format(e))


class MIDIWrapper:
    def __init__(self):
        self._on_open = None
        self._on_note_on = None
        self._on_note_off = None
        self._on_control_change = None
        self.intf = _MIDIBackend(self)

    def is_open(self):
        try:
            return self.intf.is_open()
        except AttributeError:
            return True

    def on_open(self, fn): self._on_open = fn
    def on_note_on(self, fn): self._on_note_on = fn
    def on_note_off(self, fn): self._on_note_off = fn
    def on_control_change(self, fn): self._on_control_change = fn

    def note_on(self, channel, note, velocity=127):
        try:
            self.intf.note_on(channel & 0x0F, note & 0x7F, velocity & 0x7F)
        except Exception as e:
            sys.stdout.write("[MIDI] note_on error: {}\r\n".format(e))

    def note_off(self, channel, note, velocity=0):
        try:
            self.intf.note_off(channel & 0x0F, note & 0x7F, velocity & 0x7F)
        except Exception as e:
            sys.stdout.write("[MIDI] note_off error: {}\r\n".format(e))

    def control_change(self, channel, controller, value):
        try:
            self.intf.control_change(channel & 0x0F,
                                     controller & 0x7F,
                                     value & 0x7F)
        except Exception as e:
            sys.stdout.write("[MIDI] cc error: {}\r\n".format(e))

    def program_change(self, channel, program):
        self._send_raw(0x0C, 0xC0 | (channel & 0x0F), program & 0x7F, 0x00)

    def pitch_bend(self, channel, value):
        v = max(0, min(0x3FFF, value + 0x2000))
        self._send_raw(0x0E, 0xE0 | (channel & 0x0F),
                       v & 0x7F, (v >> 7) & 0x7F)

    def all_notes_off(self, channel=0):
        self.control_change(channel, 123, 0)

    def play_note(self, channel, note, duration_ms=200, velocity=127):
        self.note_on(channel, note, velocity)
        time.sleep_ms(duration_ms)
        self.note_off(channel, note)

    def _send_raw(self, cin, status, b1, b2):
        try:
            packet = bytes([cin, status, b1, b2])
            if hasattr(self.intf, "send_event"):
                self.intf.send_event(packet)
            elif hasattr(self.intf, "_tx_event"):
                self.intf._tx_event(packet)
            else:
                self.intf._send(packet)
        except Exception as e:
            sys.stdout.write("[MIDI] raw send error: {}\r\n".format(e))


# Composite device controller
class ControlDeckUSB:
    def __init__(self):
        self.serial = SerialWrapper()
        self.keyboard = KeyboardWrapper()
        self.midi = MIDIWrapper()
        self._active = False

    def begin(self, timeout_s=5.0):
        if self._active:
            return
        self.serial.println("Initializing composite USB (CDC + HID + MIDI)...")
        self.serial.println(
            "  Identity: VID=0x{:04X} PID=0x{:04X}  '{}' / '{}'".format(
                USB_VENDOR_ID if USB_VENDOR_ID is not None else 0,
                USB_PRODUCT_ID if USB_PRODUCT_ID is not None else 0,
                USB_MANUFACTURER or "(default)",
                USB_PRODUCT_NAME or "(default)",
            )
        )
        usb.device.get().init(
            self.keyboard.intf,
            self.midi.intf,
            builtin_driver=True,
            id_vendor=USB_VENDOR_ID,
            id_product=USB_PRODUCT_ID,
            manufacturer_str=USB_MANUFACTURER,
            product_str=USB_PRODUCT_NAME,
            serial_str=USB_SERIAL_NUMBER,
            bcd_device=USB_DEVICE_VERSION,
        )

        deadline = time.ticks_add(time.ticks_ms(), int(timeout_s * 1000))
        while True:
            if self._enumerated():
                break
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                self.serial.println(
                    "[WARN] Host did not enumerate within {}s; continuing.".format(timeout_s)
                )
                break
            time.sleep_ms(50)

        time.sleep_ms(300)
        self._active = True
        self.serial.println("USB Composite Device Ready.")

    def _enumerated(self):
        try:
            if self.keyboard.is_open() and self.midi.is_open():
                return True
        except Exception:
            pass
        try:
            return usb.device.get().active()
        except Exception:
            return False

    def is_active(self):
        return self._active and self._enumerated()

    def shutdown(self):
        try:
            self.keyboard.release_all()
        except Exception:
            pass
        try:
            self.midi.all_notes_off(0)
        except Exception:
            pass