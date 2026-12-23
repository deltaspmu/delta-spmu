"""
Phone-number login for the student portal.

One flow covers sign-up and log-in: the visitor enters an Ethiopian mobile
number, receives a 6-digit code by SMS, and is logged in. New numbers give a
name first. There is no password.

Design notes
------------
* **Ships dark.** Nothing is offered until ``phone_auth_enabled`` is set and an
  SMS provider is configured (see sms.py).
* **``verified_phone`` is the login identifier, never ``mobile_no``.**
  ``mobile_no`` is free text the student can edit, so it proves nothing.
* **Frappe keys users by email**, so phone-only students get a placeholder
  address. It receives no mail: a global Email Unsubscribe row makes Frappe drop
  it from every outgoing message. Receipts go by SMS instead.
* **Expected failures are returned, not raised**: ``{"ok": False, "error": code}``
  so the portal can translate them.

Config keys (site_config.json):
    phone_auth_enabled   -- master switch (0/1)
    sms_daily_cap        -- most login codes sent per day, all numbers (default 400)
    phone_auth_ip_limit  -- codes per hour per IP (default 60; mobile carriers put
                            many students behind one address)
"""

import hashlib
import hmac
import re
import secrets

import frappe
from frappe import _
from frappe.utils import cint, now_datetime, nowdate

from lms.lms import sms

PLACEHOLDER_DOMAIN = "phone.deltaspmu.com"

CODE_TTL = 300
MAX_CODE_ATTEMPTS = 5
RESEND_COOLDOWN = 60
TICKET_TTL = 900
CODES_PER_PHONE_HOUR = 5
CODES_PER_PHONE_DAY = 10


# ---------------------------------------------------------------------------
# Phone numbers
# ---------------------------------------------------------------------------

def normalize_phone(value):
    """Return an Ethiopian mobile number as ``+2519XXXXXXXX`` / ``+2517XXXXXXXX``.

    Accepts the forms people type (0911..., 911..., 251911..., +251 911 ...).
    Returns None for anything else.
    """
    digits = re.sub(r"[\s\-().]", "", str(value or ""))
    match = re.fullmatch(r"(?:\+?251|00251|0)?0?([79][0-9]{8})", digits)
    return f"+251{match.group(1)}" if match else None


def is_placeholder_email(email):
    return (email or "").lower().endswith("@" + PLACEHOLDER_DOMAIN)


# ---------------------------------------------------------------------------
# Redis helpers. Direct commands, so counters and single-use keys are atomic.
# ---------------------------------------------------------------------------

def _key(name):
    return frappe.cache().make_key(f"phone_auth:{name}")


def _hit(name, limit, window):
    """Count one use. Returns False once *limit* is passed within *window* s."""
    redis = frappe.cache()
    key = _key(name)
    count = redis.incr(key)
    if count == 1:
        redis.expire(key, window)
    return count <= limit


def _hash_code(phone, code):
    from frappe.utils.password import get_encryption_key

    return hmac.new(
        get_encryption_key().encode(), f"{phone}:{code}".encode(), hashlib.sha256
    ).hexdigest()


def _fail(error, **extra):
    return {"ok": False, "error": error, **extra}


# ---------------------------------------------------------------------------
# Codes and tickets
# ---------------------------------------------------------------------------

def is_enabled():
    return bool(cint(frappe.conf.get("phone_auth_enabled"))) and sms.is_configured()


def _check_code(phone, code):
    """Return None when the code is right (and burn it), else an error code."""
    redis = frappe.cache()
    code_key, attempts_key = _key(f"code:{phone}"), _key(f"attempts:{phone}")

    stored = redis.get(code_key)
    if not stored:
        return "code_expired"
    # Count before comparing, so parallel guesses cannot exceed the limit.
    if not _hit(f"attempts:{phone}", MAX_CODE_ATTEMPTS, CODE_TTL):
        redis.delete(code_key)
        return "too_many_attempts"
    if not hmac.compare_digest(stored.decode(), _hash_code(phone, str(code or "").strip())):
        return "code_wrong"
    if redis.delete(code_key) != 1:  # another request used it first
        return "code_expired"
    redis.delete(attempts_key)
    return None


def _create_ticket(phone):
    """Proof that this visitor verified *phone*, for the next step."""
    ticket = secrets.token_urlsafe(32)
    frappe.cache().set(_key(f"ticket:{ticket}"), phone, ex=TICKET_TTL)
    return ticket


def _use_ticket(ticket):
    redis = frappe.cache()
    key = _key(f"ticket:{ticket}")
    phone = redis.get(key)
    if not phone or redis.delete(key) != 1:
        return None
    return phone.decode()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def _user_for_phone(phone):
    return frappe.db.get_value(
        "User", {"verified_phone": phone}, ["name", "email", "enabled"], as_dict=True
    )


def _is_staff(user):
    """Privileged accounts keep email + password: an SMS code is weaker."""
    return user == "Administrator" or "System Manager" in frappe.get_roles(user)


def _unlinked_account_exists(phone):
    """Has someone registered by email with this number, without verifying it?"""
    return bool(frappe.db.sql(
        """SELECT 1 FROM `tabUser`
           WHERE enabled = 1 AND IFNULL(verified_phone, '') = ''
             AND REGEXP_REPLACE(IFNULL(mobile_no, ''), '[^0-9]', '') LIKE %s
           LIMIT 1""",
        ("%" + phone[-9:],),
    ))


def _contact_fields(phone, user=None):
    """Phone columns to store. ``mobile_no`` is unique, so skip it if taken."""
    fields = {"phone": phone, "verified_phone": phone, "verified_phone_on": now_datetime()}
    holder = frappe.db.get_value("User", {"mobile_no": phone}, "name")
    if not holder or holder == user:
        fields["mobile_no"] = phone
    return fields


def _login(user):
    from lms.lms.security import is_email_banned

    if not user.enabled or is_email_banned(user.email):
        return _fail("account_disabled")
    if _is_staff(user.name):
        return _fail("use_email")
    frappe.local.login_manager.login_as(user.name)
    return {"ok": True, "status": "logged_in"}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_config():
    return {"enabled": is_enabled()}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def request_code(phone=None):
    """Text a login code. The reply never says whether the number is known."""
    from lms.lms.security import _get_client_ip

    if not is_enabled():
        return _fail("unavailable")
    phone = normalize_phone(phone)
    if not phone:
        return _fail("phone_invalid")

    redis = frappe.cache()
    cooldown_key = _key(f"cooldown:{phone}")
    if not redis.set(cooldown_key, 1, ex=RESEND_COOLDOWN, nx=True):
        return _fail("cooldown", retry_after=max(redis.ttl(cooldown_key), 1))

    ip_limit = cint(frappe.conf.get("phone_auth_ip_limit")) or 60
    if not (
        _hit(f"hour:{phone}", CODES_PER_PHONE_HOUR, 3600)
        and _hit(f"day:{phone}", CODES_PER_PHONE_DAY, 86400)
        and _hit(f"ip:{_get_client_ip()}", ip_limit, 3600)
    ):
        return _fail("too_many_codes")

    # Bounds what abuse can cost, whatever numbers or addresses it uses.
    daily_cap = cint(frappe.conf.get("sms_daily_cap")) or 400
    if not _hit(f"total:{nowdate()}", daily_cap, 2 * 86400):
        if redis.set(_key(f"cap_logged:{nowdate()}"), 1, ex=86400, nx=True):
            frappe.log_error(title="Phone login: daily SMS cap reached",
                             message=f"No more codes today. sms_daily_cap={daily_cap}")
        return _fail("unavailable")

    code = f"{secrets.randbelow(1_000_000):06d}"
    redis.set(_key(f"code:{phone}"), _hash_code(phone, code), ex=CODE_TTL)
    redis.delete(_key(f"attempts:{phone}"))

    # Safaricom rejects a code whose purpose is not stated. Keep it plain ASCII:
    # one Amharic character drops the limit from 160 to 70 characters.
    sent = sms.send(
        phone,
        f"Your Delta SPMU login code is {code}. Use it to sign in. "
        "It expires in 5 minutes. Do not share it.",
    )
    if not sent:
        redis.delete(_key(f"code:{phone}"), cooldown_key)
        return _fail("send_failed")
    return {"ok": True, "resend_after": RESEND_COOLDOWN}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def verify_code(phone=None, code=None):
    """Log in a known number, or return a ticket to finish signing up."""
    if not is_enabled():
        return _fail("unavailable")
    phone = normalize_phone(phone)
    if not phone:
        return _fail("phone_invalid")
    error = _check_code(phone, code)
    if error:
        return _fail(error)

    user = _user_for_phone(phone)
    if user:
        return _login(user)
    return {
        "ok": True,
        "status": "new_number",
        "ticket": _create_ticket(phone),
        "existing_account": _unlinked_account_exists(phone),
    }


@frappe.whitelist(allow_guest=True, methods=["POST"])
def complete_signup(ticket=None, full_name=None):
    """Create the account for a verified number and log in."""
    if not is_enabled():
        return _fail("unavailable")
    full_name = re.sub(r"\s+", " ", frappe.utils.strip_html(str(full_name or ""))).strip()[:120]
    if len(full_name) < 2:
        return _fail("name_required")
    phone = _use_ticket(ticket)
    if not phone:
        return _fail("ticket_expired")

    existing = _user_for_phone(phone)
    if existing:
        return _login(existing)

    first_name, _sep, last_name = full_name.partition(" ")
    email = f"student-{frappe.generate_hash(length=12)}@{PLACEHOLDER_DOMAIN}"
    user = frappe.get_doc({
        "doctype": "User",
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "enabled": 1,
        "user_type": "Website User",
        "send_welcome_email": 0,
        **_contact_fields(phone),
    })
    user.flags.no_welcome_mail = True
    try:
        user.insert(ignore_permissions=True)
    except Exception:
        # Let them retry without paying for another code.
        frappe.cache().set(_key(f"ticket:{ticket}"), phone, ex=TICKET_TTL)
        raise
    frappe.get_doc({
        "doctype": "Email Unsubscribe", "email": email, "global_unsubscribe": 1,
    }).insert(ignore_permissions=True)

    result = _login(frappe._dict(name=user.name, email=email, enabled=1))
    result["created"] = True
    return result


@frappe.whitelist(methods=["POST"])
def link_phone(phone=None, code=None, ticket=None):
    """Attach a verified number to the logged-in account.

    Takes either a phone + code, or the ticket from ``verify_code``.
    """
    user = frappe.session.user
    if user == "Guest":
        frappe.throw(_("Please log in."), frappe.AuthenticationError)
    if not is_enabled():
        return _fail("unavailable")
    if _is_staff(user):
        return _fail("use_email")

    if ticket:
        phone = _use_ticket(ticket)
        if not phone:
            return _fail("ticket_expired")
    else:
        phone = normalize_phone(phone)
        if not phone:
            return _fail("phone_invalid")
        error = _check_code(phone, code)
        if error:
            return _fail(error)

    owner = _user_for_phone(phone)
    if owner and owner.name != user:
        return _fail("phone_taken")
    frappe.db.set_value("User", user, _contact_fields(phone, user))
    return {"ok": True, "phone": phone}


# ---------------------------------------------------------------------------
# SMS receipts for students who have no email address
# ---------------------------------------------------------------------------

def enqueue_sms(method, **kwargs):
    """Queue one of the notify_* jobs below. Never raises into the caller."""
    try:
        if is_enabled():
            frappe.enqueue(f"lms.lms.phone_auth.{method}", queue="short",
                           enqueue_after_commit=True, **kwargs)
    except Exception:
        frappe.log_error(title="SMS notification failed to queue",
                         message=frappe.get_traceback())


def _text_phone_only_student(user, text):
    row = frappe.db.get_value("User", user, ["email", "verified_phone"], as_dict=True)
    if row and row.verified_phone and is_placeholder_email(row.email):
        sms.send(row.verified_phone, text)


def notify_payment(transaction_name):
    tx = frappe.db.get_value(
        "Payment Transaction", transaction_name,
        ["user", "course", "course_title", "amount", "currency", "transaction_id"], as_dict=True,
    )
    if not tx:
        return
    title = tx.course_title or frappe.db.get_value("LMS Course", tx.course, "title") or "your course"
    _text_phone_only_student(
        tx.user,
        f"Delta SPMU: we received your payment of {float(tx.amount or 0):,.0f} {tx.currency or 'ETB'} "
        f"for {title}. Your course is ready. Ref: {tx.transaction_id or transaction_name}",
    )


def notify_certificate(member, course_title):
    _text_phone_only_student(
        member,
        f"Delta SPMU: congratulations! Your certificate for {course_title} is ready. "
        "Log in to download it.",
    )


# ---------------------------------------------------------------------------
# Schema (run on every deploy by _migrate_doctypes.run)
# ---------------------------------------------------------------------------

def setup_fields():
    """Idempotently add the verified-phone fields to User."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

    create_custom_fields({
        "User": [
            {"fieldname": "verified_phone", "label": "Verified Phone", "fieldtype": "Data",
             "insert_after": "mobile_no", "read_only": 1, "unique": 1, "no_copy": 1,
             "permlevel": 1,
             "description": "Confirmed by SMS code. Used for phone login."},
            {"fieldname": "verified_phone_on", "label": "Phone Verified On",
             "fieldtype": "Datetime", "insert_after": "verified_phone", "read_only": 1,
             "no_copy": 1, "permlevel": 1},
        ],
    }, ignore_validate=True)
