"""
Outgoing SMS. One function, ``send(phone, text)``, over a swappable provider.

Config keys (site_config.json):
    sms_provider     -- "smshub", or "log" for local development
    smshub_api_key   -- secret key from the SMSHub dashboard

To add a provider, write ``_send_<name>(phone, text)`` returning True when the
message was accepted, and register it in PROVIDERS.
"""

import frappe
import requests
from frappe.utils import cint

SMSHUB_URL = "https://api.smshub.et/api/sms"
DEV_OUTBOX_TTL = 600


def _send_smshub(phone, text):
    response = requests.post(
        SMSHUB_URL,
        headers={"Authorization": f"Bearer {frappe.conf.get('smshub_api_key')}"},
        json={"msisdn": phone, "text": text},
        timeout=15,
    )
    if response.status_code == 200:
        return True
    try:
        body = response.json()
    except ValueError:
        body = {}
    # Never log the text: it can hold a login code.
    frappe.log_error(
        title="SMS send failed",
        message=f"smshub HTTP {response.status_code} {body.get('error_type')} "
                f"request_id={body.get('request_id')} to=...{phone[-4:]}",
    )
    return False


def _send_log(phone, text):
    """Development only: keep the message in Redis instead of sending it."""
    frappe.cache().set(dev_outbox_key(phone), text, ex=DEV_OUTBOX_TTL)
    print(f"[sms:log] {phone}: {text}")
    return True


def dev_outbox_key(phone):
    return frappe.cache().make_key(f"sms_dev_outbox:{phone}")


PROVIDERS = {"smshub": _send_smshub, "log": _send_log}


def is_configured():
    provider = frappe.conf.get("sms_provider")
    if provider == "log":
        return bool(cint(frappe.conf.get("developer_mode")))
    return provider == "smshub" and bool(frappe.conf.get("smshub_api_key"))


def send(phone, text):
    """Send *text* to a +251 number. Returns True if accepted. Never raises."""
    if not is_configured():
        return False
    try:
        return PROVIDERS[frappe.conf.get("sms_provider")](phone, text)
    except Exception as exc:
        frappe.log_error(title="SMS send failed",
                         message=f"{type(exc).__name__} to=...{phone[-4:]}")
        return False
