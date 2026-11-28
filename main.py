"""
main.py
Entry point for the IoT CRM Raspberry Pi Pico 2W project.
Imports Wi-Fi credentials from secrets.py and hardware classes from PicoLibrary
without modifying any PicoLibrary files.
"""

from secrets import SSID, PASSWORD
from Net import Net

# try:
    from Displays import LCDDisplay
    from LightStrip import LightStrip
    from Buzzer import PassiveBuzzer
    from Button import Button
except ImportError:
    from PicoLibrary import LCDDisplay, LightStrip, PassiveBuzzer, Button

from CRMController import CRMController


# ---------------------------------------------------------------------
# Hardware Pin Configuration (adjust these to match your Pico 2W wiring)
# ---------------------------------------------------------------------
PIN_LCD_SDA = 0
PIN_LCD_SCL = 1
LCD_I2C_ADDR = 0x27

PIN_LIGHTSTRIP = 28
NUM_LEDS = 8

PIN_BUZZER = 15

PIN_BTN_NEXT = 14
PIN_BTN_SELECT = 13
PIN_BTN_BACK = 12

# Choose "ism6205" or "ism6106"
API_BASE_URL = "https://iacademy.oracle.com/ords/ism6205/customer"

# "A" = Preload all customers, activities, and contacts at startup (Sequence 1 / Option A)
# "B" = Load customers at startup, fetch contacts & activities on select (Sequence 2 / Option B)
CRM_MODE = "A"


def main():
    print("=" * 50)
    print("Starting IoT CRM System...")
    print("=" * 50)

    net = Net()
    display = LCDDisplay(sda=PIN_LCD_SDA, scl=PIN_LCD_SCL)
    light_strip = LightStrip(pin=PIN_LIGHTSTRIP, numleds=NUM_LEDS, name="LightStrip")
    buzzer = PassiveBuzzer(pin=PIN_BUZZER, name="PassiveBuzzer")

    next_btn = Button(PIN_BTN_NEXT, "next")
    select_btn = Button(PIN_BTN_SELECT,"select")
    back_btn = Button(PIN_BTN_BACK,"back")

    controller = CRMController(
        net=net,
        nextButton=next_btn,
        selectButton=select_btn,
        backButton=back_btn,
        display=display,
        lightStrip=light_strip,
        buzzer=buzzer,
        baseUrl=API_BASE_URL,
        ssid=SSID,
        password=PASSWORD,
        mode=CRM_MODE,
    )
    controller.run()


if __name__ == "__main__":
    main()
