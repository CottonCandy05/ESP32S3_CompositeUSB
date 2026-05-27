================================================================================
  Custom MicroPython Firmware & USB Library
  Target Board:        ESP32-S3 (8MB / 16MB Octal PSRAM supported)
  USB Capabilities:    Native CDC (Serial) + HID Keyboard + USB MIDI
================================================================================

This package contains a custom-compiled MicroPython OS (v1.29) configured
specifically to support dynamic, multi-endpoint USB composite devices on the
ESP32-S3.

It solves the standard limitation of MicroPython by allowing the native REPL
(Virtual Serial Port) to remain active while simultaneously exposing
hardware-level HID Keyboard and USB MIDI Audio Class endpoints to the host PC.

The included Python library (composite_USB.py) abstracts the complex USB
descriptor byte-arrays, allowing you to trigger keystrokes, multi-key combos,
and MIDI note events with simple, Arduino-like commands.

--------------------------------------------------------------------------------
  FOLDER CONTENTS
--------------------------------------------------------------------------------

    compositeUSB/
    |-- Extras/
    |   |-- demo                     (Video demonstration of the workflow)
    |   `-- putty-64bit-...          (Terminal client for testing)
    |-- Firmware/
    |   |-- bootloader.bin       
    |   |-- partition-table.bin  
    |   `-- micropython.bin      
    |-- composite_USB.py             (The core driver library)
    |-- dependency.py                (Wi-Fi installer for required packages)
    |-- test.py                      (Interactive CLI testing script)
    `-- readme.txt               

================================================================================
  STEP 1 -- ERASE AND FLASH THE FIRMWARE
================================================================================

You will need esptool installed on your PC. If you don't have it yet:

    > python -m pip install esptool

1. Connect your ESP32-S3 to your PC via USB and note its COM port (Device
   Manager on Windows, or ls /dev/tty* on Linux/Mac).

2. Put the board into Download Mode:
       Hold the BOOT button  ->  Press and release RESET  ->  Release BOOT

3. Open a Command Prompt / PowerShell, navigate into the compositeUSB folder, 
   and ERASE the flash completely. This is mandatory to prevent boot-loops:

       > python -m esptool --chip esp32s3 --port COMPORT erase_flash

   Replace COMPORT with your actual port, e.g. COM6 on Windows.

4. Put the board back into Download Mode again (BOOT + RESET + release BOOT).

5. Flash the new custom firmware with this single command (run it from inside 
   the compositeUSB folder so the relative paths resolve correctly):

       > python -m esptool --chip esp32s3 --port COMPORT -b 460800 --before default_reset --after hard_reset write_flash --flash_mode dio --flash_size 4MB --flash_freq 80m 0x0 Firmware/bootloader.bin 0x8000 Firmware/partition-table.bin 0x10000 Firmware/micropython.bin

6. Once flashing completes, press the RESET button on the board to boot
   normally.

================================================================================
  STEP 2 -- INSTALL USB DEPENDENCIES
================================================================================

1. Open your MicroPython IDE (Thonny is recommended) and connect to the board.
2. Open dependency.py in your IDE.
3. Edit the SSID and PASSWORD variables to match your local Wi-Fi.
4. Hit "Run".
5. The board will connect to the internet and permanently download the required 
   usb-device-keyboard and usb-device-midi packages into its /lib folder.
   Wait until you see the "All done" message.

================================================================================
  STEP 3 -- RUN THE HARDWARE SHOWCASE
================================================================================

Because activating new USB hardware endpoints forces the ESP32 to disconnect 
and re-enumerate on the host PC, Thonny will crash/disconnect during testing. 
This is normal. We will use PuTTY to interact with the device safely.

1. Upload composite_USB.py and test.py to the board's ROOT directory.
2. Open test.py in Thonny and hit "Run". 
3. As soon as you see "Initializing composite USB...", CLOSE THONNY COMPLETELY.
4. Wait 3 seconds. You should hear the Windows "USB Connected" chime.
5. Install and open PuTTY (installer provided in the Extras folder).
   - Go to Terminal in the left menu.
   - Set "Local echo" to "Force on".
   - Set "Local line editing" to "Force on".
   - Go to Session, select Serial, enter your COM port, and set Speed 115200.
   - Click "Open".

6. You are now communicating with the ESP32-S3's virtual serial port! 
   - Type k and press Enter. Quickly click into a blank Notepad window. 
     The ESP32 will type "Hello".
   - Type :combo 0xe0+0x04 and press Enter. The ESP32 will execute Ctrl+A.
   - Type m and press Enter. The ESP32 will send a MIDI Note On/Off command.

================================================================================
  DEPLOYING YOUR OWN CODE
================================================================================

To use this library in your own projects, import it and call .begin():

    import time
    import composite_USB
    
    deck = composite_USB.ControlDeckUSB()
    deck.begin() # Re-enumerates the USB stack. Thonny will disconnect here!
    
    # 1. Type a full string automatically
    deck.keyboard.type("Automated Password 123!\n")
    
    # 2. Fire a complex shortcut (Ctrl + Shift + M)
    deck.keyboard.combo(composite_USB.KEY_LEFT_CTRL, composite_USB.KEY_LEFT_SHIFT, 0x10)
    
    # 3. Trigger a MIDI Note (Channel 0, Note 60, Velocity 127)
    deck.midi.note_on(0, 60, 127)
    time.sleep(0.5)
    deck.midi.note_off(0, 60)

================================================================================
  TROUBLESHOOTING
================================================================================

  SYMPTOM: "OSError: -202" when running dependency.py
  CAUSE:   The board could not reach the internet. 
  FIX:     Double-check your Wi-Fi SSID and Password.

  SYMPTOM: Thonny throws "ConnectionError: EOF" and the board crashes.
  CAUSE:   This is expected behavior. When deck.begin() runs, the USB port
           resets at the hardware level. Thonny panics when the port vanishes.
  FIX:     Run the script, close Thonny, and use a standard serial monitor 
           like PuTTY or the Arduino IDE Serial Monitor instead.

  SYMPTOM: Typing :tap 0x28 in PuTTY outputs weird text like y:tap.
  CAUSE:   PuTTY is sending characters instantly instead of waiting for Enter.
  FIX:     Ensure "Local echo" and "Local line editing" are forced ON in 
           PuTTY's Terminal settings.

  SYMPTOM: Board resets in a continuous loop immediately after flashing.
  FIX:     You skipped the erase_flash step. Erase the flash completely 
           and re-flash from Step 1.

================================================================================

All code and firmware was rigorously tested on a bare ESP32-S3 to eliminate
software bugs before delivery. Thank you for the project!
================================================================================