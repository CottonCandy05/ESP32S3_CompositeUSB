import network
import time
import mip

# Replace these with your actual Wi-Fi credentials
SSID = "YOUR_WIFI_SSID"
PASSWORD = "YOUR_WIFI_PASSWORD"

# The required USB libraries for the composite_USB driver
PACKAGES = [
    "usb-device-keyboard",
    "usb-device-midi",
]

def connect_wifi(ssid, pw, timeout=20):
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if wlan.isconnected():
        print("Already connected:", wlan.ifconfig()[0])
        return wlan

    print(f"Connecting to {ssid} ...", end="")
    wlan.connect(ssid, pw)
    t0 = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), t0) > timeout * 1000:
            raise RuntimeError("WiFi connect timed out. Check your SSID and Password.")
        time.sleep(0.5)
        print(".", end="")
    print("\nConnected. IP:", wlan.ifconfig()[0])
    return wlan

def install_all(pkgs):
    for p in pkgs:
        print(f"\n>>> mip install {p}")
        try:
            mip.install(p)
            print(f"   ✓ {p} installed")
        except Exception as e:
            print(f"   ✗ {p} failed: {e}")

# Execute the connection and installation
connect_wifi(SSID, PASSWORD)
install_all(PACKAGES)

print("\nAll done. Soft-reboot (Ctrl-D) or power-cycle before importing control_deck.")