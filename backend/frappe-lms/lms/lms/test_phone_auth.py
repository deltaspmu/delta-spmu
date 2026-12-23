"""Focused checks for phone-number handling and SMS provider gating.

Run: python3 backend/frappe-lms/lms/lms/test_phone_auth.py
"""

import os
import sys
import types

frappe = types.ModuleType("frappe")
frappe.conf = {}
frappe.whitelist = lambda *args, **kwargs: lambda fn: fn
frappe._ = lambda value: value

frappe_utils = types.ModuleType("frappe.utils")
frappe_utils.cint = lambda value: int(value or 0)
frappe_utils.now_datetime = lambda: None
frappe_utils.nowdate = lambda: "2026-12-23"

sys.modules["frappe"] = frappe
sys.modules["frappe.utils"] = frappe_utils
sys.modules.setdefault("requests", types.ModuleType("requests"))
sys.path.insert(0, os.path.dirname(__file__))

import sms  # noqa: E402

lms = types.ModuleType("lms")
lms_lms = types.ModuleType("lms.lms")
lms_lms.sms = sms
sys.modules.update({"lms": lms, "lms.lms": lms_lms, "lms.lms.sms": sms})

from phone_auth import is_placeholder_email, normalize_phone  # noqa: E402

for typed in ("0911223344", "911223344", "251911223344", "+251911223344",
              "+251 911 22 33 44", "09-11-22-33-44", "+2510911223344", "00251911223344"):
    assert normalize_phone(typed) == "+251911223344", typed
assert normalize_phone("0711223344") == "+251711223344"

for bad in (None, "", "0811223344", "091122334", "09112233445", "+254711223344",
            "+12025550123", "0911abc344"):
    assert normalize_phone(bad) is None, bad

assert is_placeholder_email("student-1a2b@phone.deltaspmu.com")
assert not is_placeholder_email("hana@example.com")
assert not is_placeholder_email(None)

# The log provider must never count as configured outside development.
assert not sms.is_configured()
frappe.conf = {"sms_provider": "log"}
assert not sms.is_configured()
frappe.conf["developer_mode"] = 1
assert sms.is_configured()
frappe.conf = {"sms_provider": "smshub"}
assert not sms.is_configured()
frappe.conf["smshub_api_key"] = "key"
assert sms.is_configured()

print("ok")
