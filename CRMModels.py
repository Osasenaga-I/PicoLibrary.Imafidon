"""
CRMModels.py
Model classes (Customer, Contact, Activity) for the IoT CRM Pico 2W project.
Matches the UML Class Diagram attributes and operations.
"""


def _pick(data, keys, default=""):
    """Return the first matching non-None field from a JSON dict."""
    if not isinstance(data, dict):
        return default
    for k in keys:
        if k in data and data[k] is not None:
            return data[k]
    return default


class Contact:
    def __init__(self, contactId, customerId, name, role="", email="", phone=""):
        self.contactId = contactId
        self.customerId = customerId
        self.name = str(name)
        self.role = str(role)
        self.email = str(email)
        self.phone = str(phone)

    @classmethod
    def from_json(cls, data, fallback_customer_id=None):
        contact_id = _pick(data, ["contact_id", "id", "CONTACT_ID", "ID"], 0)
        customer_id = _pick(
            data,
            ["customer_id", "cust_id", "CUSTOMER_ID", "CUST_ID"],
            fallback_customer_id,
        )
        name = _pick(
            data,
            ["contact_name", "name", "full_name", "CONTACT_NAME", "NAME"],
            "Unknown Contact",
        )
        # Handle first_name / last_name if separate in API
        if name == "Unknown Contact":
            first = _pick(data, ["first_name", "FIRST_NAME"], "")
            last = _pick(data, ["last_name", "LAST_NAME"], "")
            if first or last:
                name = f"{first} {last}".strip()

        role = _pick(data, ["role", "title", "position", "ROLE", "TITLE"], "")
        email = _pick(data, ["email", "EMAIL"], "")
        phone = _pick(data, ["phone", "phone_number", "PHONE"], "")
        return cls(contact_id, customer_id, name, role, email, phone)

    def getDisplayText(self):
        if self.role:
            return (self.name, self.role)
        if self.email:
            return (self.name, self.email)
        return (self.name, self.phone)


class Activity:
    def __init__(self, activityId, customerId, title, activityDate="", notes=""):
        self.activityId = activityId
        self.customerId = customerId
        self.title = str(title)
        self.activityDate = str(activityDate)
        self.notes = str(notes)

    @classmethod
    def from_json(cls, data, fallback_customer_id=None):
        activity_id = _pick(data, ["activity_id", "id", "ACTIVITY_ID", "ID"], 0)
        customer_id = _pick(
            data,
            ["customer_id", "cust_id", "CUSTOMER_ID", "CUST_ID"],
            fallback_customer_id,
        )
        title = _pick(
            data,
            ["title", "subject", "activity_type", "type", "name", "TITLE", "SUBJECT", "ACTIVITY_TYPE"],
            "Activity",
        )
        activity_date = _pick(
            data,
            ["activity_date", "date", "created_on", "ACTIVITY_DATE", "DATE"],
            "",
        )
        notes = _pick(
            data,
            ["notes", "description", "comments", "status", "NOTES", "DESCRIPTION"],
            "",
        )
        return cls(activity_id, customer_id, title, activity_date, notes)

    def getDisplayText(self):
        if self.activityDate:
            return (self.title, self.activityDate)
        return (self.title, self.notes)


class Customer:
    def __init__(self, customerId, name):
        self.customerId = customerId
        self.name = str(name)
        self.contacts = []
        self.activities = []
        self.detailsLoaded = False

    @classmethod
    def from_json(cls, data):
        customer_id = _pick(
            data,
            ["customer_id", "cust_id", "id", "CUSTOMER_ID", "CUST_ID", "ID"],
            0,
        )
        name = _pick(
            data,
            ["customer_name", "cust_name", "company_name", "name", "CUSTOMER_NAME", "COMPANY_NAME", "NAME"],
            f"Customer {customer_id}",
        )
        return cls(customer_id, name)

    def addContact(self, c):
        self.contacts.append(c)

    def addActivity(self, a):
        self.activities.append(a)

    def getContactCount(self):
        return len(self.contacts)

    def getActivityCount(self):
        return len(self.activities)
