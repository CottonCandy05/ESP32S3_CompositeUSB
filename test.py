"""
test.py - Interactive tester for composite_USB.

Connect to the device's CDC virtual serial port (PuTTY, Thonny, mpremote, etc.)
and send commands. HID keystrokes land in whichever window has focus on your
PC - NOT in the terminal you're typing into. The demo commands include a
2-second countdown so you can click into Notepad before typing begins.

Basic commands (Arduino-compatible):
  k        demo: types 'Hello' after a 2s focus countdown
  m        demo: MIDI middle C (note 60)
  help     show this message
  quit     exit the loop

Anything else sent is typed out as keystrokes (also with a focus countdown).
Example: send 'Hello, World!' -> 'Hello, World!' appears in the focused window.

Advanced commands (prefix with ':'):
  :press <hex>[,<hex>..]    hold one or more keys
  :release [<hex>..]        release specified keys, or all if empty
  :combo <h1>+<h2>+..       key chord, e.g. :combo e0+06  (Ctrl+C)
  :tap <hex> [mod_hex]      single tap, e.g. :tap 28      (Enter)
  :note <num> [vel] [ms]    MIDI note on ch.0
  :cc <ctrl> <val>          MIDI control change on ch.0
  :pc <program>             MIDI program change on ch.0
  :pb <value>               MIDI pitch bend on ch.0 (-8192..+8191)
  :status                   show device state
  :panic                    release all keys + all-notes-off
"""

import time
import composite_USB as cd


HELP = (
    "\r\n=== composite_USB Test ===\r\n"
    "HID keystrokes go to the focused window on your PC, not to this terminal.\r\n"
    "Basic:  k | m | help | quit\r\n"
    "Any other text is typed out as keystrokes (focus switch countdown shown).\r\n"
    "Advanced: :press :release :combo :tap :note :cc :pc :pb :status :panic\r\n"
)


def _int(s):
    s = s.strip().lower()
    if s.startswith("0x"):
        return int(s, 16)
    try:
        return int(s)
    except ValueError:
        return int(s, 16)


def _countdown(deck, what, seconds=2):
    deck.serial.println(">>> HID: {} - switch focus to target window NOW".format(what))
    for n in range(seconds, 0, -1):
        deck.serial.println("    {}...".format(n))
        time.sleep(1)


def _do_advanced(deck, body):
    parts = body.split(None, 1)
    op = parts[0].lower() if parts else ""
    arg = parts[1] if len(parts) > 1 else ""

    if op == "press":
        _countdown(deck, "pressing keys", 2)
        for tok in arg.split(","):
            if tok.strip():
                deck.keyboard.press(_int(tok))
        deck.serial.println("pressed.")

    elif op == "release":
        if arg.strip():
            for tok in arg.split(","):
                if tok.strip():
                    deck.keyboard.release(_int(tok))
        else:
            deck.keyboard.release_all()
        deck.serial.println("released.")

    elif op == "combo":
        codes = [_int(t) for t in arg.split("+") if t.strip()]
        if codes:
            _countdown(deck, "firing combo", 2)
            deck.keyboard.combo(*codes)
            deck.serial.println("chord sent: " + str(codes))

    elif op == "tap":
        toks = arg.split()
        if not toks:
            deck.serial.println("usage: :tap <hex> [mod_hex]")
            return
        k = _int(toks[0])
        m = _int(toks[1]) if len(toks) > 1 else 0
        _countdown(deck, "tapping key", 2)
        deck.keyboard.tap(k, m)
        deck.serial.println("tapped.")

    elif op == "note":
        toks = arg.split()
        if not toks:
            deck.serial.println("usage: :note <num> [vel] [ms]")
            return
        n  = _int(toks[0])
        v  = _int(toks[1]) if len(toks) > 1 else 127
        ms = _int(toks[2]) if len(toks) > 2 else 200
        deck.midi.play_note(0, n, ms, v)
        deck.serial.println("note played.")

    elif op == "cc":
        toks = arg.split()
        if len(toks) < 2:
            deck.serial.println("usage: :cc <ctrl> <val>")
            return
        deck.midi.control_change(0, _int(toks[0]), _int(toks[1]))
        deck.serial.println("cc sent.")

    elif op == "pc":
        if not arg.strip():
            deck.serial.println("usage: :pc <program>")
            return
        deck.midi.program_change(0, _int(arg))
        deck.serial.println("pc sent.")

    elif op == "pb":
        if not arg.strip():
            deck.serial.println("usage: :pb <value>")
            return
        deck.midi.pitch_bend(0, _int(arg))
        deck.serial.println("pb sent.")

    elif op == "panic":
        deck.shutdown()
        deck.serial.println("panic: all clear.")

    elif op == "status":
        deck.serial.println("active={} kbd_open={} midi_open={}".format(
            deck.is_active(),
            deck.keyboard.is_open(),
            deck.midi.is_open(),
        ))

    else:
        deck.serial.println("unknown advanced command: " + op)


def main():
    deck = cd.ControlDeckUSB()
    deck.begin()
    deck.serial.print(HELP)
    deck.serial.println("Awaiting input...")

    try:
        while True:
            if deck.serial.available():
                cmd = deck.serial.read_string()
                if not cmd:
                    continue
                deck.serial.println("I received: " + repr(cmd))

                if cmd in ("help", "?", "h"):
                    deck.serial.print(HELP)

                elif cmd in ("quit", "exit"):
                    break

                elif cmd == "k":
                    _countdown(deck, "typing 'Hello'")
                    deck.keyboard.type("Hello")
                    deck.serial.println("Done.")

                elif cmd == "m":
                    deck.serial.println("MIDI: middle C (note 60)...")
                    deck.midi.play_note(0, 60, 200, 127)
                    deck.serial.println("Done.")

                elif cmd.startswith(":"):
                    try:
                        _do_advanced(deck, cmd[1:])
                    except Exception as e:
                        deck.serial.println("ERR: " + repr(e))
                        deck.keyboard.release_all()

                else:
                    _countdown(deck, "typing " + repr(cmd))
                    deck.keyboard.type(cmd)
                    deck.serial.println("Done.")

            time.sleep_ms(10)

    except KeyboardInterrupt:
        deck.serial.println("Interrupted.")
    finally:
        deck.shutdown()
        deck.serial.println("Test exiting.")


main()
