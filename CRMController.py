"""
CRMController.py
Controller class for the IoT CRM Pico 2W system.
Implements Option B by default (load customers at startup, fetch contacts &
activities when a client is selected), and also includes loadAllData() for Option A.
Supports 5-level drill-down with summary counts, Back button, 0-count guards,
loading/error feedback, and 16x2 LCD text fitting.
"""

import time
from CRMModels import Customer, Contact, Activity

# Colors (R, G, B)
COLOR_YELLOW = (255, 180, 0)
COLOR_BLUE = (0, 80, 255)
COLOR_GREEN = (0, 255, 0)
COLOR_RED = (255, 0, 0)
COLOR_CYAN = (0, 200, 200)

# Drill-down levels
LEVEL_CLIENT_BROWSE = "CLIENT_BROWSE"
LEVEL_CONTACT_SUMMARY = "CONTACT_SUMMARY"
LEVEL_CONTACT_BROWSE = "CONTACT_BROWSE"
LEVEL_ACTIVITY_SUMMARY = "ACTIVITY_SUMMARY"
LEVEL_ACTIVITY_BROWSE = "ACTIVITY_BROWSE"


class CRMController:
    def __init__(
        self,
        net,
        nextButton,
        selectButton,
        backButton,
        display,
        lightStrip,
        buzzer,
        baseUrl="https://iacademy.oracle.com/ords/ism6205/customer",
        ssid="",
        password="",
        mode="A",
    ):
        self.net = net
        self.nextButton = nextButton
        self.selectButton = selectButton
        self.backButton = backButton
        self.display = display
        self.lightStrip = lightStrip
        self.buzzer = buzzer

        self.baseUrl = baseUrl.rstrip("/")
        self.ssid = ssid
        self.password = password
        self.mode = mode  # "B" (on-demand, default) or "A" (preload all)

        self.customers = []
        self.customerIndex = 0
        self.contactIndex = 0
        self.activityIndex = 0
        self.selectedCustomer = None
        self.selectedContact = None
        self.level = LEVEL_CLIENT_BROWSE

        # Queue button presses from IRQ so network/I2C calls run safely in main loop
        self._pendingAction = None

        # Register button handlers without modifying PicoLibrary Button.py
        self.nextButton.setHandler(self)
        self.selectButton.setHandler(self)
        self.backButton.setHandler(self)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _extractItems(self, data):
        if data is None:
            return None
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            if "items" in data and isinstance(data["items"], list):
                return data["items"]
            return [data]
        return []

    def fitText(self, text, maxLen=16):
        s = "" if text is None else str(text)
        if len(s) <= maxLen:
            return s
        if maxLen <= 3:
            return s[:maxLen]
        return s[: maxLen - 3] + "..."

    def showLoading(self, msg):
        print(f"[CRMController -> LCDDisplay] showText({msg})")
        print("[CRMController -> LightStrip] setColor(BLUE)")
        self.display.clear()
        self.display.showText(self.fitText(msg, 16), 0, 0)
        self.lightStrip.setColor(COLOR_BLUE)

    def showError(self, msg):
        print(f"[CRMController -> LCDDisplay] showText({msg})")
        print("[CRMController -> LightStrip] setColor(RED)")
        print("[CRMController -> PassiveBuzzer] beep(400, 0.3)")
        self.display.clear()
        self.display.showText(self.fitText(msg, 16), 0, 0)
        self.lightStrip.setColor(COLOR_RED)
        self.buzzer.beep(400, 0.3)

    def updateCountFeedback(self, count):
        self.lightStrip.off()
        if count == 0:
            print("[CRMController -> LightStrip] setColor(RED) (count == 0)")
            print("[CRMController -> PassiveBuzzer] beep(400, 0.2)")
            self.lightStrip.setColor(COLOR_RED)
            self.buzzer.beep(400, 0.2)
        else:
            print(f"[CRMController -> LightStrip] setColor(GREEN, numPixels={count})")
            self.lightStrip.setColor(COLOR_GREEN, numPixels=count)

    # ------------------------------------------------------------------
    # Startup & API Loading (Option A & Option B)
    # ------------------------------------------------------------------
    def start(self):
        print("[CRMController -> LCDDisplay] showText('Connecting...')")
        print("[CRMController -> LightStrip] setColor(YELLOW)")
        self.display.clear()
        self.display.showText("Connecting...", 0, 0)
        self.lightStrip.setColor(COLOR_YELLOW)

        try:
            print(f"[CRMController -> Net] connect('{self.ssid}', '***')")
            self.net.connect(self.ssid, self.password)
            ip = self.net.getLocalIp()
            print(f"[Net -> CRMController] ipAddress = {ip}")
        except Exception as e:
            print(f"[Net -> CRMController] Connection failed: {e}")
            self.showError("WiFi Error")
            return False

        self.showLoading("Loading...")

        # Check API version
        version_url = f"{self.baseUrl}/version"
        print(f"[CRMController -> Net] getJson('{version_url}')")
        ver_data = self.net.getJson(version_url)
        if ver_data is None:
            self.showError("API Error")
            return False
        print(f"[CustomerAPI -> Net -> CRMController] versionJson = {ver_data}")

        # Load data according to selected option ("A" or "B")
        if self.mode.upper() == "A":
            ok = self.loadAllData()
        else:
            ok = self.loadCustomersOnly()

        if not ok:
            return False

        if not self.customers:
            self.showError("No Customers")
            return False

        self.customerIndex = 0
        self.level = LEVEL_CLIENT_BROWSE
        self.showClientBrowse()
        return True

    def loadAllData(self):
        """Option A: Retrieve all customers, activities, and contacts upfront."""
        if not self.loadCustomersOnly():
            return False
        
        for cust in self.customers:
            c_url = f"{self.baseUrl}/get_contacts/{cust.customerId}"
            print(f"[CRMController -> Net] getJson('{c_url}')")
            c_raw = self.net.getJson(c_url)
            c_items = self._extractItems(c_raw)
            if c_items is None:
                self.showError("Load Error")
                return False
            for item in c_items:
                cust.addContact(Contact.from_json(item, cust.customerId))
                
            a_url = f"{self.baseUrl}/get_activities/{cust.customerId}"
            print(f"[CRMController -> Net] getJson('{a_url}')")
            a_raw = self.net.getJson(a_url)
            a_items = self._extractItems(a_raw)
            if a_items is None:
                self.showError("Load Error")
                return False
            for item in a_items:
                cust.addActivity(Activity.from_json(item, cust.customerId))

            cust.detailsLoaded = True
            print(
                f"[CRMController -> Customer] {cust.name}: "
                f"{cust.getContactCount()} contacts, {cust.getActivityCount()} activities"
            )
            
        return True

    def loadCustomersOnly(self):
        """Option B: Retrieve all customers only at startup."""
        url = f"{self.baseUrl}/get_customers"
        print(f"[CRMController -> Net] getJson('{url}')")
        raw = self.net.getJson(url)
        items = self._extractItems(raw)
        if items is None:
            self.showError("Load Error")
            return False

        self.customers = [Customer.from_json(item) for item in items]
        print(f"[CRMController -> Customer] Created {len(self.customers)} Customer objects")
        return True

    def loadCustomerDetails(self, custId):
        """Option B: Retrieve contacts and activities when a client is selected."""
        cust = self.selectedCustomer
        if cust is None:
            return False
        if cust.detailsLoaded:
            print(f"[CRMController -> Customer] Using cached details for {cust.name}")
            return True

        self.showLoading("Loading...")

        contacts_url = f"{self.baseUrl}/get_contacts/{custId}"
        print(f"[CRMController -> Net] getJson('{contacts_url}')")
        c_raw = self.net.getJson(contacts_url)
        c_items = self._extractItems(c_raw)
        if c_items is None:
            self.showError("Load Error")
            return False

        cust.contacts = []
        for item in c_items:
            cust.addContact(Contact.from_json(item, custId))
        print(f"[CRMController -> Customer] addContact x{cust.getContactCount()} for {cust.name}")

        activities_url = f"{self.baseUrl}/get_activities/{custId}"
        print(f"[CRMController -> Net] getJson('{activities_url}')")
        a_raw = self.net.getJson(activities_url)
        a_items = self._extractItems(a_raw)
        if a_items is None:
            self.showError("Load Error")
            return False

        cust.activities = []
        for item in a_items:
            cust.addActivity(Activity.from_json(item, custId))
        print(f"[CRMController -> Customer] addActivity x{cust.getActivityCount()} for {cust.name}")

        cust.detailsLoaded = True
        return True

    # ------------------------------------------------------------------
    # Display Screens (5 Drill-Down Levels)
    # ------------------------------------------------------------------
    def showClientBrowse(self):
        self.level = LEVEL_CLIENT_BROWSE
        cust = self.customers[self.customerIndex]
        line0 = self.fitText(f"Client {self.customerIndex + 1}/{len(self.customers)}", 16)
        line1 = self.fitText(cust.name, 16)
        print(f"[CRMController -> LCDDisplay] {line0} | {line1}")
        self.display.clear()
        self.display.showText(line0, 0, 0)
        self.display.showText(line1, 1, 0)
        self.lightStrip.off()
        self.lightStrip.setColor(COLOR_CYAN, numPixels=1)

    def showContactSummary(self):
        self.level = LEVEL_CONTACT_SUMMARY
        count = self.selectedCustomer.getContactCount()
        print(f"[Customer -> CRMController] getContactCount() -> {count}")
        line0 = self.fitText(self.selectedCustomer.name, 16)
        line1 = self.fitText(f"{count} contacts", 16)
        print(f"[CRMController -> LCDDisplay] {line0} | {line1}")
        self.display.clear()
        self.display.showText(line0, 0, 0)
        self.display.showText(line1, 1, 0)
        self.updateCountFeedback(count)

    def showContactBrowse(self):
        self.level = LEVEL_CONTACT_BROWSE
        contacts = self.selectedCustomer.contacts
        contact = contacts[self.contactIndex]
        self.selectedContact = contact
        top, bottom = contact.getDisplayText()
        line0 = self.fitText(f"C{self.contactIndex + 1}: {top}", 16)
        line1 = self.fitText(bottom, 16)
        print(f"[CRMController -> LCDDisplay] {line0} | {line1}")
        self.display.clear()
        self.display.showText(line0, 0, 0)
        self.display.showText(line1, 1, 0)

    def showActivitySummary(self):
        self.level = LEVEL_ACTIVITY_SUMMARY
        count = self.selectedCustomer.getActivityCount()
        print(f"[Customer -> CRMController] getActivityCount() -> {count}")
        line0 = self.fitText(self.selectedCustomer.name, 16)
        line1 = self.fitText(f"{count} activities", 16)
        print(f"[CRMController -> LCDDisplay] {line0} | {line1}")
        self.display.clear()
        self.display.showText(line0, 0, 0)
        self.display.showText(line1, 1, 0)
        self.updateCountFeedback(count)

    def showActivityBrowse(self):
        self.level = LEVEL_ACTIVITY_BROWSE
        activities = self.selectedCustomer.activities
        act = activities[self.activityIndex]
        top, bottom = act.getDisplayText()
        line0 = self.fitText(f"A{self.activityIndex + 1}: {top}", 16)
        line1 = self.fitText(bottom, 16)
        print(f"[CRMController -> LCDDisplay] {line0} | {line1}")
        self.display.clear()
        self.display.showText(line0, 0, 0)
        self.display.showText(line1, 1, 0)

    # ------------------------------------------------------------------
    # Navigation Actions (Next / Select / Back)
    # ------------------------------------------------------------------
    def nextItem(self):
        if not self.customers:
            return
        if self.level == LEVEL_CLIENT_BROWSE:
            self.customerIndex = (self.customerIndex + 1) % len(self.customers)
            self.showClientBrowse()
        elif self.level == LEVEL_CONTACT_BROWSE:
            contacts = self.selectedCustomer.contacts
            if contacts:
                self.contactIndex = (self.contactIndex + 1) % len(contacts)
                self.showContactBrowse()
        elif self.level == LEVEL_ACTIVITY_BROWSE:
            activities = self.selectedCustomer.activities
            if activities:
                self.activityIndex = (self.activityIndex + 1) % len(activities)
                self.showActivityBrowse()

    def selectItem(self):
        if not self.customers:
            return
        if self.level == LEVEL_CLIENT_BROWSE:
            self.selectedCustomer = self.customers[self.customerIndex]
            if self.mode.upper() == "B":
                ok = self.loadCustomerDetails(self.selectedCustomer.customerId)
                if not ok:
                    return
            self.contactIndex = 0
            self.activityIndex = 0
            self.showContactSummary()

        elif self.level == LEVEL_CONTACT_SUMMARY:
            count = self.selectedCustomer.getContactCount()
            if count == 0:
                # Guard: stay on summary and alert user
                print("[CRMController] 0 contacts — staying on summary")
                self.updateCountFeedback(0)
                return
            self.contactIndex = 0
            self.showContactBrowse()

        elif self.level == LEVEL_CONTACT_BROWSE:
            self.activityIndex = 0
            self.showActivitySummary()

        elif self.level == LEVEL_ACTIVITY_SUMMARY:
            count = self.selectedCustomer.getActivityCount()
            if count == 0:
                # Guard: stay on summary and alert user
                print("[CRMController] 0 activities — staying on summary")
                self.updateCountFeedback(0)
                return
            self.activityIndex = 0
            self.showActivityBrowse()

    def goBack(self):
        if not self.customers:
            return
        if self.level == LEVEL_ACTIVITY_BROWSE:
            self.showActivitySummary()
        elif self.level == LEVEL_ACTIVITY_SUMMARY:
            if self.selectedCustomer.getContactCount() > 0:
                self.showContactBrowse()
            else:
                self.showContactSummary()
        elif self.level == LEVEL_CONTACT_BROWSE:
            self.showContactSummary()
        elif self.level == LEVEL_CONTACT_SUMMARY:
            self.showClientBrowse()

    # ------------------------------------------------------------------
    # Button Event Handling & Main Loop
    # ------------------------------------------------------------------
    def buttonPressed(self, name):
        self._pendingAction = name
        
    def buttonReleased(self, name):
        pass

    def processPending(self):
        action = self._pendingAction
        if action is None:
            return
        self._pendingAction = None
        print(f"[Actor -> CRMController] buttonPressed('{action}')")
        if action == "next":
            self.nextItem()
        elif action == "select":
            self.selectItem()
        elif action == "back":
            self.goBack()

    def run(self):
        if not self.start():
            print("[CRMController] Startup failed.")
            return
        print("[CRMController] Ready. Use Next / Select / Back buttons.")
        while True:
            self.processPending()
            time.sleep_ms(50)
