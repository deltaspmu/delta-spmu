"""
Delta SPMU Academy - Frappe LMS Backend API Module

This module provides the main REST API endpoints for the Delta SPMU Academy
learning management system built on Frappe Framework. It exposes both
guest-accessible and authenticated endpoints for course management, user
profiles, enrollment tracking, billing, reviews, notifications, and more.

All endpoints use cookie-based sessions (withCredentials: true) and are
decorated with @frappe.whitelist(). Guest-accessible endpoints use
frappe.db.get_value() / frappe.get_all() instead of frappe.get_doc()
to avoid PermissionError for unauthenticated users.

Copyright (c) Delta SPMU Academy. All rights reserved.
"""

import json
from datetime import datetime

import frappe
from frappe import _
from frappe.utils import (
    cint,
    cstr,
    flt,
    get_datetime,
    get_fullname,
    get_gravatar,
    getdate,
    now,
    now_datetime,
    nowdate,
    sanitize_html,
    strip_html,
    today,
    validate_email_address,
)
from lms.lms.branding import PRIMARY_COLOR, SECONDARY_COLOR, SITE_NAME
from lms.lms.content_i18n import am_fields, attach_category_am, fill_am
from lms.lms.curriculum import reindex_course_chapters
from lms.lms.platform_settings import DEFAULT_CURRENCY


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _get_current_user():
    """Return the current session user email."""
    return frappe.session.user


def _is_guest():
    """Return True if the current session belongs to a Guest user."""
    return _get_current_user() == "Guest"


def _require_login():
    """Throw an error if the user is not logged in."""
    if _is_guest():
        frappe.throw(_("You must be logged in to perform this action."), frappe.AuthenticationError)


def _sanitize(value, max_length=None):
    """Sanitize a string value for safe storage."""
    if not value:
        return value
    value = sanitize_html(cstr(value))
    if max_length and len(value) > max_length:
        value = value[:max_length]
    return value


def _parse_json_param(param):
    """Parse a parameter that may arrive as a JSON string or already a dict/list."""
    if param is None:
        return None
    if isinstance(param, (dict, list)):
        return param
    if isinstance(param, str):
        try:
            return json.loads(param)
        except (json.JSONDecodeError, ValueError):
            return None
    return None


def _validate_rating(rating):
    """Ensure rating is an integer between 1 and 5."""
    rating = cint(rating)
    if rating < 1 or rating > 5:
        frappe.throw(_("Rating must be between 1 and 5."))
    return rating


def _build_pagination(limit=20, offset=0):
    """Return sanitized pagination values."""
    limit = cint(limit) or 20
    offset = cint(offset) or 0
    if limit < 1:
        limit = 20
    if limit > 100:
        limit = 100
    if offset < 0:
        offset = 0
    return limit, offset


def _get_user_avatar(user_email):
    """Return user avatar URL or gravatar fallback."""
    user_image = frappe.db.get_value("User", user_email, "user_image")
    if user_image:
        return user_image
    return get_gravatar(user_email)


def _has_role(user, role):
    """Check if a user has a specific role."""
    roles = frappe.get_roles(user)
    return role in roles


def _enrollment_has_active_access(user, course):
    """Return whether an enrollment currently grants course access.

    Older enrollments can legitimately predate the ``Course Access`` doctype,
    so a missing access row preserves the legacy enrollment behavior. Once an
    access row exists, its active flag and expiry are authoritative. This lets
    administrators suspend access without deleting learner progress.
    """
    if not frappe.db.exists("LMS Enrollment", {"member": user, "course": course}):
        return False

    access = frappe.db.get_value(
        "Course Access",
        {"user": user, "course": course},
        ["is_active", "access_end"],
        as_dict=True,
    )
    if not access:
        return True
    if not cint(access.get("is_active")):
        return False

    access_end = access.get("access_end")
    return not access_end or getdate(access_end) >= getdate(today())


# ---------------------------------------------------------------------------
# 1. get_csrf_token  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_csrf_token():
    """
    Return the current CSRF token for the session.

    This endpoint is called by the frontend on initial load to obtain
    the CSRF token required for subsequent POST/PUT/DELETE requests.
    Works for both authenticated and guest sessions.

    Returns:
        dict: {"csrf_token": "<token_string>"}
    """
    try:
        token = frappe.sessions.get_csrf_token()
        return {"csrf_token": token}
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_csrf_token failed")
        frappe.throw(_("Unable to retrieve CSRF token. Please try again."))


# ---------------------------------------------------------------------------
# 2. get_user_info  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_user_info():
    """
    Return profile information for the current session user.

    For guest users, returns a minimal Guest profile stub.
    For authenticated users, returns full profile data including
    name, email, avatar, roles, and enrollment statistics.

    Returns:
        dict: User profile data.
    """
    try:
        user = _get_current_user()

        if user == "Guest":
            return {
                "user": "Guest",
                "full_name": "Guest",
                "email": None,
                "user_image": None,
                "roles": ["Guest"],
                "is_guest": True,
                "enrolled_courses_count": 0,
                "completed_courses_count": 0,
            }

        user_data = frappe.db.get_value(
            "User",
            user,
            [
                "name",
                "email",
                "first_name",
                "last_name",
                "full_name",
                "user_image",
                "bio",
                "location",
                "phone",
                "mobile_no",
                "verified_phone",
                "birth_date",
                "gender",
                "language",
                "time_zone",
                "last_login",
                "creation",
            ],
            as_dict=True,
        )

        if not user_data:
            frappe.throw(_("User record not found."), frappe.DoesNotExistError)

        from lms.lms.phone_auth import is_placeholder_email

        # The portal shows the number instead of the placeholder address.
        user_data["phone_only"] = is_placeholder_email(user_data.email)

        roles = frappe.get_roles(user)

        # Enrollment stats
        enrolled_count = frappe.db.count(
            "LMS Enrollment",
            filters={"member": user},
        )
        completed_count = frappe.db.count(
            "LMS Enrollment",
            filters={"member": user, "progress": (">=", 100)},
        )

        user_data.update(
            {
                "roles": roles,
                "is_guest": False,
                "is_instructor": "Course Creator" in roles or "Instructor" in roles,
                "is_admin": "System Manager" in roles or "LMS Manager" in roles,
                "enrolled_courses_count": enrolled_count,
                "completed_courses_count": completed_count,
                "user_image": user_data.get("user_image") or get_gravatar(user),
            }
        )

        return user_data

    except frappe.AuthenticationError:
        raise
    except frappe.DoesNotExistError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_user_info failed")
        frappe.throw(_("Unable to retrieve user information."))


# ---------------------------------------------------------------------------
# 3. get_branding  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_branding():
    """
    Return site branding configuration for the frontend.

    Reads branding values from Website Settings and LMS Settings
    doctypes using frappe.db.get_single_value to avoid permission
    issues for guest users.

    Returns:
        dict: Branding data including site name, logo, favicon, etc.
    """
    try:
        # LMS Settings fields vary across upstream versions. Preserve falsey
        # values such as disable_signup=0 instead of replacing them with the
        # fallback.
        def _safe_single(doctype, field, default=None):
            try:
                value = frappe.db.get_single_value(doctype, field)
                return default if value is None else value
            except Exception:
                return default

        site_name = (
            frappe.db.get_single_value("Website Settings", "app_name")
            or frappe.db.get_single_value("System Settings", "app_name")
            or SITE_NAME
        )
        if site_name == "Frappe":
            site_name = SITE_NAME
        logo = frappe.db.get_single_value("Website Settings", "app_logo") or None
        favicon = frappe.db.get_single_value("Website Settings", "favicon") or None
        banner_image = frappe.db.get_single_value("Website Settings", "banner_image") or None
        splash_image = frappe.db.get_single_value("Website Settings", "splash_image") or None
        brand_html = frappe.db.get_single_value("Website Settings", "brand_html") or ""
        copyright_text = frappe.db.get_single_value("Website Settings", "copyright") or ""
        footer_powered = frappe.db.get_single_value("Website Settings", "footer_powered") or ""
        top_bar_items = frappe.db.get_single_value("Website Settings", "top_bar_items") or ""
        disable_signup = cint(
            _safe_single(
                "LMS Settings",
                "disable_signup",
                frappe.db.get_single_value("Website Settings", "disable_signup"),
            )
        )

        lms_title = _safe_single("LMS Settings", "lms_title", site_name) or site_name
        if lms_title == "Frappe":
            lms_title = site_name
        lms_description = _safe_single("LMS Settings", "meta_description", "") or ""
        hero_title = (
            _safe_single("LMS Settings", "hero_title", site_name) or site_name
        )
        hero_subtitle = _safe_single(
            "LMS Settings", "hero_subtitle", lms_description
        ) or lms_description
        hero_image = _safe_single("LMS Settings", "hero_image", None)
        primary_color = _safe_single(
            "LMS Settings", "primary_color", PRIMARY_COLOR
        ) or PRIMARY_COLOR
        secondary_color = _safe_single(
            "LMS Settings", "secondary_color", SECONDARY_COLOR
        ) or SECONDARY_COLOR
        custom_css = _safe_single("LMS Settings", "custom_css", "") or ""

        return {
            "site_name": site_name,
            "lms_title": lms_title,
            "lms_description": lms_description,
            "logo": logo,
            "favicon": favicon,
            "banner_image": banner_image,
            "splash_image": splash_image,
            "brand_html": brand_html,
            "copyright": copyright_text,
            "footer_powered": footer_powered,
            "disable_signup": bool(disable_signup),
            "hero_title": hero_title,
            "hero_subtitle": hero_subtitle,
            "hero_image": hero_image,
            "primary_color": primary_color,
            "secondary_color": secondary_color,
            "custom_css": custom_css,
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_branding failed")
        frappe.throw(_("Unable to load branding information."))


# ---------------------------------------------------------------------------
# 4. get_translations  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_translations(language=None):
    """
    Return i18n translation strings for the given language.

    If no language is specified, falls back to the user's preferred
    language or the system default language.

    Args:
        language (str, optional): Language code (e.g. "de", "nl", "fr").

    Returns:
        dict: {"language": "<code>", "translations": {key: value, ...}}
    """
    try:
        if not language:
            if not _is_guest():
                language = frappe.db.get_value("User", _get_current_user(), "language")
            if not language:
                language = frappe.db.get_single_value("System Settings", "language") or "en"

        language = cstr(language).strip().lower()

        try:
            translations = frappe.get_lang_dict("messages", language)
        except Exception:
            translations = {}

        return {
            "language": language,
            "translations": translations,
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_translations failed")
        return {"language": language or "en", "translations": {}}


# ---------------------------------------------------------------------------
# 5. validate_billing_access  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def validate_billing_access(billing_type=None, name=None):
    """
    Check whether the current user has purchased or been granted access
    to a specific course or resource.

    Queries the 'Course Access' doctype to determine if a valid,
    non-expired access record exists for the current user.

    Args:
        billing_type (str): The type of resource — e.g. "Course", "Bundle".
        name (str): The name/ID of the resource to check.

    Returns:
        dict: {"has_access": bool, "access_type": str or None,
               "valid_until": date or None}
    """
    try:
        user = _get_current_user()

        if not billing_type or not name:
            return {"has_access": False, "access_type": None, "valid_until": None}

        if user == "Guest":
            return {"has_access": False, "access_type": None, "valid_until": None}

        billing_type = _sanitize(billing_type, max_length=100)
        name = _sanitize(name, max_length=200)

        access_records = frappe.get_all(
            "Course Access",
            filters={
                "user": user,
                "billing_type": billing_type,
                "reference_name": name,
                "is_active": 1,
            },
            fields=["name", "access_type", "valid_until", "creation"],
            order_by="creation desc",
            limit_page_length=1,
        )

        if not access_records:
            return {"has_access": False, "access_type": None, "valid_until": None}

        record = access_records[0]

        # Check expiry
        if record.get("valid_until"):
            if getdate(record["valid_until"]) < getdate(today()):
                return {
                    "has_access": False,
                    "access_type": record.get("access_type"),
                    "valid_until": record.get("valid_until"),
                    "expired": True,
                }

        return {
            "has_access": True,
            "access_type": record.get("access_type"),
            "valid_until": record.get("valid_until"),
            "expired": False,
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "validate_billing_access failed")
        return {"has_access": False, "access_type": None, "valid_until": None}


# ---------------------------------------------------------------------------
# 6. get_categories  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_categories(doctype=None, filters=None):
    """
    Return a list of categories or tags for the specified doctype.

    Commonly used to fetch Course Category, Course Tag, or similar
    classification lists for filter dropdowns on the frontend.

    Args:
        doctype (str, optional): Doctype to query. Defaults to "LMS Category".
        filters (str|dict, optional): Additional filters as JSON or dict.

    Returns:
        list: List of category dicts with name, title, image, etc.
    """
    try:
        allowed_doctypes = [
            "Course Category",
            "LMS Category",
        ]

        doctype = cstr(doctype).strip() if doctype else "LMS Category"

        if doctype not in allowed_doctypes:
            frappe.throw(
                _("Invalid category doctype: {0}").format(doctype),
                frappe.ValidationError,
            )

        # ``Course Category`` was the name used by an older LMS version. This
        # fork stores course categories in ``LMS Category`` and does not have a
        # physical ``tabCourse Category`` table. Keep legacy callers working
        # without letting Frappe fail while trying to inspect that missing
        # table's columns.
        if doctype == "Course Category":
            doctype = "LMS Category"

        # A newly provisioned or partially migrated site can have the DocType
        # metadata before its SQL table exists. Category filters should degrade
        # to an empty list instead of failing the entire catalog/admin page.
        if not frappe.db.table_exists(doctype):
            return []

        parsed_filters = _parse_json_param(filters) or {}

        # Ensure we only pass safe filter keys
        safe_filters = {}
        if isinstance(parsed_filters, dict):
            for key, val in parsed_filters.items():
                if isinstance(key, str) and len(key) < 100:
                    safe_filters[key] = val

        # The real `LMS Category` doctype only has `name` (PK) and a
        # `category` Data field. There is no title/image/description.
        # We expose `title` as an alias of `category` so the React
        # portals don't need to know about the rename.
        # frappe.get_all bypasses permissions which is what guests need.
        rows = frappe.get_all(
            doctype,
            filters=safe_filters,
            fields=["name", "category", "creation"],
            order_by="category asc",
            limit_page_length=0,
        )

        fill_am(rows, "LMS Category")
        categories = []
        for r in rows:
            cat = {
                "name": r["name"],
                "category": r.get("category") or r["name"],
                "category_am": r.get("category_am"),
                "title": r.get("category") or r["name"],
                "image": None,
                "description": None,
                "creation": r.get("creation"),
                "course_count": frappe.db.count(
                    "LMS Course",
                    filters={"category": r["name"]},
                ),
            }
            categories.append(cat)

        return categories

    except frappe.ValidationError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_categories failed")
        frappe.throw(_("Unable to retrieve categories."))


@frappe.whitelist()
def admin_rename_category(category=None, new_category=None, category_am=None):
    """Rename an LMS category and update every linked course.

    ``category_am`` (optional) updates the Amharic label; pass an empty
    string to clear it, or omit it to leave it unchanged.
    """
    _require_login()
    user = _get_current_user()
    if not (_has_role(user, "System Manager") or _has_role(user, "LMS Manager")):
        frappe.throw(
            _("Only LMS Managers can rename categories."),
            frappe.PermissionError,
        )

    category = cstr(category).strip()
    new_category = cstr(new_category).strip()
    if not category or not new_category:
        frappe.throw(_("Both the current and new category names are required."))
    if len(new_category) > 140:
        frappe.throw(_("Category name cannot exceed 140 characters."))
    if not frappe.db.exists("LMS Category", category):
        frappe.throw(_("Category {0} does not exist.").format(category))
    def _save_am(name):
        if category_am is not None and am_fields("LMS Category"):
            frappe.db.set_value(
                "LMS Category", name, "category_am",
                cstr(category_am).strip()[:140] or None,
                update_modified=False,
            )

    if category == new_category:
        _save_am(category)
        return {"name": category, "category": category}
    if frappe.db.exists("LMS Category", new_category):
        frappe.throw(_("Category {0} already exists.").format(new_category))

    # LMS Category uses ``field:category`` autonaming. Updating that field via
    # the REST resource endpoint is reset to the existing document name during
    # validation, so the request returns 200 without changing anything. A real
    # document rename also updates Link fields such as LMS Course.category.
    frappe.rename_doc(
        "LMS Category",
        category,
        new_category,
        force=False,
        merge=False,
    )
    frappe.db.set_value(
        "LMS Category",
        new_category,
        "category",
        new_category,
        update_modified=False,
    )
    _save_am(new_category)
    return {"name": new_category, "category": new_category}


# ---------------------------------------------------------------------------
# 7. get_lms_settings  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_lms_settings():
    """
    Return platform-wide LMS configuration settings.

    Reads from the 'LMS Settings' singleton doctype. Only exposes
    fields that are safe for public consumption — no secrets or
    internal configuration.

    Returns:
        dict: Platform configuration values.
    """
    try:
        # Upstream LMS releases use different names for several settings. Read
        # only fields present in this site's schema: calling get_single_value
        # for an absent field adds a Frappe error to the otherwise-successful
        # guest response via ``_server_messages``.
        meta = frappe.get_meta("LMS Settings")

        def _read(*field_names, default=None):
            for field_name in field_names:
                if meta.has_field(field_name):
                    value = frappe.db.get_single_value("LMS Settings", field_name)
                    if value is not None:
                        return value
            return default

        site_name = (
            _read("lms_title")
            or frappe.db.get_single_value("Website Settings", "app_name")
            or SITE_NAME
        )
        if site_name == "Frappe":
            site_name = SITE_NAME

        description = _read("description", "meta_description", default="") or ""
        payment_gateway = _read("payment_gateway", default="") or ""
        settings = {
            "lms_title": site_name,
            "description": description,
            "force_published_on_creation": _read("force_published_on_creation", default=0),
            "allow_self_enrollment": _read("allow_self_enrollment", default=0),
            "send_enrollment_email": _read("send_enrollment_email", default=0),
            "show_reviews": _read("show_reviews", default=0),
            "allow_reviews": _read("allow_reviews", default=0),
            "show_progress": _read("show_progress", default=0),
            "enable_certificates": _read(
                "enable_certificates", "certifications", default=0
            ),
            "certificate_template": _read(
                "certificate_template", "certification_template"
            ),
            "enable_gamification": _read("enable_gamification", default=0),
            "max_rating": _read("max_rating", default=5),
            "payment_gateway": payment_gateway,
            "currency": _read("currency", "default_currency", default=DEFAULT_CURRENCY),
            "enable_payments": _read(
                "enable_payments", default=bool(payment_gateway)
            ),
            "hero_title": _read("hero_title", default=site_name) or site_name,
            "hero_subtitle": _read("hero_subtitle", default=description) or description,
            "hero_image": _read("hero_image", "meta_image"),
            "primary_color": _read("primary_color", default=PRIMARY_COLOR) or PRIMARY_COLOR,
            "enrollment_requires_approval": _read(
                "enrollment_requires_approval", default=0
            ),
            "default_course_image": _read("default_course_image", "meta_image"),
            "terms_of_use": _read("terms_of_use"),
            "privacy_policy": _read("privacy_policy"),
        }

        # Normalise boolean fields
        bool_fields = [
            "force_published_on_creation",
            "allow_self_enrollment",
            "send_enrollment_email",
            "show_reviews",
            "allow_reviews",
            "show_progress",
            "enable_certificates",
            "enable_gamification",
            "enable_payments",
            "enrollment_requires_approval",
        ]
        for bf in bool_fields:
            settings[bf] = bool(cint(settings.get(bf)))

        return settings

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_lms_settings failed")
        frappe.throw(_("Unable to load LMS settings."))


# ---------------------------------------------------------------------------
# Instructor management (admin)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_instructors():
    """List users assignable as course instructors (Course Creator / Instructor role)."""
    if frappe.session.user == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)
    return frappe.db.sql(
        """
        SELECT DISTINCT u.name, u.full_name
        FROM `tabUser` u
        JOIN `tabHas Role` r ON r.parent = u.name
        WHERE r.role IN ('Course Creator', 'Instructor')
          AND u.enabled = 1
          AND u.name NOT IN ('Administrator', 'Guest')
        ORDER BY u.full_name
        """,
        as_dict=True,
    )


@frappe.whitelist()
def set_course_instructor(course=None, instructor=None):
    """Replace a course's instructor with the given user (admin only).

    The course's instructors live in the `Course Instructor` child table; this
    sets a single instructor (clears any existing rows first).
    """
    user = frappe.session.user
    if user == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)
    if not (_has_role(user, "System Manager") or _has_role(user, "Course Creator")):
        frappe.throw(
            _("You do not have permission to edit course instructors."),
            frappe.PermissionError,
        )
    if not course or not frappe.db.exists("LMS Course", course):
        frappe.throw(_("Course {0} not found.").format(course), frappe.DoesNotExistError)
    if instructor and not frappe.db.exists("User", instructor):
        frappe.throw(_("Instructor {0} not found.").format(instructor), frappe.DoesNotExistError)

    frappe.db.delete("Course Instructor", {"parent": course, "parenttype": "LMS Course"})
    if instructor:
        frappe.get_doc({
            "doctype": "Course Instructor",
            "parent": course,
            "parenttype": "LMS Course",
            "parentfield": "instructors",
            "instructor": instructor,
        }).insert(ignore_permissions=True)
    frappe.db.commit()
    return {"course": course, "instructor": instructor}


# ---------------------------------------------------------------------------
# 8. get_courses  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_courses(filters=None, limit=20, offset=0, order_by=None):
    """
    Return a paginated list of published courses.

    Supports filtering by category, instructor, price range, search
    query, and custom filters passed as JSON. Only published courses
    are returned to guest users.

    Args:
        filters (str|dict, optional): JSON filter object.
            Supported keys: category, instructor, search, min_price,
            max_price, tags, is_free.
        limit (int): Number of results per page (default 20, max 100).
        offset (int): Pagination offset.
        order_by (str): Sort field — one of "creation", "title",
            "course_price", "avg_rating", "enrollment_count".

    Returns:
        dict: {"courses": [...], "total": int, "limit": int, "offset": int}
    """
    try:
        limit, offset = _build_pagination(limit, offset)
        parsed_filters = _parse_json_param(filters) or {}

        # Base filters — always restrict to published courses
        db_filters = {"published": 1}

        # Category filter
        category = parsed_filters.get("category")
        if category:
            db_filters["category"] = _sanitize(category, 200)

        # Instructor filter — instructors live in the `Course Instructor`
        # child table (Table MultiSelect), so we resolve to a list of
        # parent course names first, then filter by name.
        instructor = parsed_filters.get("instructor")
        instructor_course_names = None
        if instructor:
            instructor_safe = _sanitize(instructor, 200)
            rows = frappe.db.sql(
                """
                SELECT DISTINCT parent
                FROM `tabCourse Instructor`
                WHERE instructor = %(instructor)s
                  AND parenttype = 'LMS Course'
                """,
                {"instructor": instructor_safe},
                as_list=True,
            )
            instructor_course_names = [r[0] for r in rows] if rows else []
            if not instructor_course_names:
                return {"courses": [], "total": 0, "limit": limit, "offset": offset}
            db_filters["name"] = ("in", instructor_course_names)

        # Free courses filter
        is_free = parsed_filters.get("is_free")
        if is_free is not None:
            if cint(is_free):
                db_filters["course_price"] = 0
            else:
                db_filters["course_price"] = (">", 0)

        # Price range
        min_price = parsed_filters.get("min_price")
        max_price = parsed_filters.get("max_price")
        if min_price is not None and max_price is not None:
            db_filters["course_price"] = ("between", [flt(min_price), flt(max_price)])
        elif min_price is not None:
            db_filters["course_price"] = (">=", flt(min_price))
        elif max_price is not None:
            db_filters["course_price"] = ("<=", flt(max_price))

        # Tags filter — `tags` on LMS Course is a CSV Data field,
        # not a child table.  We OR a LIKE for each requested tag.
        tags = parsed_filters.get("tags")
        if tags:
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.split(",") if t.strip()]
            if tags:
                # Prepend a name-restriction list if any earlier filter
                # already set one (instructor); otherwise plain LIKE OR
                tag_matches = frappe.db.sql(
                    """
                    SELECT name FROM `tabLMS Course`
                    WHERE published = 1
                      AND ({clauses})
                    """.format(
                        clauses=" OR ".join(
                            ["tags LIKE %s" for _ in tags]
                        )
                    ),
                    tuple(f"%{t}%" for t in tags),
                    as_list=True,
                )
                tag_course_names = [r[0] for r in tag_matches] if tag_matches else []
                if not tag_course_names:
                    return {"courses": [], "total": 0, "limit": limit, "offset": offset}
                # Intersect with any existing name filter
                if isinstance(db_filters.get("name"), tuple) and db_filters["name"][0] == "in":
                    db_filters["name"] = (
                        "in",
                        list(set(db_filters["name"][1]) & set(tag_course_names)),
                    )
                    if not db_filters["name"][1]:
                        return {"courses": [], "total": 0, "limit": limit, "offset": offset}
                else:
                    db_filters["name"] = ("in", tag_course_names)

        # Search query (title / short_introduction)
        search = parsed_filters.get("search")
        or_filters = None
        if search:
            search = _sanitize(search, 200)
            or_filters = {
                "title": ("like", f"%{search}%"),
                "short_introduction": ("like", f"%{search}%"),
            }
            for _f in am_fields("LMS Course", ("title_am", "short_introduction_am")):
                or_filters[_f] = ("like", f"%{search}%")

        # Order by — map our public sort keys to real LMS Course columns
        allowed_orders = {
            "creation": "creation desc",
            "title": "title asc",
            "course_price": "course_price asc",
            "course_price_desc": "course_price desc",
            "avg_rating": "rating desc",
            "rating": "rating desc",
            "enrollment_count": "enrollments desc",
            "enrollments": "enrollments desc",
            "modified": "modified desc",
        }
        order_clause = allowed_orders.get(cstr(order_by).strip(), "creation desc")
        # Always surface available courses before "coming soon" (upcoming=1)
        # ones, whatever sort the user picked.
        order_clause = "upcoming asc, " + order_clause

        # Total count.  frappe.db.count() does not accept or_filters in
        # Frappe v15, so when a search is active we count via get_all and
        # otherwise use the cheap COUNT(*) path.
        if or_filters:
            total = len(
                frappe.get_all(
                    "LMS Course",
                    filters=db_filters,
                    or_filters=or_filters,
                    pluck="name",
                    limit_page_length=0,
                )
            )
        else:
            total = frappe.db.count("LMS Course", filters=db_filters)

        # Fetch courses — only real columns on `tabLMS Course`.
        # Frontend-facing aliases (avg_rating, enrollment_count,
        # lesson_count, chapter_count, instructor, instructor_name,
        # instructor_image) are added in the enrichment loop below.
        courses = frappe.get_all(
            "LMS Course",
            filters=db_filters,
            or_filters=or_filters,
            fields=[
                "name",
                "title",
                "short_introduction",
                "image",
                "course_price",
                "currency",
                "category",
                "published",
                "rating",
                "enrollments",
                "lessons",
                "creation",
                "modified",
                "paid_course",
                "upcoming",
                "disable_self_learning",
            ],
            order_by=order_clause,
            limit_page_length=limit,
            limit_start=offset,
        )

        # Bulk-load primary instructor for each course in one query
        course_names = [c["name"] for c in courses]
        instructors_by_course = {}
        if course_names:
            inst_rows = frappe.db.sql(
                """
                SELECT parent, instructor
                FROM `tabCourse Instructor`
                WHERE parenttype = 'LMS Course'
                  AND parent IN %(names)s
                ORDER BY idx ASC
                """,
                {"names": tuple(course_names)},
                as_dict=True,
            )
            for row in inst_rows:
                # First instructor wins (lowest idx)
                instructors_by_course.setdefault(row["parent"], row["instructor"])

        # Bulk-load chapter counts in one query
        chapter_counts = {}
        if course_names:
            chap_rows = frappe.db.sql(
                """
                SELECT course, COUNT(*) as cnt
                FROM `tabCourse Chapter`
                WHERE course IN %(names)s
                GROUP BY course
                """,
                {"names": tuple(course_names)},
                as_dict=True,
            )
            chapter_counts = {r["course"]: r["cnt"] for r in chap_rows}

        # Bulk-load lesson counts + total duration (minutes) in one query.
        lesson_counts = {}
        duration_sums = {}
        if course_names:
            _dur_expr = "COALESCE(SUM(duration), 0)" if frappe.db.has_column("Course Lesson", "duration") else "0"
            les_rows = frappe.db.sql(
                """
                SELECT course, COUNT(*) as cnt, {dur} as dur
                FROM `tabCourse Lesson`
                WHERE course IN %(names)s
                GROUP BY course
                """.format(dur=_dur_expr),
                {"names": tuple(course_names)},
                as_dict=True,
            )
            lesson_counts = {r["course"]: r["cnt"] for r in les_rows}
            duration_sums = {r["course"]: r["dur"] for r in les_rows}

        # Promo "Discount %" column may not exist on older deploys.
        _has_discount_col = frappe.db.has_column("LMS Course", "discount_percentage")

        # Enrich each course with frontend-facing aliases
        for course in courses:
            instructor = instructors_by_course.get(course["name"])
            if instructor:
                instructor_name = frappe.db.get_value(
                    "User", instructor, "full_name"
                )
                course["instructor"] = instructor
                course["instructor_name"] = instructor_name or instructor
                course["instructor_image"] = _get_user_avatar(instructor)
            else:
                course["instructor"] = None
                course["instructor_name"] = ""
                course["instructor_image"] = None

            # Frontend aliases
            course["avg_rating"] = course.get("rating") or 0
            course["enrollment_count"] = course.get("enrollments") or 0
            # The stored LMS Course.lessons counter is not maintained when
            # lessons are seeded or edited directly. Keep both public count
            # fields aligned with the live aggregate loaded above.
            course["lessons"] = lesson_counts.get(course["name"], 0)
            course["lesson_count"] = course["lessons"]
            course["chapter_count"] = chapter_counts.get(course["name"], 0)
            course["total_duration"] = duration_sums.get(course["name"], 0) or 0

            # Per-course promotional discount (admin-set "Discount %"). The
            # stored price is the post-discount price; show a higher compare-at
            # "original" price struck through on the catalogue card.
            base_price = flt(course.get("course_price") or 0)
            pct = 0
            if _has_discount_col:
                pct = cint(frappe.db.get_value(
                    "LMS Course", course["name"], "discount_percentage") or 0)
            if not (0 < pct < 100):
                pct = 0
            course["discount_percent"] = float(pct)
            course["final_price"] = base_price
            course["original_price"] = (
                round(base_price / (1 - pct / 100.0), 2) if pct else base_price
            )

        fill_am(courses, "LMS Course", only=("title_am", "short_introduction_am"))
        attach_category_am(courses)

        return {
            "courses": courses,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_courses failed")
        frappe.throw(_("Unable to retrieve courses."))


# ---------------------------------------------------------------------------
# 9. get_course_detail  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_course_detail(course_name=None):
    """
    Return full details for a single course.

    Includes course metadata, chapters with lessons, instructor profile,
    review summary, and — for authenticated users — enrollment status
    and progress.

    Args:
        course_name (str): The name (ID) of the course.

    Returns:
        dict: Complete course data with nested chapters and lessons.
    """
    try:
        if not course_name:
            frappe.throw(_("Course name is required."), frappe.ValidationError)

        course_name = _sanitize(course_name, 200)

        # Fetch core course fields — only real LMS Course columns
        # (learning_outcomes is a Custom Field added via Frappe Custom Field
        #  doctype; safe to include since the DB column exists).
        course = frappe.db.get_value(
            "LMS Course",
            course_name,
            [
                "name",
                "title",
                "short_introduction",
                "description",
                "learning_outcomes",
                "image",
                "video_link",
                "course_price",
                "currency",
                "paid_course",
                "category",
                "published",
                "upcoming",
                "disable_self_learning",
                "rating",
                "enrollments",
                "lessons",
                "creation",
                "modified",
                "status",
            ],
            as_dict=True,
        )

        if not course:
            frappe.throw(
                _("Course {0} not found.").format(course_name),
                frappe.DoesNotExistError,
            )

        # Only allow viewing published courses for guests
        if _is_guest() and not cint(course.get("published")):
            frappe.throw(
                _("This course is not available."),
                frappe.PermissionError,
            )

        fill_am([course], "LMS Course")
        attach_category_am([course])

        # Frontend aliases for renamed fields
        course["avg_rating"] = course.get("rating") or 0
        course["enrollment_count"] = course.get("enrollments") or 0
        course["lesson_count"] = course.get("lessons") or 0
        # chapter_count computed below after we fetch chapters

        # Instructor — resolve from Course Instructor child table
        instructor_user = frappe.db.sql(
            """SELECT instructor FROM `tabCourse Instructor`
            WHERE parent=%s AND parenttype='LMS Course'
            ORDER BY idx ASC LIMIT 1""",
            course_name,
            as_dict=True,
        )
        instructor_id = instructor_user[0]["instructor"] if instructor_user else None
        course["instructor"] = instructor_id

        if instructor_id:
            instructor_data = frappe.db.get_value(
                "User",
                instructor_id,
                ["full_name", "bio", "user_image", "email"],
                as_dict=True,
            )
            if instructor_data:
                course["instructor_name"] = instructor_data.get("full_name", "")
                course["instructor_bio"] = instructor_data.get("bio", "")
                course["instructor_image"] = (
                    instructor_data.get("user_image") or get_gravatar(instructor_id)
                )
                if not _is_guest():
                    course["instructor_email"] = instructor_data.get("email", "")

        # Chapters and lessons
        chapters = frappe.get_all(
            "Course Chapter",
            filters={"course": course_name},
            fields=["name", "title", "idx"] + am_fields("Course Chapter"),
            order_by="idx asc",
            limit_page_length=0,
        )

        for chapter in chapters:
            chapter_number = chapter.get("idx") or 1
            _lesson_fields = [
                "name",
                "title",
                "idx",
                "include_in_preview",
                "youtube",
                "quiz_id",
            ]
            if frappe.db.has_column("Course Lesson", "duration"):
                _lesson_fields.append("duration")
            _lesson_fields += am_fields("Course Lesson", ("title_am",))
            lessons = frappe.get_all(
                "Course Lesson",
                filters={"chapter": chapter["name"]},
                fields=_lesson_fields,
                order_by="idx asc",
                limit_page_length=0,
            )

            # Add frontend aliases
            for lesson in lessons:
                lesson["lesson_number"] = lesson.get("idx") or 1
                lesson["is_preview"] = lesson.get("include_in_preview") or 0
                lesson["duration"] = lesson.get("duration") or 0

            chapter["lessons"] = lessons
            chapter["lesson_count"] = len(lessons)

        course["chapters"] = chapters
        course["lesson_count"] = sum(ch.get("lesson_count", 0) for ch in chapters)
        course["total_duration"] = sum(
            (l.get("duration") or 0) for ch in chapters for l in ch.get("lessons", [])
        )

        # Tags — stored as CSV in the `tags` Data field on LMS Course
        raw_tags = frappe.db.get_value("LMS Course", course_name, "tags") or ""
        course["tags"] = [t.strip() for t in raw_tags.split(",") if t.strip()]

        # Review summary
        review_summary = frappe.db.sql(
            """
            SELECT
                COUNT(*) as total_reviews,
                IFNULL(AVG(rating), 0) as average_rating,
                SUM(CASE WHEN rating = 5 THEN 1 ELSE 0 END) as five_star,
                SUM(CASE WHEN rating = 4 THEN 1 ELSE 0 END) as four_star,
                SUM(CASE WHEN rating = 3 THEN 1 ELSE 0 END) as three_star,
                SUM(CASE WHEN rating = 2 THEN 1 ELSE 0 END) as two_star,
                SUM(CASE WHEN rating = 1 THEN 1 ELSE 0 END) as one_star
            FROM `tabLMS Course Review`
            WHERE course = %(course)s
            """,
            {"course": course_name},
            as_dict=True,
        )
        if review_summary:
            course["review_summary"] = review_summary[0]
        else:
            course["review_summary"] = {
                "total_reviews": 0,
                "average_rating": 0,
                "five_star": 0,
                "four_star": 0,
                "three_star": 0,
                "two_star": 0,
                "one_star": 0,
            }

        # Enrollment info for authenticated users
        if not _is_guest():
            user = _get_current_user()
            enrollment = frappe.db.get_value(
                "LMS Enrollment",
                {"member": user, "course": course_name},
                ["name", "progress", "current_lesson", "enrollment_date", "creation"],
                as_dict=True,
            )
            has_active_access = bool(enrollment) and _enrollment_has_active_access(
                user, course_name
            )
            course["is_enrolled"] = has_active_access
            course["enrollment"] = enrollment if has_active_access else None
        else:
            course["is_enrolled"] = False
            course["enrollment"] = None

        # Chapter count (now that we've fetched chapters)
        course["chapter_count"] = len(chapters)

        # Default image fallback
        if not course.get("image"):
            course["image"] = None

        return course

    except (frappe.ValidationError, frappe.DoesNotExistError, frappe.PermissionError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_course_detail failed")
        frappe.throw(_("Unable to retrieve course details."))


# ---------------------------------------------------------------------------
# 10. get_course_chapters  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_course_chapters(course_name=None):
    """
    Return a list of chapters for the given course.

    Each chapter includes its lesson list with basic metadata.
    For guest users, lesson content details are hidden for
    non-preview lessons.

    Args:
        course_name (str): The course name/ID.

    Returns:
        list: Chapter dicts with nested lesson lists.
    """
    try:
        if not course_name:
            frappe.throw(_("Course name is required."), frappe.ValidationError)

        course_name = _sanitize(course_name, 200)

        # Verify course exists and is published (for guests)
        course_exists = frappe.db.get_value(
            "LMS Course", course_name, ["name", "published"], as_dict=True
        )
        if not course_exists:
            frappe.throw(
                _("Course {0} not found.").format(course_name),
                frappe.DoesNotExistError,
            )
        if _is_guest() and not cint(course_exists.get("published")):
            frappe.throw(_("This course is not available."), frappe.PermissionError)

        chapters = frappe.get_all(
            "Course Chapter",
            filters={"course": course_name},
            fields=["name", "title", "idx"] + am_fields("Course Chapter"),
            order_by="idx asc",
            limit_page_length=0,
        )

        # Admins edit lessons in the admin portal and need the full HTML body
        # (description + embedded images). Students/guests fetch lesson content
        # via get_lesson_details (which applies preview gating), so the outline
        # stays lean and never leaks non-preview lesson content here.
        _lesson_fields = ["name", "title", "idx", "include_in_preview", "youtube", "quiz_id"]
        _lesson_fields += am_fields("Course Lesson", ("title_am",))
        if "System Manager" in frappe.get_roles(frappe.session.user):
            _lesson_fields.append("content")
            _lesson_fields += am_fields("Course Lesson", ("content_am",))

        for chapter in chapters:
            lessons = frappe.get_all(
                "Course Lesson",
                filters={"chapter": chapter["name"]},
                fields=_lesson_fields,
                order_by="idx asc",
                limit_page_length=0,
            )
            for lesson in lessons:
                lesson["lesson_number"] = lesson.get("idx") or 1
                lesson["is_preview"] = lesson.get("include_in_preview") or 0
            chapter["lessons"] = lessons
            chapter["lesson_count"] = len(lessons)
            # Frontend reads ``chapter_number``; Course Chapter only has ``idx``.
            chapter["chapter_number"] = chapter.get("idx")

            # Progress per lesson for authenticated users
            if not _is_guest():
                user = _get_current_user()
                for lesson in lessons:
                    progress = frappe.db.get_value(
                        "LMS Course Progress",
                        {
                            "member": user,
                            "course": course_name,
                            "lesson": lesson["name"],
                        },
                        "status",
                    )
                    lesson["is_complete"] = progress == "Complete"

        return chapters

    except (frappe.ValidationError, frappe.DoesNotExistError, frappe.PermissionError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_course_chapters failed")
        frappe.throw(_("Unable to retrieve course chapters."))


# ---------------------------------------------------------------------------
# 11. get_lesson_details  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_lesson_details(course=None, chapter_number=None, lesson_number=None, lesson=None):
    """
    Return details for a specific lesson.

    Pass ``lesson`` (the Course Lesson name) whenever the caller has it —
    ``Course Chapter.idx`` is **not** unique within a course, so addressing a
    lesson by ``(chapter_number, lesson_number)`` can match a lesson in a
    different chapter and serve the wrong content and quiz link. The
    number-based lookup is kept for callers that only have positions.

    For guest users, only preview lessons return full content.
    Non-preview lesson content is redacted for guests.

    Args:
        course (str): Course name/ID.
        chapter_number (int): 1-based chapter index.
        lesson_number (int): 1-based lesson index within the chapter.
        lesson (str): Course Lesson name — preferred, unambiguous.

    Returns:
        dict: Lesson data including content (if permitted).
    """
    try:
        if not course or (not lesson and (chapter_number is None or lesson_number is None)):
            frappe.throw(
                _("Course, chapter number, and lesson number are required."),
                frappe.ValidationError,
            )

        course = _sanitize(course, 200)

        # Verify course
        course_data = frappe.db.get_value(
            "LMS Course", course, ["name", "published"], as_dict=True
        )
        if not course_data:
            frappe.throw(
                _("Course {0} not found.").format(course),
                frappe.DoesNotExistError,
            )
        if _is_guest() and not cint(course_data.get("published")):
            frappe.throw(_("This course is not available."), frappe.PermissionError)

        lesson_fields = [
            "name",
            "title",
            "idx",
            "body",
            "content",
            "youtube",
            "quiz_id",
            "include_in_preview",
            "creation",
            "modified",
        ] + am_fields("Course Lesson")
        _chapter_fields = ["name", "title", "idx"] + am_fields("Course Chapter")
        _nav_fields = ["name", "title"] + am_fields("Course Lesson", ("title_am",))

        if lesson:
            # Unambiguous path: resolve the chapter from the lesson itself.
            lesson = frappe.db.get_value(
                "Course Lesson",
                _sanitize(lesson, 200),
                lesson_fields + ["chapter"],
                as_dict=True,
            )
            chapter = frappe.db.get_value(
                "Course Chapter",
                lesson.get("chapter") if lesson else None,
                _chapter_fields + ["course"],
                as_dict=True,
            ) if lesson else None
            if not lesson or not chapter or chapter.get("course") != course:
                frappe.throw(
                    _("Lesson not found in course {0}.").format(course),
                    frappe.DoesNotExistError,
                )
            chapter_number = cint(chapter.get("idx"))
            lesson_number = cint(lesson.get("idx"))
        else:
            chapter_number = cint(chapter_number)
            lesson_number = cint(lesson_number)

            if chapter_number < 1 or lesson_number < 1:
                frappe.throw(_("Invalid chapter or lesson number."), frappe.ValidationError)

            # Find chapter by number/idx
            chapter = frappe.db.get_value(
                "Course Chapter",
                {"course": course, "idx": chapter_number},
                _chapter_fields,
                as_dict=True,
            )
            if not chapter:
                frappe.throw(
                    _("Chapter {0} not found in course {1}.").format(chapter_number, course),
                    frappe.DoesNotExistError,
                )

            # Find lesson by number/idx within chapter
            lesson = frappe.db.get_value(
                "Course Lesson",
                {"chapter": chapter["name"], "idx": lesson_number},
                lesson_fields,
                as_dict=True,
            )
            if not lesson:
                frappe.throw(
                    _("Lesson {0} not found in chapter {1}.").format(lesson_number, chapter_number),
                    frappe.DoesNotExistError,
                )

        # Frontend aliases
        lesson["lesson_number"] = lesson.get("idx") or 1
        lesson["is_preview"] = lesson.get("include_in_preview") or 0
        lesson["video_link"] = lesson.get("youtube") or ""

        # Lesson text is authored in the native LMS ``body`` field; the frontend
        # reads ``content``, so fall back to ``body`` when ``content`` is empty.
        if not (lesson.get("content") or "").strip():
            lesson["content"] = lesson.get("body") or ""

        # Access control: guests can only see preview lesson content
        is_preview = cint(lesson.get("is_preview"))
        has_access = is_preview

        if not _is_guest():
            user = _get_current_user()
            if _enrollment_has_active_access(user, course):
                has_access = True
            # Instructors and admins always have access
            if _has_role(user, "Course Creator") or _has_role(user, "System Manager"):
                has_access = True

        if not has_access:
            # Strip content for unauthorized access
            lesson["content"] = None
            lesson["content_am"] = None
            lesson["video_link"] = None
            lesson["youtube_video_id"] = None
            lesson["quiz_id"] = None
            lesson["requires_enrollment"] = True
        else:
            lesson["requires_enrollment"] = False

        # Navigation: previous and next lessons
        lesson["chapter_title"] = chapter.get("title", "")
        lesson["chapter_title_am"] = chapter.get("title_am")
        lesson["chapter_number"] = chapter_number
        lesson["course"] = course

        # Previous lesson
        if lesson_number > 1:
            prev = frappe.db.get_value(
                "Course Lesson",
                {"chapter": chapter["name"], "idx": lesson_number - 1},
                _nav_fields,
                as_dict=True,
            )
            lesson["prev_lesson"] = {
                "chapter_number": chapter_number,
                "lesson_number": lesson_number - 1,
                "title": prev.get("title") if prev else None,
                "title_am": prev.get("title_am") if prev else None,
            }
        else:
            # Check previous chapter's last lesson
            prev_chapter = frappe.db.get_value(
                "Course Chapter",
                {"course": course, "idx": chapter_number - 1},
                ["name", "title"],
                as_dict=True,
            )
            if prev_chapter:
                last_lesson_in_prev = frappe.db.sql(
                    """
                    SELECT name, title, idx
                    FROM `tabCourse Lesson`
                    WHERE chapter = %(chapter)s
                    ORDER BY idx DESC
                    LIMIT 1
                    """,
                    {"chapter": prev_chapter["name"]},
                    as_dict=True,
                )
                if last_lesson_in_prev:
                    lesson["prev_lesson"] = {
                        "chapter_number": chapter_number - 1,
                        "lesson_number": last_lesson_in_prev[0]["idx"],
                        "title": last_lesson_in_prev[0]["title"],
                        "title_am": (fill_am(
                            [{"name": last_lesson_in_prev[0]["name"]}],
                            "Course Lesson", only=("title_am",),
                        )[0].get("title_am")),
                    }
                else:
                    lesson["prev_lesson"] = None
            else:
                lesson["prev_lesson"] = None

        # Next lesson
        next_lesson = frappe.db.get_value(
            "Course Lesson",
            {"chapter": chapter["name"], "idx": lesson_number + 1},
            _nav_fields,
            as_dict=True,
        )
        if next_lesson:
            lesson["next_lesson"] = {
                "chapter_number": chapter_number,
                "lesson_number": lesson_number + 1,
                "title": next_lesson.get("title"),
                "title_am": next_lesson.get("title_am"),
            }
        else:
            # Check next chapter's first lesson
            next_chapter = frappe.db.get_value(
                "Course Chapter",
                {"course": course, "idx": chapter_number + 1},
                ["name", "title"],
                as_dict=True,
            )
            if next_chapter:
                first_lesson_in_next = frappe.db.get_value(
                    "Course Lesson",
                    {"chapter": next_chapter["name"], "idx": 1},
                    _nav_fields,
                    as_dict=True,
                )
                if first_lesson_in_next:
                    lesson["next_lesson"] = {
                        "chapter_number": chapter_number + 1,
                        "lesson_number": 1,
                        "title": first_lesson_in_next.get("title"),
                        "title_am": first_lesson_in_next.get("title_am"),
                    }
                else:
                    lesson["next_lesson"] = None
            else:
                lesson["next_lesson"] = None

        # Completion status for authenticated users
        if not _is_guest():
            user = _get_current_user()
            progress_status = frappe.db.get_value(
                "LMS Course Progress",
                {
                    "member": user,
                    "course": course,
                    "lesson": lesson["name"],
                },
                "status",
            )
            lesson["is_complete"] = progress_status == "Complete"
        else:
            lesson["is_complete"] = False

        return lesson

    except (frappe.ValidationError, frappe.DoesNotExistError, frappe.PermissionError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_lesson_details failed")
        frappe.throw(_("Unable to retrieve lesson details."))


# ---------------------------------------------------------------------------
# 12. get_course_reviews  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True)
def get_course_reviews(course_name=None, limit=10, offset=0):
    """
    Return paginated reviews for a course.

    Args:
        course_name (str): Course name/ID.
        limit (int): Reviews per page (default 10, max 100).
        offset (int): Pagination offset.

    Returns:
        dict: {"reviews": [...], "total": int, "average_rating": float}
    """
    try:
        if not course_name:
            frappe.throw(_("Course name is required."), frappe.ValidationError)

        course_name = _sanitize(course_name, 200)
        limit, offset = _build_pagination(limit, offset)

        # Verify course exists
        if not frappe.db.exists("LMS Course", course_name):
            frappe.throw(
                _("Course {0} not found.").format(course_name),
                frappe.DoesNotExistError,
            )

        total = frappe.db.count(
            "LMS Course Review",
            filters={"course": course_name},
        )

        reviews = frappe.get_all(
            "LMS Course Review",
            filters={"course": course_name},
            fields=[
                "name",
                "owner",
                "rating",
                "review",
                "creation",
                "modified",
            ],
            order_by="creation desc",
            limit_page_length=limit,
            limit_start=offset,
        )

        # Enrich with user info
        for review in reviews:
            reviewer = review.get("owner", "")
            reviewer_data = frappe.db.get_value(
                "User",
                reviewer,
                ["full_name", "user_image"],
                as_dict=True,
            )
            if reviewer_data:
                review["reviewer_name"] = reviewer_data.get("full_name", reviewer)
                review["reviewer_image"] = (
                    reviewer_data.get("user_image") or get_gravatar(reviewer)
                )
            else:
                review["reviewer_name"] = reviewer
                review["reviewer_image"] = get_gravatar(reviewer)

            # Flag own review for authenticated users
            if not _is_guest():
                review["is_own"] = reviewer == _get_current_user()
            else:
                review["is_own"] = False

        # Average
        avg = frappe.db.sql(
            """
            SELECT IFNULL(AVG(rating), 0) as avg_rating
            FROM `tabLMS Course Review`
            WHERE course = %(course)s
            """,
            {"course": course_name},
            as_dict=True,
        )
        average_rating = flt(avg[0]["avg_rating"], 2) if avg else 0

        return {
            "reviews": reviews,
            "total": total,
            "average_rating": average_rating,
            "limit": limit,
            "offset": offset,
        }

    except (frappe.ValidationError, frappe.DoesNotExistError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_course_reviews failed")
        frappe.throw(_("Unable to retrieve course reviews."))


# ---------------------------------------------------------------------------
# 13. save_current_lesson  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def save_current_lesson(course_name=None, lesson_name=None):
    """
    Save the user's current lesson position for resume functionality.

    Updates the 'current_lesson' field on the user's enrollment record
    so the frontend can redirect them to where they left off.

    Args:
        course_name (str): Course name/ID.
        lesson_name (str): Lesson name/ID.

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not course_name or not lesson_name:
            frappe.throw(
                _("Both course_name and lesson_name are required."),
                frappe.ValidationError,
            )

        course_name = _sanitize(course_name, 200)
        lesson_name = _sanitize(lesson_name, 200)

        # Verify enrollment
        enrollment = frappe.db.get_value(
            "LMS Enrollment",
            {"member": user, "course": course_name},
            "name",
        )
        if not enrollment:
            frappe.throw(
                _("You are not enrolled in this course."),
                frappe.ValidationError,
            )
        if not _enrollment_has_active_access(user, course_name):
            frappe.throw(
                _("Your access to this course is not active."),
                frappe.PermissionError,
            )

        # Verify lesson exists
        if not frappe.db.exists("Course Lesson", lesson_name):
            frappe.throw(
                _("Lesson {0} not found.").format(lesson_name),
                frappe.DoesNotExistError,
            )

        frappe.db.set_value("LMS Enrollment", enrollment, "current_lesson", lesson_name)
        frappe.db.commit()

        return {"success": True}

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "save_current_lesson failed")
        frappe.throw(_("Unable to save current lesson position."))


# ---------------------------------------------------------------------------
# 14. mark_lesson_progress  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def mark_lesson_progress(course=None, chapter_number=None, lesson_number=None):
    """
    Mark a lesson as complete for the current user.

    Creates or updates an LMS Course Progress record and recalculates
    the overall enrollment progress percentage.

    Args:
        course (str): Course name/ID.
        chapter_number (int): 1-based chapter index.
        lesson_number (int): 1-based lesson index.

    Returns:
        dict: {"success": True, "progress": float, "is_course_complete": bool}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not course or chapter_number is None or lesson_number is None:
            frappe.throw(
                _("Course, chapter number, and lesson number are required."),
                frappe.ValidationError,
            )

        course = _sanitize(course, 200)
        chapter_number = cint(chapter_number)
        lesson_number = cint(lesson_number)

        # Verify enrollment
        enrollment_name = frappe.db.get_value(
            "LMS Enrollment",
            {"member": user, "course": course},
            "name",
        )
        if not enrollment_name:
            frappe.throw(
                _("You are not enrolled in this course."),
                frappe.ValidationError,
            )
        if not _enrollment_has_active_access(user, course):
            frappe.throw(
                _("Your access to this course is not active."),
                frappe.PermissionError,
            )

        # Find the chapter
        chapter_name = frappe.db.get_value(
            "Course Chapter",
            {"course": course, "idx": chapter_number},
            "name",
        )
        if not chapter_name:
            frappe.throw(
                _("Chapter {0} not found.").format(chapter_number),
                frappe.DoesNotExistError,
            )

        # Find the lesson
        lesson_name = frappe.db.get_value(
            "Course Lesson",
            {"chapter": chapter_name, "idx": lesson_number},
            "name",
        )
        if not lesson_name:
            frappe.throw(
                _("Lesson {0} not found.").format(lesson_number),
                frappe.DoesNotExistError,
            )

        # Create or update progress record
        existing_progress = frappe.db.get_value(
            "LMS Course Progress",
            {
                "member": user,
                "course": course,
                "lesson": lesson_name,
            },
            "name",
        )

        if existing_progress:
            frappe.db.set_value(
                "LMS Course Progress",
                existing_progress,
                {
                    "status": "Complete",
                    "completion_date": now_datetime(),
                },
            )
        else:
            progress_doc = frappe.get_doc(
                {
                    "doctype": "LMS Course Progress",
                    "member": user,
                    "course": course,
                    "lesson": lesson_name,
                    "chapter": chapter_name,
                    "status": "Complete",
                    "completion_date": now_datetime(),
                }
            )
            progress_doc.insert(ignore_permissions=True)

        # Recalculate overall progress
        total_lessons = frappe.db.count(
            "Course Lesson",
            filters={
                "chapter": ("in", frappe.get_all(
                    "Course Chapter",
                    filters={"course": course},
                    pluck="name",
                ))
            },
        )

        completed_lessons = frappe.db.count(
            "LMS Course Progress",
            filters={
                "member": user,
                "course": course,
                "status": "Complete",
            },
        )

        progress_pct = flt(
            (completed_lessons / total_lessons * 100) if total_lessons > 0 else 0, 2
        )

        frappe.db.set_value("LMS Enrollment", enrollment_name, "progress", progress_pct)

        # Update current lesson
        frappe.db.set_value("LMS Enrollment", enrollment_name, "current_lesson", lesson_name)

        is_course_complete = progress_pct >= 100

        # If course is complete, generate certificate if enabled
        if is_course_complete:
            _maybe_generate_certificate(user, course, enrollment_name)

        frappe.db.commit()

        return {
            "success": True,
            "progress": progress_pct,
            "completed_lessons": completed_lessons,
            "total_lessons": total_lessons,
            "is_course_complete": is_course_complete,
        }

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "mark_lesson_progress failed")
        frappe.throw(_("Unable to mark lesson progress."))


def _maybe_generate_certificate(user, course, enrollment_name):
    """
    Generate a certificate if certificates are enabled and one does not
    already exist for this user-course combination.
    """
    try:
        enable_certs = cint(
            frappe.db.get_single_value("LMS Settings", "enable_certificates")
        )
        if not enable_certs:
            return

        existing_cert = frappe.db.exists(
            "LMS Certificate",
            {"member": user, "course": course},
        )
        if existing_cert:
            return

        cert = frappe.get_doc(
            {
                "doctype": "LMS Certificate",
                "member": user,
                "course": course,
                "enrollment": enrollment_name,
                "issue_date": nowdate(),
            }
        )
        cert.insert(ignore_permissions=True)
        frappe.db.commit()

        # Telegram push (no-op unless telegram_enabled).
        try:
            from lms.lms.telegram_bot import _enqueue
            _enqueue("lms.lms.telegram_bot.notify_certificate_issued",
                     member=user,
                     course_title=frappe.db.get_value("LMS Course", course, "title") or course,
                     certificate_id=cert.get("certificate_id"))
        except Exception:
            frappe.log_error(frappe.get_traceback(), "telegram_enqueue_failed")

        from lms.lms.phone_auth import enqueue_sms
        enqueue_sms("notify_certificate", member=user,
                    course_title=frappe.db.get_value("LMS Course", course, "title") or course)

    except Exception:
        frappe.log_error(frappe.get_traceback(), "Certificate generation failed")


# ---------------------------------------------------------------------------
# 15. get_enrollment_status  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_enrollment_status(course=None):
    """
    Check if the current user is enrolled in a course.

    Args:
        course (str): Course name/ID.

    Returns:
        dict: {"is_enrolled": bool, "progress": float, "current_lesson": str,
               "enrollment_date": date}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not course:
            frappe.throw(_("Course name is required."), frappe.ValidationError)

        course = _sanitize(course, 200)

        enrollment = frappe.db.get_value(
            "LMS Enrollment",
            {"member": user, "course": course},
            ["name", "progress", "current_lesson", "enrollment_date", "creation"],
            as_dict=True,
        )

        if enrollment and _enrollment_has_active_access(user, course):
            return {
                "is_enrolled": True,
                "progress": flt(enrollment.get("progress"), 2),
                "current_lesson": enrollment.get("current_lesson"),
                "enrollment_date": enrollment.get("enrollment_date") or enrollment.get("creation"),
                "enrollment_name": enrollment.get("name"),
            }

        return {
            "is_enrolled": False,
            "progress": 0,
            "current_lesson": None,
            "enrollment_date": None,
            "enrollment_name": None,
        }

    except (frappe.AuthenticationError, frappe.ValidationError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_enrollment_status failed")
        frappe.throw(_("Unable to check enrollment status."))


# ---------------------------------------------------------------------------
# 16. get_enrolled_courses  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_enrolled_courses():
    """
    Return all courses the current user is enrolled in, along with
    progress percentage, current lesson, and course metadata.

    Returns:
        list: Enrollment records enriched with course data.
    """
    try:
        _require_login()
        user = _get_current_user()

        enrollments = frappe.get_all(
            "LMS Enrollment",
            filters={"member": user},
            fields=[
                "name",
                "course",
                "progress",
                "current_lesson",
                "enrollment_date",
                "creation",
            ],
            order_by="creation desc",
            limit_page_length=0,
        )

        result = []
        for enrollment in enrollments:
            course_data = frappe.db.get_value(
                "LMS Course",
                enrollment["course"],
                [
                    "name",
                    "title",
                    "short_introduction",
                    "image",
                    "lessons",
                    "category",
                ] + am_fields("LMS Course", ("title_am", "short_introduction_am")),
                as_dict=True,
            )

            if not course_data:
                continue
            attach_category_am([course_data])

            # Frontend aliases
            course_data["lesson_count"] = course_data.get("lessons") or 0
            chap_cnt = frappe.db.count(
                "Course Chapter",
                {"course": enrollment["course"]},
            )
            course_data["chapter_count"] = chap_cnt

            # Total lesson duration (minutes) — powers the dashboard
            # "Hours Learned" estimate (duration × progress). Guard the
            # column for older deploys that predate Course Lesson.duration.
            if frappe.db.has_column("Course Lesson", "duration"):
                course_data["total_duration"] = frappe.db.sql(
                    "SELECT COALESCE(SUM(duration), 0) FROM `tabCourse Lesson` WHERE course=%s",
                    enrollment["course"],
                )[0][0] or 0
            else:
                course_data["total_duration"] = 0

            # Instructor — from child table
            inst = frappe.db.sql(
                """SELECT instructor FROM `tabCourse Instructor`
                WHERE parent=%s AND parenttype='LMS Course'
                ORDER BY idx ASC LIMIT 1""",
                enrollment["course"],
                as_dict=True,
            )
            instructor_id = inst[0]["instructor"] if inst else None
            course_data["instructor"] = instructor_id

            if instructor_id:
                course_data["instructor_name"] = frappe.db.get_value(
                    "User", instructor_id, "full_name"
                ) or instructor_id

            # Completed lesson count
            completed_lessons = frappe.db.count(
                "LMS Course Progress",
                filters={
                    "member": user,
                    "course": enrollment["course"],
                    "status": "Complete",
                },
            )

            enrollment.update(
                {
                    "course_data": course_data,
                    "completed_lessons": completed_lessons,
                    "is_complete": flt(enrollment.get("progress")) >= 100,
                }
            )
            result.append(enrollment)

        return result

    except frappe.AuthenticationError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_enrolled_courses failed")
        frappe.throw(_("Unable to retrieve enrolled courses."))


# ---------------------------------------------------------------------------
# 17. get_certificates  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_certificates():
    """
    Return all certificates earned by the current user.

    Returns:
        list: Certificate records with associated course data.
    """
    try:
        _require_login()
        user = _get_current_user()

        certificates = frappe.get_all(
            "LMS Certificate",
            filters={"member": user},
            fields=[
                "name",
                "course",
                "issue_date",
                "certificate_id",
                "creation",
                "member",
                "member_name",
            ],
            order_by="creation desc",
            limit_page_length=0,
        )

        for cert in certificates:
            # The student portal's certificate card renders `student_name`
            # ("Awarded to …"); map it from the stored member_name (fall back
            # to the User's full name) so the awardee always shows.
            cert["student"] = cert.get("member")
            cert["student_name"] = (
                cert.get("member_name")
                or frappe.db.get_value("User", cert.get("member"), "full_name")
                or cert.get("member")
            )
            course_data = frappe.db.get_value(
                "LMS Course",
                cert["course"],
                ["title", "image"],
                as_dict=True,
            )
            if course_data:
                cert["course_title"] = course_data.get("title", "")
                cert["course_image"] = course_data.get("image", "")
                # Instructor from child table
                inst = frappe.db.sql(
                    """SELECT instructor FROM `tabCourse Instructor`
                    WHERE parent=%s AND parenttype='LMS Course'
                    ORDER BY idx ASC LIMIT 1""",
                    cert["course"],
                    as_dict=True,
                )
                if inst:
                    cert["instructor_name"] = frappe.db.get_value(
                        "User", inst[0]["instructor"], "full_name"
                    ) or inst[0]["instructor"]
                else:
                    cert["instructor_name"] = None
            else:
                cert["course_title"] = cert["course"]
                cert["course_image"] = None
                cert["instructor_name"] = None

        return certificates

    except frappe.AuthenticationError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_certificates failed")
        frappe.throw(_("Unable to retrieve certificates."))


# ---------------------------------------------------------------------------
# 17b. get_certificate_pdf  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_certificate_pdf(certificate=None):
    """Render a certificate as a downloadable PDF.

    The certificate must belong to the requesting user (or the requester must
    be a System Manager). Generates a simple branded HTML document and uses
    Frappe's wkhtmltopdf wrapper to convert it to PDF, then streams it as the
    response body.
    """
    try:
        _require_login()
        user = _get_current_user()

        if not certificate:
            frappe.throw(_("certificate is required"), frappe.ValidationError)

        certificate = _sanitize(certificate, 200)

        cert = frappe.db.get_value(
            "LMS Certificate",
            certificate,
            ["name", "member", "course", "certificate_id", "issue_date", "member_name", "course_title"],
            as_dict=True,
        )
        if not cert:
            frappe.throw(_("Certificate not found."), frappe.DoesNotExistError)

        is_admin = "System Manager" in frappe.get_roles(user)
        if cert.member != user and not is_admin:
            frappe.throw(_("You do not have permission to download this certificate."),
                         frappe.PermissionError)

        student_name = cert.member_name or frappe.db.get_value("User", cert.member, "full_name") or cert.member
        course_title = cert.course_title or frappe.db.get_value("LMS Course", cert.course, "title") or cert.course
        issue_date = cert.issue_date or ""

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
          <meta charset="utf-8" />
          <title>Certificate — {frappe.utils.escape_html(student_name)}</title>
          <style>
            @page {{ size: A4 landscape; margin: 0; }}
            body {{
              font-family: Georgia, serif;
              margin: 0;
              padding: 60px;
              background: #F5F2EC;
              color: #1A2F23;
            }}
            .frame {{
              border: 4px double #C9A96E;
              padding: 50px 60px;
              text-align: center;
              min-height: 480px;
              display: flex;
              flex-direction: column;
              justify-content: center;
              background: #fff;
            }}
            .academy {{
              font-size: 14px;
              letter-spacing: 6px;
              text-transform: uppercase;
              color: #C9A96E;
              margin-bottom: 8px;
            }}
            .subtitle {{
              font-size: 11px;
              letter-spacing: 4px;
              text-transform: uppercase;
              color: #888;
              margin-bottom: 50px;
            }}
            h1 {{ font-size: 42px; font-weight: 400; font-style: italic; margin: 24px 0; }}
            .student {{ font-size: 28px; font-weight: bold; margin: 12px 0; }}
            .course {{ font-size: 22px; margin: 24px 0; font-style: italic; }}
            .meta {{ margin-top: 50px; font-size: 12px; color: #555; }}
            .id {{ margin-top: 8px; font-size: 10px; font-family: monospace; color: #999; }}
          </style>
        </head>
        <body>
          <div class="frame">
            <p class="academy">Delta SPMU Academy</p>
            <p class="subtitle">Certificate of Completion</p>
            <h1>This is to certify that</h1>
            <p class="student">{frappe.utils.escape_html(student_name)}</p>
            <p>has successfully completed the program</p>
            <p class="course">{frappe.utils.escape_html(course_title)}</p>
            <p class="meta">Issued on {frappe.utils.escape_html(str(issue_date))}</p>
            <p class="id">Certificate ID: {frappe.utils.escape_html(cert.certificate_id or cert.name)}</p>
          </div>
        </body>
        </html>
        """

        from frappe.utils.pdf import get_pdf
        pdf_bytes = get_pdf(html, options={"orientation": "Landscape", "page-size": "A4"})

        frappe.local.response.filename = f"{cert.certificate_id or cert.name}.pdf"
        frappe.local.response.filecontent = pdf_bytes
        frappe.local.response.type = "pdf"
        return

    except (frappe.AuthenticationError, frappe.PermissionError, frappe.ValidationError, frappe.DoesNotExistError):
        raise
    except Exception:
        frappe.log_error(frappe.get_traceback(), "get_certificate_pdf failed")
        frappe.throw(_("Unable to generate certificate PDF."))


# ---------------------------------------------------------------------------
# 18. update_user_profile  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def update_user_profile(data=None):
    """
    Update the current user's profile information.

    Accepts a JSON object or dict with allowed profile fields. Only
    whitelisted fields can be updated to prevent privilege escalation.

    Args:
        data (str|dict): Profile fields to update. Allowed fields:
            first_name, last_name, bio, location, phone, mobile_no,
            birth_date, gender, language, time_zone, user_image.

    Returns:
        dict: {"success": True, "updated_fields": [...]}
    """
    try:
        _require_login()
        user = _get_current_user()

        data = _parse_json_param(data)
        if not data or not isinstance(data, dict):
            frappe.throw(_("Profile data is required."), frappe.ValidationError)

        allowed_fields = {
            "first_name",
            "last_name",
            "bio",
            "location",
            "phone",
            "mobile_no",
            "birth_date",
            "gender",
            "language",
            "time_zone",
            "user_image",
            "interest",
        }

        updates = {}
        for field, value in data.items():
            if field not in allowed_fields:
                continue
            if field == "bio":
                updates[field] = _sanitize(value, 5000)
            elif field == "birth_date":
                try:
                    updates[field] = getdate(value) if value else None
                except Exception:
                    frappe.throw(_("Invalid birth date format."), frappe.ValidationError)
            elif field == "user_image":
                updates[field] = _sanitize(value, 500)
            else:
                updates[field] = _sanitize(value, 200)

        if not updates:
            frappe.throw(_("No valid fields to update."), frappe.ValidationError)

        for field, value in updates.items():
            frappe.db.set_value("User", user, field, value)

        # Rebuild full_name if first/last changed
        if "first_name" in updates or "last_name" in updates:
            first = frappe.db.get_value("User", user, "first_name") or ""
            last = frappe.db.get_value("User", user, "last_name") or ""
            full = f"{first} {last}".strip()
            frappe.db.set_value("User", user, "full_name", full)

        frappe.db.commit()

        return {
            "success": True,
            "updated_fields": list(updates.keys()),
        }

    except (frappe.AuthenticationError, frappe.ValidationError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "update_user_profile failed")
        frappe.throw(_("Unable to update profile."))


# ---------------------------------------------------------------------------
# 19. get_user_bio  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_user_bio():
    """
    Return the current user's bio/about information.

    Returns:
        dict: {"bio": str, "full_name": str, "user_image": str}
    """
    try:
        _require_login()
        user = _get_current_user()

        user_data = frappe.db.get_value(
            "User",
            user,
            ["full_name", "bio", "user_image", "location", "interest"],
            as_dict=True,
        )

        if not user_data:
            frappe.throw(_("User not found."), frappe.DoesNotExistError)

        user_data["user_image"] = user_data.get("user_image") or get_gravatar(user)

        return user_data

    except (frappe.AuthenticationError, frappe.DoesNotExistError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_user_bio failed")
        frappe.throw(_("Unable to retrieve user bio."))


# ---------------------------------------------------------------------------
# 20. update_notification_preferences  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def update_notification_preferences(prefs=None):
    """
    Save the user's notification preference settings.

    Stores preferences in the User Settings doctype as a JSON blob.
    Supports toggles for email, push, in-app notification channels
    and per-category settings (enrollment, completion, review, etc.).

    Args:
        prefs (str|dict): Notification preferences.

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        prefs = _parse_json_param(prefs)
        if not prefs or not isinstance(prefs, dict):
            frappe.throw(
                _("Notification preferences data is required."),
                frappe.ValidationError,
            )

        allowed_keys = {
            "email_notifications",
            "push_notifications",
            "in_app_notifications",
            "enrollment_alerts",
            "completion_alerts",
            "review_alerts",
            "announcement_alerts",
            "marketing_emails",
            "weekly_digest",
            "daily_digest",
        }

        clean_prefs = {}
        for key, value in prefs.items():
            if key in allowed_keys:
                clean_prefs[key] = bool(cint(value))

        if not clean_prefs:
            frappe.throw(
                _("No valid notification preferences provided."),
                frappe.ValidationError,
            )

        # Store in User Settings as JSON
        existing = frappe.db.get_value(
            "User Settings",
            {"user": user},
            "name",
        )

        prefs_json = json.dumps(clean_prefs)

        if existing:
            frappe.db.set_value(
                "User Settings",
                existing,
                "notification_preferences",
                prefs_json,
            )
        else:
            try:
                settings = frappe.get_doc(
                    {
                        "doctype": "User Settings",
                        "user": user,
                        "notification_preferences": prefs_json,
                    }
                )
                settings.insert(ignore_permissions=True)
            except Exception:
                # Fallback: store directly on user meta
                frappe.db.set_value(
                    "User", user, "notification_preferences", prefs_json
                )

        frappe.db.commit()

        return {"success": True, "preferences": clean_prefs}

    except (frappe.AuthenticationError, frappe.ValidationError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "update_notification_preferences failed")
        frappe.throw(_("Unable to update notification preferences."))


# ---------------------------------------------------------------------------
# 21. delete_user_account  (authenticated)
# ---------------------------------------------------------------------------

# Optional profile and credential columns on User, cleared on deletion. Some come
# from custom fields, so each is checked against the site's schema before use.
_PERSONAL_USER_FIELDS = (
    "middle_name", "gender", "country", "city", "headline", "profession",
    "college", "branch", "user_category", "cover_image", "banner_image",
    "linkedin", "github", "twitter", "medium", "email_signature",
    "open_to", "preferred_location", "dream_companies", "attire",
    "collaboration", "role", "location_preference", "time", "company_type",
    "telegram_chat_id", "telegram_username", "telegram_linked_on",
    "api_key", "api_secret", "reset_password_key",
    "last_reset_password_key_generated_on", "restrict_ip", "last_ip",
)


def _delete_user_records(user):
    """Delete the login, activity and profile rows kept about *user*."""
    for df in frappe.get_meta("User").get_table_fields():
        frappe.db.delete(df.options, {"parent": user, "parenttype": "User"})

    for doctype, filters in (
        ("__Auth", {"doctype": "User", "name": user}),
        ("DefaultValue", {"parent": user}),
        ("Activity Log", {"user": user}),
        ("Activity Log", {"reference_doctype": "User", "reference_name": user}),
        ("Version", {"ref_doctype": "User", "docname": user}),
        ("DocShare", {"user": user}),
        ("DocShare", {"share_doctype": "User", "share_name": user}),
        ("Notification Log", {"for_user": user}),
        ("Notification Settings", {"name": user}),
        ("Comment", {"comment_email": user}),
    ):
        frappe.db.delete(doctype, filters)


def _rename_user_record(user, new_name):
    """Give a User row a new primary key and repoint everything linked to it.

    These are the steps of ``frappe.rename_doc`` without its site-wide
    ``clear_cache()``, which would also drop every rate-limit counter and
    pending login code. Delete the user's Sessions and Notification Settings
    first: ``after_rename`` commits, or calls ``rename_doc``, if it finds any.
    """
    from frappe.model.rename_doc import (
        get_link_fields,
        rename_dynamic_links,
        rename_parent_and_child,
        update_attachments,
        update_link_field_values,
    )

    rename_parent_and_child("User", user, new_name, frappe.get_meta("User"))
    update_link_field_values(get_link_fields("User"), user, new_name, "User")
    rename_dynamic_links("User", user, new_name)
    update_attachments("User", user, new_name)
    # Sets email to the new name, and owner / modified_by in every table.
    frappe.get_doc("User", new_name).run_method("after_rename", user, new_name, False)
    frappe.db.set_value("User", new_name, "modified_by", new_name, update_modified=False)

    # Course Access is named CA-<user>-<course>. Under the old name it would
    # collide when a new account with this email buys the same course.
    for access in frappe.get_all("Course Access", filters={"user": new_name}, pluck="name"):
        new_access = access.replace(user, new_name)
        if new_access == access:
            continue
        for doctype, field, filters in (
            ("Course Access", "name", {"name": access}),
            ("Course Access", "amended_from", {"amended_from": access}),
            ("Comment", "reference_name",
             {"reference_doctype": "Course Access", "reference_name": access}),
            ("Version", "docname", {"ref_doctype": "Course Access", "docname": access}),
        ):
            frappe.db.set_value(doctype, filters, field, new_access, update_modified=False)


def _refresh_copied_user_fields(user):
    """Rewrite columns that hold a copy of *user*'s name, username or photo.

    Many doctypes copy these from User through ``fetch_from`` (for example
    ``member_name``) when a row is saved, so changing User does not reach them.
    """
    from frappe.model.rename_doc import get_link_fields

    links = {
        (link["parent"], link["fieldname"])
        for link in get_link_fields("User") if not link["issingle"]
    }
    filters = {"fetch_from": ["like", "%.%"]}
    fetched = [
        (row.parent, row.fieldname, row.fetch_from)
        for row in frappe.get_all(
            "DocField", filters=filters, fields=["parent", "fieldname", "fetch_from"])
    ] + [
        (row.dt, row.fieldname, row.fetch_from)
        for row in frappe.get_all(
            "Custom Field", filters=filters, fields=["dt", "fieldname", "fetch_from"])
    ]
    for doctype, fieldname, fetch_from in fetched:
        link_field, source = (part.strip() for part in fetch_from.split(".", 1))
        if (doctype, link_field) not in links:
            continue
        if not (frappe.db.has_column(doctype, fieldname) and frappe.db.has_column("User", source)):
            continue
        frappe.db.set_value(
            doctype, {link_field: user}, fieldname,
            frappe.db.get_value("User", user, source), update_modified=False,
        )


def _delete_user_files(user, image_urls):
    """Delete files attached to the User record, and the user's own images."""
    names = set(frappe.get_all(
        "File",
        filters={"attached_to_doctype": "User", "attached_to_name": user},
        pluck="name",
    ))
    if image_urls:
        names.update(frappe.get_all(
            "File", filters={"owner": user, "file_url": ["in", image_urls]}, pluck="name",
        ))
    for name in names:
        # Permanently: otherwise a copy is kept in Deleted Document.
        frappe.delete_doc(
            "File", name, force=True, ignore_permissions=True, delete_permanently=True
        )


@frappe.whitelist()
def delete_user_account():
    """
    GDPR-compliant account deletion for the current user.

    This endpoint:
    1. Anonymizes personal data (name, email, bio, phone, etc.)
    2. Removes enrollment, progress and certificate records
    3. Anonymizes reviews (keeps ratings, removes reviewer identity)
    4. Removes login, activity and profile records
    5. Disables the user account and renames it to an anonymous ID

    The user record is retained in anonymized form so that payments stay
    linked to it. Because it is renamed, the email is free again: signing up
    with it creates a new, empty account.

    Returns:
        dict: {"success": True, "message": str}
    """
    user = _get_current_user()
    try:
        _require_login()

        # Prevent admin self-deletion
        if _has_role(user, "System Manager"):
            frappe.throw(
                _("System Manager accounts cannot be deleted via this endpoint. "
                  "Please contact support."),
                frappe.ValidationError,
            )

        # Generate anonymized identifier
        anon_id = frappe.generate_hash(length=12)
        anon_email = f"deleted-{anon_id}@anonymized.local"
        anon_name = f"Deleted User {anon_id[:6]}"

        user_meta = frappe.get_meta("User")
        image_urls = [
            url for url in frappe.db.get_value(
                "User", user, ["user_image", "cover_image", "banner_image"]
            ) if url
        ]

        # 1. Anonymize user record
        frappe.db.set_value(
            "User",
            user,
            {
                **{f: None for f in _PERSONAL_USER_FIELDS if user_meta.has_field(f)},
                "first_name": "Deleted",
                "last_name": "User",
                "full_name": anon_name,
                "email": anon_email,
                "username": None,
                "bio": "",
                "location": "",
                "phone": "",
                # Unique columns: NULL, not "", or a second deletion collides.
                "mobile_no": None,
                "verified_phone": None,
                "verified_phone_on": None,
                "birth_date": None,
                "user_image": "",
                "interest": "",
                "enabled": 0,
            },
        )

        # 2. Remove enrollments
        enrollments = frappe.get_all(
            "LMS Enrollment",
            filters={"member": user},
            fields=["name"],
            limit_page_length=0,
        )
        for enr in enrollments:
            frappe.db.delete("LMS Enrollment", enr["name"])

        # 3. Remove course progress
        progress_records = frappe.get_all(
            "LMS Course Progress",
            filters={"member": user},
            fields=["name"],
            limit_page_length=0,
        )
        for pr in progress_records:
            frappe.db.delete("LMS Course Progress", pr["name"])

        # 4. Anonymize reviews (keep the rating data, remove identity)
        reviews = frappe.get_all(
            "LMS Course Review",
            filters={"owner": user},
            fields=["name"],
            limit_page_length=0,
        )
        for rev in reviews:
            frappe.db.set_value(
                "LMS Course Review",
                rev["name"],
                {
                    "owner": anon_email,
                    "review": _("[Review removed — account deleted]"),
                },
            )

        # 5. Remove certificates
        certificates = frappe.get_all(
            "LMS Certificate",
            filters={"member": user},
            fields=["name"],
            limit_page_length=0,
        )
        for cert in certificates:
            frappe.db.delete("LMS Certificate", cert["name"])

        # 6. Remove user settings (a raw Frappe table, not a DocType)
        frappe.db.delete("__UserSettings", {"user": user})

        # 7. Remove the Contact that Frappe creates for each user (it copies
        #    the name, email and phone)
        contacts = frappe.get_all(
            "Contact",
            filters={"user": user},
            fields=["name"],
            limit_page_length=0,
        )
        for contact in contacts:
            frappe.db.delete("Contact Email", {"parent": contact["name"]})
            frappe.db.delete("Contact Phone", {"parent": contact["name"]})
            frappe.db.delete("Contact", contact["name"])

        # 8. Remove sessions and the records kept about the account
        session_ids = frappe.db.sql_list(
            "SELECT sid FROM `tabSessions` WHERE user = %s", (user,)
        )
        frappe.db.delete("Sessions", {"user": user})
        _delete_user_records(user)

        # 9. Rename the record, which frees the email for a new sign-up
        _rename_user_record(user, anon_email)
        _refresh_copied_user_fields(anon_email)

        # 10. Remove uploaded photos, then the comments on the record (deleting
        #     a file adds one)
        _delete_user_files(anon_email, image_urls)
        frappe.db.delete(
            "Comment", {"reference_doctype": "User", "reference_name": anon_email}
        )

        # 11. Log the deletion for audit. This and the logout below run as the
        #     renamed user, so they are not stamped with the old email.
        frappe.session.user = anon_email
        frappe.log_error(
            message=f"User account deleted and anonymized: {anon_email}",
            title="GDPR Account Deletion",
        )

        frappe.db.commit()

        # Drop cached copies of the old record and its sessions
        for sid in session_ids:
            frappe.cache().hdel("session", sid)
            frappe.cache().hdel("last_db_session_update", sid)
        frappe.cache().delete_value("enabled_users")
        frappe.clear_document_cache("User", user)
        frappe.clear_cache(user=user)

        # Clear session
        frappe.local.login_manager.logout()

        return {
            "success": True,
            "message": _(
                "Your account has been deleted and personal data anonymized. "
                "You have been logged out."
            ),
        }

    except (frappe.AuthenticationError, frappe.ValidationError):
        raise
    except Exception as e:
        # All or nothing: never leave a half-deleted account behind.
        frappe.db.rollback()
        frappe.session.user = user
        frappe.log_error(frappe.get_traceback(), "delete_user_account failed")
        frappe.throw(_("Unable to delete account. Please contact support."))


# ---------------------------------------------------------------------------
# 22. get_transaction_history  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_transaction_history(limit=20, offset=0):
    """
    Return the payment/transaction history for the current user.

    Queries payment-related doctypes for records associated with the
    current user's email.

    Args:
        limit (int): Results per page (default 20, max 100).
        offset (int): Pagination offset.

    Returns:
        dict: {"transactions": [...], "total": int}
    """
    try:
        _require_login()
        user = _get_current_user()
        limit, offset = _build_pagination(limit, offset)

        # Try LMS Payment doctype first
        total = 0
        transactions = []

        try:
            total = frappe.db.count(
                "LMS Payment",
                filters={"member": user},
            )

            transactions = frappe.get_all(
                "LMS Payment",
                filters={"member": user},
                fields=[
                    "name",
                    "course",
                    "amount",
                    "currency",
                    "payment_gateway",
                    "transaction_id",
                    "status",
                    "creation",
                    "modified",
                ],
                order_by="creation desc",
                limit_page_length=limit,
                limit_start=offset,
            )
        except Exception:
            # Fallback: try Payment Entry or custom payment doctype
            try:
                total = frappe.db.count(
                    "Payment Entry",
                    filters={"party": user, "party_type": "Customer"},
                )
                transactions = frappe.get_all(
                    "Payment Entry",
                    filters={"party": user, "party_type": "Customer"},
                    fields=[
                        "name",
                        "paid_amount as amount",
                        "paid_to_account_currency as currency",
                        "reference_no as transaction_id",
                        "status",
                        "creation",
                        "modified",
                    ],
                    order_by="creation desc",
                    limit_page_length=limit,
                    limit_start=offset,
                )
            except Exception:
                pass

        # Enrich with course title
        for txn in transactions:
            if txn.get("course"):
                txn["course_title"] = frappe.db.get_value(
                    "LMS Course", txn["course"], "title"
                ) or txn["course"]

        return {
            "transactions": transactions,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    except frappe.AuthenticationError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_transaction_history failed")
        frappe.throw(_("Unable to retrieve transaction history."))


# ---------------------------------------------------------------------------
# 23. submit_review  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def submit_review(course=None, rating=None, review=None):
    """
    Submit a course review.

    Users can only submit one review per course. If a review already
    exists, it is updated. The user must be enrolled in the course.

    Args:
        course (str): Course name/ID.
        rating (int): Rating from 1 to 5.
        review (str): Review text.

    Returns:
        dict: {"success": True, "review_name": str}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not course or rating is None:
            frappe.throw(
                _("Course and rating are required."),
                frappe.ValidationError,
            )

        course = _sanitize(course, 200)
        rating = _validate_rating(rating)
        review_text = _sanitize(review, 5000) if review else ""

        # Verify course exists
        if not frappe.db.exists("LMS Course", course):
            frappe.throw(
                _("Course {0} not found.").format(course),
                frappe.DoesNotExistError,
            )

        # Verify enrollment
        enrolled = frappe.db.exists(
            "LMS Enrollment", {"member": user, "course": course}
        )
        if not enrolled:
            frappe.throw(
                _("You must be enrolled in this course to submit a review."),
                frappe.ValidationError,
            )

        # Check for existing review
        existing_review = frappe.db.get_value(
            "LMS Course Review",
            {"course": course, "owner": user},
            "name",
        )

        if existing_review:
            # Update existing review
            frappe.db.set_value(
                "LMS Course Review",
                existing_review,
                {
                    "rating": rating,
                    "review": review_text,
                    "modified": now_datetime(),
                },
            )
            review_name = existing_review
        else:
            # Create new review
            review_doc = frappe.get_doc(
                {
                    "doctype": "LMS Course Review",
                    "course": course,
                    "rating": rating,
                    "review": review_text,
                }
            )
            review_doc.insert(ignore_permissions=True)
            review_name = review_doc.name

        # Update course average rating
        _update_course_avg_rating(course)

        frappe.db.commit()

        return {
            "success": True,
            "review_name": review_name,
            "is_update": bool(existing_review),
        }

    except (frappe.AuthenticationError, frappe.ValidationError, frappe.DoesNotExistError):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "submit_review failed")
        frappe.throw(_("Unable to submit review."))


def _update_course_avg_rating(course):
    """Recalculate and update the average rating for a course."""
    try:
        result = frappe.db.sql(
            """
            SELECT
                IFNULL(AVG(rating), 0) as avg_rating,
                COUNT(*) as total_reviews
            FROM `tabLMS Course Review`
            WHERE course = %(course)s
            """,
            {"course": course},
            as_dict=True,
        )
        if result:
            frappe.db.set_value(
                "LMS Course",
                course,
                {
                    "rating": flt(result[0]["avg_rating"], 2),
                },
            )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Update avg rating failed")


# ---------------------------------------------------------------------------
# 24. delete_review  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def delete_review(review_name=None):
    """
    Delete a course review.

    Users can only delete their own reviews. Admins and LMS Managers
    can delete any review.

    Args:
        review_name (str): The name/ID of the review to delete.

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not review_name:
            frappe.throw(_("Review name is required."), frappe.ValidationError)

        review_name = _sanitize(review_name, 200)

        # Verify review exists and get its data
        review_data = frappe.db.get_value(
            "LMS Course Review",
            review_name,
            ["name", "owner", "course"],
            as_dict=True,
        )

        if not review_data:
            frappe.throw(
                _("Review {0} not found.").format(review_name),
                frappe.DoesNotExistError,
            )

        # Permission check: owner or admin
        is_owner = review_data["owner"] == user
        is_admin = _has_role(user, "System Manager") or _has_role(user, "LMS Manager")

        if not is_owner and not is_admin:
            frappe.throw(
                _("You do not have permission to delete this review."),
                frappe.PermissionError,
            )

        course = review_data["course"]

        # Delete the review
        frappe.db.delete("LMS Course Review", review_name)

        # Recalculate average rating
        _update_course_avg_rating(course)

        frappe.db.commit()

        return {"success": True}

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "delete_review failed")
        frappe.throw(_("Unable to delete review."))


# ---------------------------------------------------------------------------
# 25. delete_course  (admin, authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def delete_course(course=None):
    """
    Soft-delete a course (admin only).

    Sets the course as unpublished and marks it as archived rather than
    physically deleting it, preserving enrollment and progress data for
    audit purposes.

    Args:
        course (str): Course name/ID.

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not course:
            frappe.throw(_("Course name is required."), frappe.ValidationError)

        course = _sanitize(course, 200)

        # Permission check: only admins and course creators
        is_admin = _has_role(user, "System Manager") or _has_role(user, "LMS Manager")
        # Check if user is one of the course instructors (child table)
        course_instructor = frappe.db.sql(
            """SELECT instructor FROM `tabCourse Instructor`
            WHERE parent=%s AND parenttype='LMS Course' AND instructor=%s LIMIT 1""",
            (course, user),
            as_dict=True,
        )
        is_course_instructor = bool(course_instructor)

        if not is_admin and not is_course_instructor:
            frappe.throw(
                _("You do not have permission to delete this course."),
                frappe.PermissionError,
            )

        # Verify course exists
        if not frappe.db.exists("LMS Course", course):
            frappe.throw(
                _("Course {0} not found.").format(course),
                frappe.DoesNotExistError,
            )

        # Soft delete: unpublish and mark archived
        frappe.db.set_value(
            "LMS Course",
            course,
            {
                "published": 0,
                "status": "Archived",
                "archived_on": now_datetime(),
                "archived_by": user,
            },
        )

        frappe.db.commit()

        frappe.log_error(
            message=f"Course soft-deleted: {course} by {user}",
            title="Course Deletion Audit",
        )

        return {"success": True, "message": _("Course has been archived.")}

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "delete_course failed")
        frappe.throw(_("Unable to delete course."))


# ---------------------------------------------------------------------------
# 26. delete_lesson  (admin, authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def delete_lesson(lesson=None, chapter=None):
    """
    Delete a lesson from a chapter (admin/instructor only).

    Physically removes the lesson record and reindexes remaining
    lessons within the chapter to maintain sequential ordering.

    Args:
        lesson (str): Lesson name/ID.
        chapter (str): Parent chapter name/ID (for verification).

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not lesson:
            frappe.throw(_("Lesson name is required."), frappe.ValidationError)

        lesson = _sanitize(lesson, 200)
        chapter = _sanitize(chapter, 200) if chapter else None

        # Verify lesson exists
        lesson_data = frappe.db.get_value(
            "Course Lesson",
            lesson,
            ["name", "chapter", "idx"],
            as_dict=True,
        )
        if not lesson_data:
            frappe.throw(
                _("Lesson {0} not found.").format(lesson),
                frappe.DoesNotExistError,
            )

        # Verify chapter matches if provided
        if chapter and lesson_data["chapter"] != chapter:
            frappe.throw(
                _("Lesson does not belong to the specified chapter."),
                frappe.ValidationError,
            )

        actual_chapter = lesson_data["chapter"]

        # Get the course for permission check
        course_name = frappe.db.get_value("Course Chapter", actual_chapter, "course")
        if not course_name:
            frappe.throw(_("Associated course not found."), frappe.DoesNotExistError)

        # Permission check
        is_admin = _has_role(user, "System Manager") or _has_role(user, "LMS Manager")
        is_course_instructor = bool(frappe.db.sql(
            """SELECT 1 FROM `tabCourse Instructor`
            WHERE parent=%s AND parenttype='LMS Course' AND instructor=%s LIMIT 1""",
            (course_name, user),
        ))

        if not is_admin and not is_course_instructor:
            frappe.throw(
                _("You do not have permission to delete this lesson."),
                frappe.PermissionError,
            )

        # Remove any progress records for this lesson
        progress_records = frappe.get_all(
            "LMS Course Progress",
            filters={"lesson": lesson},
            fields=["name"],
            limit_page_length=0,
        )
        for pr in progress_records:
            frappe.db.delete("LMS Course Progress", pr["name"])

        # Delete the lesson
        frappe.db.delete("Course Lesson", lesson)

        # Reindex remaining lessons in the chapter
        remaining_lessons = frappe.get_all(
            "Course Lesson",
            filters={"chapter": actual_chapter},
            fields=["name"],
            order_by="idx asc",
            limit_page_length=0,
        )
        for new_idx, remaining in enumerate(remaining_lessons, start=1):
            frappe.db.set_value("Course Lesson", remaining["name"], "idx", new_idx)

        # Update course lesson count
        total_lessons = 0
        chapters = frappe.get_all(
            "Course Chapter",
            filters={"course": course_name},
            fields=["name"],
            limit_page_length=0,
        )
        for ch in chapters:
            total_lessons += frappe.db.count(
                "Course Lesson", filters={"chapter": ch["name"]}
            )

        frappe.db.set_value("LMS Course", course_name, "lessons", total_lessons)

        frappe.db.commit()

        return {"success": True}

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "delete_lesson failed")
        frappe.throw(_("Unable to delete lesson."))


# ---------------------------------------------------------------------------
# 27. get_notifications  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_notifications(limit=20, offset=0):
    """
    Return paginated notifications for the current user.

    Fetches from the Notification Log doctype, filtered to the
    current user as the recipient.

    Args:
        limit (int): Results per page (default 20, max 100).
        offset (int): Pagination offset.

    Returns:
        dict: {"notifications": [...], "total": int, "unread_count": int}
    """
    try:
        _require_login()
        user = _get_current_user()
        limit, offset = _build_pagination(limit, offset)

        total = frappe.db.count(
            "Notification Log",
            filters={"for_user": user},
        )

        unread_count = frappe.db.count(
            "Notification Log",
            filters={"for_user": user, "read": 0},
        )

        notifications = frappe.get_all(
            "Notification Log",
            filters={"for_user": user},
            fields=[
                "name",
                "subject",
                "type",
                "document_type",
                "document_name",
                "from_user",
                "email_content",
                "read",
                "creation",
            ],
            order_by="creation desc",
            limit_page_length=limit,
            limit_start=offset,
        )

        # Enrich with sender info
        for notif in notifications:
            if notif.get("from_user"):
                sender_name = frappe.db.get_value(
                    "User", notif["from_user"], "full_name"
                )
                notif["from_user_name"] = sender_name or notif["from_user"]
                notif["from_user_image"] = _get_user_avatar(notif["from_user"])
            notif["read"] = bool(cint(notif.get("read")))

        return {
            "notifications": notifications,
            "total": total,
            "unread_count": unread_count,
            "limit": limit,
            "offset": offset,
        }

    except frappe.AuthenticationError:
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "get_notifications failed")
        frappe.throw(_("Unable to retrieve notifications."))


# ---------------------------------------------------------------------------
# 28. mark_notification_read  (authenticated)
# ---------------------------------------------------------------------------

@frappe.whitelist()
def mark_notification_read(notification=None):
    """
    Mark a specific notification as read.

    Also supports marking all notifications as read by passing
    notification="all".

    Args:
        notification (str): Notification Log name, or "all" to mark
            all notifications as read.

    Returns:
        dict: {"success": True}
    """
    try:
        _require_login()
        user = _get_current_user()

        if not notification:
            frappe.throw(
                _("Notification name is required."),
                frappe.ValidationError,
            )

        notification = _sanitize(notification, 200)

        if notification.lower() == "all":
            # Mark all unread notifications as read
            frappe.db.sql(
                """
                UPDATE `tabNotification Log`
                SET `read` = 1, `modified` = %(now)s
                WHERE `for_user` = %(user)s AND `read` = 0
                """,
                {"user": user, "now": now_datetime()},
            )
        else:
            # Verify notification exists and belongs to user
            notif_data = frappe.db.get_value(
                "Notification Log",
                notification,
                ["name", "for_user"],
                as_dict=True,
            )

            if not notif_data:
                frappe.throw(
                    _("Notification {0} not found.").format(notification),
                    frappe.DoesNotExistError,
                )

            if notif_data["for_user"] != user:
                frappe.throw(
                    _("You do not have permission to modify this notification."),
                    frappe.PermissionError,
                )

            frappe.db.set_value("Notification Log", notification, "read", 1)

        frappe.db.commit()

        return {"success": True}

    except (
        frappe.AuthenticationError,
        frappe.ValidationError,
        frappe.DoesNotExistError,
        frappe.PermissionError,
    ):
        raise
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "mark_notification_read failed")
        frappe.throw(_("Unable to mark notification as read."))


# ---------------------------------------------------------------------------
# Admin: change own password (authenticated, POST)
# ---------------------------------------------------------------------------
@frappe.whitelist()
def admin_change_password(new_password=None, confirm_password=None):
    """Change the currently-logged-in user's password.

    Requires:
        - user is logged in
        - new_password matches confirm_password
        - new_password is at least 10 characters
    """
    user = _get_current_user()
    if not user or user == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)

    new_password = (new_password or "").strip()
    confirm_password = (confirm_password or "").strip()

    if not new_password or not confirm_password:
        frappe.throw(_("Both password fields are required."), frappe.MandatoryError)

    if new_password != confirm_password:
        frappe.throw(_("Passwords do not match."), frappe.ValidationError)

    if len(new_password) < 10:
        frappe.throw(_("Password must be at least 10 characters."), frappe.ValidationError)

    # Use Frappe's built-in password setter (handles hashing + history)
    from frappe.utils.password import update_password as frappe_update_password
    frappe_update_password(user, new_password)
    frappe.db.commit()

    return {"success": True}


# ---------------------------------------------------------------------------
# Contact form submission (guest, POST)
# ---------------------------------------------------------------------------
CONTACT_RECIPIENT = "info@deltaspmu.com"
CONTACT_SUBJECTS = {
    "general": "General Inquiry",
    "courses": "Course Information",
    "technical": "Technical Support",
    "payment": "Payment Issue",
}


@frappe.whitelist(allow_guest=True)
def submit_contact_form(name=None, email=None, subject=None, message=None):
    """Receive a contact form submission from the marketing/student site and
    deliver it to the configured operations inbox.

    Rate-limited: 5 submissions per hour per remote IP (Redis-backed via the
    lms.lms.security module). Returns ``{"success": True}`` on delivery.
    """
    name = _sanitize(name, max_length=120)
    email = _sanitize(email, max_length=180)
    subject_key = _sanitize(subject, max_length=40)
    message = _sanitize(message, max_length=5000)

    if not (name and email and subject_key and message):
        frappe.throw(_("All fields are required."), frappe.MandatoryError)

    # Basic email validation
    import re
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        frappe.throw(_("Please provide a valid email address."), frappe.ValidationError)

    subject_label = CONTACT_SUBJECTS.get(subject_key, "Website Contact Form")

    # Jinja's "nl2br" filter isn't loaded by Frappe's environment, so do it in Python.
    from markupsafe import escape, Markup
    message_html = Markup("<br>".join(str(escape(line)) for line in message.split("\n")))

    # Rate limit: 5/hour per IP
    try:
        from lms.lms.security import check_rate_limit

        ip = (frappe.local.request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
              or frappe.local.request_ip
              or "unknown")
        check_rate_limit(
            action="contact_form",
            identifier=ip,
            max_attempts=5,
            window_seconds=3600,
        )
    except ImportError:
        pass  # security module missing — proceed without rate limit

    # Deliver to ops inbox
    body = frappe.render_template(
        "<p><strong>Name:</strong> {{ name }}</p>"
        "<p><strong>Email:</strong> {{ email }}</p>"
        "<p><strong>Subject:</strong> {{ subject_label }}</p>"
        "<p><strong>Message:</strong></p>"
        "<blockquote style='border-left:3px solid #C9A96E;padding-left:12px;color:#1A2F23'>"
        "{{ message_html }}"
        "</blockquote>",
        {
            "name": name,
            "email": email,
            "subject_label": subject_label,
            "message_html": message_html,
        },
    )

    try:
        frappe.sendmail(
            recipients=[CONTACT_RECIPIENT],
            sender=CONTACT_RECIPIENT,
            reply_to=email,
            subject=f"[Delta SPMU] {subject_label} — {name}",
            message=body,
            now=True,
        )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "submit_contact_form failed")
        frappe.throw(_("Unable to deliver your message. Please try again later."))

    return {"success": True}


# ---------------------------------------------------------------------------
# 31. custom_sign_up  (guest)
# ---------------------------------------------------------------------------
# Replacement for frappe.core.doctype.user.user.sign_up that:
#   - accepts (and stores) the password the user typed in the form
#   - sends OUR branded verification email
#   - generates a verification link pointing at the SPA verify page
#     (learn.deltaspmu.com/verify?key=...) instead of the Frappe Desk
# Returns the same [code, message] tuple as Frappe's sign_up so the existing
# frontend doesn't need a contract change beyond the URL.

def _signup_portal_url():
    """Where the verify/reset links in outgoing emails should land.

    Reads from site_config first so we can swap targets during staging
    (e.g. point at delta-student-delta.vercel.app while DNS verification
    is pending) without redeploying. Falls back to the production
    domain when not configured.
    """
    return frappe.conf.get("signup_portal_url") or "https://learn.deltaspmu.com"

@frappe.whitelist(allow_guest=True, methods=["POST"])
def custom_sign_up(email=None, full_name=None, password=None, phone=None, redirect_to=None):
    """Create a disabled user, set their password, and email a verification link.

    Returns:
        [code, message]
          code=0  → email already registered
          code=1  → account created, verification email queued
    """
    import re
    from frappe.utils import validate_email_address, escape_html, cint
    from frappe.utils.password import update_password as set_password
    from lms.lms.email_templates import email_verification

    email = (email or "").strip().lower()
    full_name = (full_name or "").strip()
    password = (password or "").strip()
    phone = (phone or "").strip()

    if not email or not full_name or not password or not phone:
        frappe.throw(_("Email, full name, phone number, and password are required."), frappe.MandatoryError)
    if not validate_email_address(email):
        frappe.throw(_("Please enter a valid email address."), frappe.ValidationError)

    # Abuse protection (Finding 1 — unrestricted batch registration): throttle
    # automated/batch sign-ups per email and per client IP. Limits are read from
    # site_config so they can be relaxed during the INSA audit without a redeploy
    # (mirrors _signup_portal_url above), and default high enough that a user
    # re-sending their own verification email won't lock themselves out. Raises
    # frappe.TooManyRequestsError when exceeded.
    from lms.lms.security import check_rate_limit, _get_client_ip
    email_max = cint(frappe.conf.get("signup_rate_limit_email") or 10)
    ip_max = cint(frappe.conf.get("signup_rate_limit_ip") or 20)
    check_rate_limit("sign_up_email", email, max_attempts=email_max, window_seconds=3600)
    check_rate_limit("sign_up_ip", _get_client_ip(), max_attempts=ip_max, window_seconds=3600)

    # Allow leading +, digits, spaces, dashes, and parens; require at least 7 digits.
    if len(re.sub(r"\D", "", phone)) < 7 or not re.match(r"^\+?[\d\s\-()]+$", phone):
        frappe.throw(_("Please enter a valid phone number."), frappe.ValidationError)

    # Password policy (Finding 2 — weak password policy): length + complexity.
    # Enforced inline because custom_sign_up sets the password via
    # update_password(), which bypasses Frappe's password-policy hook.
    pw_errors = []
    if len(password) < 8:
        pw_errors.append(_("at least 8 characters"))
    if not re.search(r"[a-z]", password):
        pw_errors.append(_("a lowercase letter"))
    if not re.search(r"[A-Z]", password):
        pw_errors.append(_("an uppercase letter"))
    if not re.search(r"\d", password):
        pw_errors.append(_("a number"))
    if not re.search(r"[^A-Za-z0-9]", password):
        pw_errors.append(_("a symbol"))
    if pw_errors:
        frappe.throw(
            _("Password must contain {0}.").format(", ".join(pw_errors)),
            frappe.ValidationError,
        )

    # Already registered?
    if frappe.db.exists("User", email):
        existing_enabled = frappe.db.get_value("User", email, "enabled")
        if existing_enabled:
            return [0, _("Already Registered")]
        # User exists but isn't verified yet — refresh their phone and re-send
        # the verification email.
        frappe.db.set_value("User", email, "mobile_no", phone)
    else:
        # Split full name into first/last for Frappe
        parts = full_name.split(" ", 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ""

        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "mobile_no": phone,
            "enabled": 0,                # disabled until they verify
            "user_type": "Website User",
            "send_welcome_email": 0,     # we send our own branded email
        })
        user.flags.ignore_permissions = True
        user.flags.no_welcome_mail = True
        user.insert(ignore_permissions=True)

        # Set the password they typed in the form
        set_password(email, password)

    # Generate a verification key (uses Frappe's reset_password_key column —
    # repurposed for first-time verification since we treat them the same
    # mechanism: prove control of the email, then activate).
    key = frappe.generate_hash(length=32)
    frappe.db.set_value("User", email, "reset_password_key", key)
    frappe.db.commit()

    verify_url = f"{_signup_portal_url()}/verify?key={key}"

    try:
        frappe.sendmail(
            recipients=[email],
            subject=_("Verify your email — Delta SPMU Academy"),
            message=email_verification(student_name=full_name, verify_url=verify_url),
            now=False,  # queue + send in background so registration returns instantly
            retry=3,
        )
    except Exception:
        # Don't leak SMTP errors to the user — log + still return success
        # so the Register page progresses; they can use "Resend" if it
        # turns out the email never arrived.
        frappe.log_error(frappe.get_traceback(), "custom_sign_up sendmail failed")

    return [1, _("Please check your email for verification.")]


# ---------------------------------------------------------------------------
# 32. custom_verify_email  (guest)
# ---------------------------------------------------------------------------

@frappe.whitelist(allow_guest=True, methods=["GET"])
def custom_verify_email(key=None):
    """Activate a previously-created account using the key emailed to the user.

    On success: enables the user, clears the reset_password_key, sends a
    welcome email, and returns {"verified": True, "email": ...}.
    """
    from lms.lms.email_templates import welcome

    if not key:
        frappe.throw(_("Verification key is required."), frappe.ValidationError)

    key = (key or "").strip()
    email = frappe.db.get_value("User", {"reset_password_key": key}, "name")
    if not email:
        frappe.throw(
            _("This verification link is invalid or has already been used."),
            frappe.ValidationError,
        )

    # Guest-safe activation: a logged-out visitor clicking the verification
    # link has no read permission on the User doctype, so frappe.get_doc(...)
    # would raise PermissionError. Write the columns directly instead —
    # frappe.db.set_value bypasses the doctype permission check.
    frappe.db.set_value("User", email, {"enabled": 1, "reset_password_key": ""})
    frappe.db.commit()
    full_name = frappe.db.get_value("User", email, "full_name") or email

    # Welcome email — fire-and-forget; failure shouldn't block verification.
    try:
        frappe.sendmail(
            recipients=[email],
            subject=_("Welcome to Delta SPMU Academy"),
            message=welcome(student_name=full_name),
            now=True,
            retry=3,
        )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "custom_verify_email welcome failed")

    return {"verified": True, "email": email}


# ---------------------------------------------------------------------------
# 33. custom_reset_password  (guest)
# ---------------------------------------------------------------------------
# Replacement for frappe.core.doctype.user.user.reset_password that:
#   - sends OUR branded password-reset email
#   - generates a link pointing at the SPA reset-password page
#     (learn.deltaspmu.com/reset-password?key=...) instead of Frappe Desk
# Always returns a generic success to avoid leaking which emails are
# registered (enumeration prevention) — matches the frontend's existing
# "we always show success" behavior.

@frappe.whitelist(allow_guest=True, methods=["POST"])
def custom_reset_password(user=None, email=None):
    """Email a password-reset link to the user (if they exist).

    Accepts either `user` or `email` for compatibility with stock Frappe
    callers. Always returns success — does not reveal whether the email
    is registered.
    """
    from lms.lms.email_templates import password_reset

    target = (email or user or "").strip().lower()
    if not target:
        # Don't 400 — still pretend success to avoid distinguishing
        # "valid request with no email" from "valid request with bad email".
        return {"sent": True}

    if not frappe.db.exists("User", target):
        return {"sent": True}

    # Don't send reset links to disabled-but-not-yet-verified accounts —
    # they should re-trigger signup instead. This also blocks reset spam
    # against half-created accounts.
    enabled = frappe.db.get_value("User", target, "enabled")
    if not enabled:
        return {"sent": True}

    # Stock Frappe's update_password() (the endpoint the SPA reset page calls)
    # hashes the key from the link with sha256 and looks up
    # reset_password_key == sha256_hash(key). So we must store the HASH in the
    # DB while emailing the PLAINTEXT key. Storing the plaintext key here (the
    # old behaviour) made every reset link fail with HTTP 410
    # "link has either been used before or is invalid".
    #
    # last_reset_password_key_generated_on must be set too: when
    # reset_password_link_expiry_duration is configured,
    # _get_user_for_update_password adds a timedelta to it and would raise on
    # a NULL value.
    from frappe.utils import now_datetime
    from frappe.utils.data import sha256_hash

    key = frappe.generate_hash(length=32)
    frappe.db.set_value(
        "User",
        target,
        {
            "reset_password_key": sha256_hash(key),
            "last_reset_password_key_generated_on": now_datetime(),
        },
    )
    frappe.db.commit()

    student_name = frappe.db.get_value("User", target, "full_name") or target
    reset_url = f"{_signup_portal_url()}/reset-password?key={key}"

    try:
        frappe.sendmail(
            recipients=[target],
            subject=_("Reset your password — Delta SPMU Academy"),
            message=password_reset(student_name=student_name, reset_url=reset_url),
            now=True,
            retry=3,
        )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "custom_reset_password sendmail failed")

    return {"sent": True}


# ---------------------------------------------------------------------------
# DEBUG: who_am_i  (guest)
# Temporary endpoint to diagnose cross-origin cookie issues. Returns what
# Frappe sees as the current session — cookies received, user resolved,
# roles. Hit from the browser to see what your real session looks like.
# Remove after debugging is complete.
# ---------------------------------------------------------------------------
@frappe.whitelist(allow_guest=True, methods=["GET"])
def who_am_i():
    cookies = {}
    if hasattr(frappe, 'request') and frappe.request:
        cookies = dict(frappe.request.cookies)
    return {
        "session_user": frappe.session.user,
        "session_sid": (frappe.session.sid or "")[:16] + "...",
        "is_authenticated": frappe.session.user != "Guest",
        "roles": frappe.get_roles(frappe.session.user)[:10],
        "cookies_received_names": list(cookies.keys()),
        "has_sid_cookie": "sid" in cookies,
        "sid_cookie_value_prefix": (cookies.get("sid", "")[:16] + "...") if cookies.get("sid") else None,
        "request_host": frappe.request.host if hasattr(frappe, 'request') and frappe.request else None,
        "x_forwarded_for": frappe.request.headers.get("X-Forwarded-For") if hasattr(frappe, 'request') and frappe.request else None,
        "x_forwarded_host": frappe.request.headers.get("X-Forwarded-Host") if hasattr(frappe, 'request') and frappe.request else None,
        "origin": frappe.request.headers.get("Origin") if hasattr(frappe, 'request') and frappe.request else None,
    }


# ---------------------------------------------------------------------------
# admin_manual_enroll  (admin only) — comp enrollment, bypassing payment
# ---------------------------------------------------------------------------

@frappe.whitelist()
def admin_manual_enroll(student=None, course=None, days=365):
    """Manually enrol an EXISTING user in a course, bypassing payment.

    Grants the same access a paid purchase would (a submitted Course Access
    window + an LMS Enrollment), so the student can open the course right away.
    The student must already have an account — we never create one here.

    Args:
        student: the student's email (must match an existing User).
        course: LMS Course name.
        days: access duration in days (default 365 for a manual/comp grant).
    """
    from datetime import timedelta

    actor = frappe.session.user
    if actor == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)
    if "System Manager" not in frappe.get_roles(actor):
        frappe.throw(_("Only administrators can manually enrol students."), frappe.PermissionError)

    email = (student or "").strip().lower()
    if not email or not course:
        frappe.throw(_("Student email and course are required."), frappe.MandatoryError)

    # The student must already have an account (sign-up is not performed here).
    member = email if frappe.db.exists("User", email) else frappe.db.get_value(
        "User", {"email": email}, "name"
    )
    if not member:
        frappe.throw(
            _("No account found for {0}. Ask the student to sign up first, then enrol them.").format(email)
        )

    if not frappe.db.exists("LMS Course", course):
        frappe.throw(_("Course {0} not found.").format(course), frappe.DoesNotExistError)

    try:
        days = int(days)
    except (TypeError, ValueError):
        days = 365
    if days <= 0:
        days = 365

    now = datetime.now()
    access_end = now + timedelta(days=days)

    # Grant (or extend) a Course Access window — submitted so it counts as
    # active, matching the paid flow (payments_api._create_course_access).
    # Key on user+course only (NOT docstatus): Course Access autonames
    # deterministically as CA-<user>-<course>, so an inactive/cancelled prior
    # row would make a docstatus-filtered lookup miss and the insert collide on
    # the primary key. Reviving any existing row guarantees exactly one active
    # window and never leaves a roster entry without access.
    existing = frappe.db.get_value(
        "Course Access", {"user": member, "course": course}, "name"
    )
    if existing:
        frappe.db.set_value(
            "Course Access",
            existing,
            {"access_start": now, "access_end": access_end, "is_active": 1},
        )
    else:
        access_doc = frappe.get_doc({
            "doctype": "Course Access",
            "user": member,
            "course": course,
            "access_start": now,
            "access_end": access_end,
            "is_active": 1,
        })
        access_doc.insert(ignore_permissions=True)
        access_doc.submit()

    # Roster: LMS Enrollment (create if absent).
    if not frappe.db.exists("LMS Enrollment", {"member": member, "course": course}):
        frappe.get_doc({
            "doctype": "LMS Enrollment",
            "member": member,
            "course": course,
            "member_type": "Student",
        }).insert(ignore_permissions=True)

    frappe.db.commit()

    # Telegram push (no-op unless telegram_enabled; paid enrollments get the
    # combined receipt message from _process_successful_payment instead).
    try:
        from lms.lms.telegram_bot import _enqueue
        _enqueue("lms.lms.telegram_bot.notify_enrollment", member=member, course=course)
    except Exception:
        frappe.log_error(frappe.get_traceback(), "telegram_enqueue_failed")

    return {
        "enrolled": True,
        "member": member,
        "member_name": frappe.db.get_value("User", member, "full_name") or member,
        "course": course,
        "access_end": str(access_end),
    }


# ---------------------------------------------------------------------------
# admin_update_enrollment  (admin only) — lifecycle management
# ---------------------------------------------------------------------------

@frappe.whitelist(methods=["POST"])
def admin_update_enrollment(enrollment=None, action=None, access_end=None):
    """Suspend, reactivate, change expiry, or revoke an enrollment.

    ``Course Access`` is the authoritative access gate. Suspension keeps the
    roster and progress intact, while revocation removes the roster row and
    deactivates the access grant. A later paid or manual enrollment can revive
    the existing Course Access row through the normal enrollment flow.
    """
    _require_system_manager("manage enrollments")

    enrollment = _sanitize(enrollment, 200)
    action = cstr(action).strip().lower()
    allowed_actions = {"suspend", "reactivate", "set_expiry", "revoke"}
    if not enrollment or action not in allowed_actions:
        frappe.throw(
            _("A valid enrollment and action are required."),
            frappe.ValidationError,
        )

    row = frappe.db.get_value(
        "LMS Enrollment",
        enrollment,
        ["name", "member", "course", "enrollment_date", "creation"],
        as_dict=True,
    )
    if not row:
        frappe.throw(_("Enrollment not found."), frappe.DoesNotExistError)

    access_name = frappe.db.get_value(
        "Course Access", {"user": row.member, "course": row.course}, "name"
    )
    parsed_access_end = None
    if access_end:
        try:
            parsed_access_end = getdate(access_end)
        except Exception:
            frappe.throw(_("Access expiry must be a valid date."), frappe.ValidationError)
        if parsed_access_end < getdate(today()):
            frappe.throw(
                _("Access expiry cannot be in the past."),
                frappe.ValidationError,
            )

    if action == "set_expiry" and not parsed_access_end:
        frappe.throw(_("Access expiry is required."), frappe.MandatoryError)

    if action == "reactivate" and access_name and not parsed_access_end:
        existing_end = frappe.db.get_value("Course Access", access_name, "access_end")
        if existing_end and getdate(existing_end) < getdate(today()):
            frappe.throw(
                _("Choose a new access expiry before reactivating an expired enrollment."),
                frappe.ValidationError,
            )

    if action == "revoke":
        if access_name:
            frappe.db.set_value("Course Access", access_name, "is_active", 0)
        frappe.delete_doc(
            "LMS Enrollment", enrollment, ignore_permissions=True, force=True
        )
        frappe.db.commit()
        return {
            "enrollment": enrollment,
            "action": action,
            "status": "Revoked",
            "revoked": True,
        }

    values = {}
    if action == "suspend":
        values["is_active"] = 0
    elif action == "reactivate":
        values["is_active"] = 1
        if parsed_access_end:
            values["access_end"] = parsed_access_end
    elif action == "set_expiry":
        values["access_end"] = parsed_access_end

    if access_name:
        frappe.db.set_value("Course Access", access_name, values)
    else:
        # Legacy enrollments have no Course Access row. Create one only when a
        # lifecycle action needs explicit state; otherwise they remain active.
        from datetime import timedelta

        default_end = getdate(today()) + timedelta(days=365)
        access_doc = frappe.get_doc({
            "doctype": "Course Access",
            "user": row.member,
            "course": row.course,
            "access_start": row.enrollment_date or row.creation or getdate(today()),
            "access_end": parsed_access_end or default_end,
            "is_active": values.get("is_active", 1),
        })
        access_doc.insert(ignore_permissions=True)
        access_doc.submit()
        access_name = access_doc.name

    frappe.db.commit()
    updated = frappe.db.get_value(
        "Course Access", access_name, ["is_active", "access_end"], as_dict=True
    )
    status = "Suspended" if not cint(updated.is_active) else "Active"
    return {
        "enrollment": enrollment,
        "action": action,
        "status": status,
        "access_end": str(updated.access_end) if updated.access_end else None,
    }


# ---------------------------------------------------------------------------
# admin_delete_lesson  (admin only) — cascade-delete a lesson + its dependents
# ---------------------------------------------------------------------------

@frappe.whitelist()
def admin_delete_lesson(lesson=None):
    """Delete a Course Lesson, first clearing records that would block deletion.

    Frappe raises LinkExistsError when a lesson has student progress, so a raw
    resource DELETE silently fails for any lesson a student has completed — the
    lesson then keeps showing on the learn page. This removes the dependent
    LMS Course Progress rows (meaningless once the lesson is gone) and clears any
    LMS Enrollment whose current_lesson points at it, then deletes the lesson.
    """
    actor = frappe.session.user
    if actor == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)
    if "System Manager" not in frappe.get_roles(actor):
        frappe.throw(_("Only administrators can delete lessons."), frappe.PermissionError)

    if not lesson:
        frappe.throw(_("lesson is required."), frappe.MandatoryError)
    if not frappe.db.exists("Course Lesson", lesson):
        return {"deleted": False, "reason": "not_found", "lesson": lesson}

    removed_progress = _delete_lesson_cascade(lesson)
    frappe.db.commit()
    return {"deleted": True, "lesson": lesson, "removed_progress": removed_progress}


def _delete_lesson_cascade(lesson):
    """Delete a Course Lesson after clearing records that would block it.

    Returns the number of LMS Course Progress rows removed. No commit —
    callers commit once at the end of their cascade.
    """
    # Remove dependent progress records (these trigger LinkExistsError).
    removed_progress = 0
    for p in frappe.get_all("LMS Course Progress", filters={"lesson": lesson}, pluck="name"):
        frappe.delete_doc("LMS Course Progress", p, ignore_permissions=True, force=True)
        removed_progress += 1

    # Clear any enrollment "continue from" pointers at this lesson.
    for e in frappe.get_all("LMS Enrollment", filters={"current_lesson": lesson}, pluck="name"):
        frappe.db.set_value("LMS Enrollment", e, "current_lesson", None, update_modified=False)

    # Drop any chapter child-table references (only if this install uses them).
    try:
        frappe.db.delete("Lesson Reference", {"lesson": lesson})
    except Exception:
        pass

    # force=1 bypasses any residual link check after known dependents are cleared.
    frappe.delete_doc("Course Lesson", lesson, ignore_permissions=True, force=True)
    return removed_progress


def _require_system_manager(action):
    actor = frappe.session.user
    if actor == "Guest":
        frappe.throw(_("Authentication required."), frappe.AuthenticationError)
    if "System Manager" not in frappe.get_roles(actor):
        frappe.throw(_("Only administrators can {0}.").format(action), frappe.PermissionError)


def _delete_chapter_cascade(chapter):
    """Delete a Course Chapter and all its lessons. No commit."""
    removed_lessons = 0
    for lesson in frappe.get_all("Course Lesson", filters={"chapter": chapter}, pluck="name"):
        _delete_lesson_cascade(lesson)
        removed_lessons += 1
    frappe.delete_doc("Course Chapter", chapter, ignore_permissions=True, force=True)
    return removed_lessons


@frappe.whitelist()
def admin_delete_chapter(chapter=None):
    """Delete a Course Chapter and all lessons inside it (admin only).

    A raw resource DELETE fails with LinkExistsError while Course Lesson rows
    still link to the chapter; this cascades through them first.
    """
    _require_system_manager("delete chapters")

    if not chapter:
        frappe.throw(_("chapter is required."), frappe.MandatoryError)
    if not frappe.db.exists("Course Chapter", chapter):
        return {"deleted": False, "reason": "not_found", "chapter": chapter}

    course = frappe.db.get_value("Course Chapter", chapter, "course")
    removed_lessons = _delete_chapter_cascade(chapter)
    reindexed = reindex_course_chapters(course) if course else []
    frappe.db.commit()
    return {
        "deleted": True,
        "chapter": chapter,
        "removed_lessons": removed_lessons,
        "reindexed_chapters": len(reindexed),
    }


@frappe.whitelist()
def admin_delete_course(course=None):
    """Hard-delete an LMS Course and everything inside it (admin only).

    Cascades through chapters and lessons, then removes the course's own
    student data (LMS Course Progress, LMS Enrollment) and reviews, which
    would otherwise raise LinkExistsError. Anything else still linking
    (e.g. payment records) fails loudly with Frappe's message — deliberate.
    The soft-archive path (`delete_course`) is unaffected.
    """
    _require_system_manager("delete courses")

    if not course:
        frappe.throw(_("course is required."), frappe.MandatoryError)
    if not frappe.db.exists("LMS Course", course):
        return {"deleted": False, "reason": "not_found", "course": course}

    removed_chapters = 0
    removed_lessons = 0
    for chapter in frappe.get_all("Course Chapter", filters={"course": course}, pluck="name"):
        removed_lessons += _delete_chapter_cascade(chapter)
        removed_chapters += 1

    for doctype in ("LMS Course Progress", "LMS Enrollment", "LMS Course Review"):
        for name in frappe.get_all(doctype, filters={"course": course}, pluck="name"):
            frappe.delete_doc(doctype, name, ignore_permissions=True, force=True)

    frappe.delete_doc("LMS Course", course, ignore_permissions=True, force=True)
    frappe.db.commit()
    return {
        "deleted": True,
        "course": course,
        "removed_chapters": removed_chapters,
        "removed_lessons": removed_lessons,
    }


# ---------------------------------------------------------------------------
# 34. admin_get_enrollments  (admin only)
# ---------------------------------------------------------------------------
# Joins LMS Enrollment with LMS Course to return course_title alongside the
# enrollment row, plus formats progress as a percentage and provides a
# derived status (Active / Completed / Expired / Suspended) since LMS
# Enrollment has no native status column on this fork.
#
# Used by admin Dashboard (recent enrollments widget) and Enrollments page.

@frappe.whitelist()
def admin_get_enrollments(limit=50, offset=0, search=None, course=None):
    """Return enrollment rows enriched with course_title + derived status."""
    user = frappe.session.user
    if "System Manager" not in frappe.get_roles(user):
        frappe.throw(_("Only administrators can list enrollments."), frappe.PermissionError)

    try:
        limit = int(limit)
        offset = int(offset)
    except (TypeError, ValueError):
        limit, offset = 50, 0

    where = ["1=1"]
    params = {}

    if course:
        where.append("e.course = %(course)s")
        params["course"] = _sanitize(course, 200)

    if search:
        search = f"%{_sanitize(search, 200)}%"
        where.append("(e.member_name LIKE %(search)s OR e.member LIKE %(search)s OR c.title LIKE %(search)s)")
        params["search"] = search

    params["limit"] = limit
    params["offset"] = offset

    where_clause = " AND ".join(where)

    rows = frappe.db.sql(
        f"""
        SELECT
            e.name,
            e.member,
            e.member_name,
            e.course,
            c.title AS course_title,
            e.progress,
            e.current_lesson,
            e.enrollment_date,
            e.creation,
            ca.access_end,
            ca.is_active
        FROM `tabLMS Enrollment` e
        LEFT JOIN `tabLMS Course` c ON c.name = e.course
        LEFT JOIN `tabCourse Access` ca ON ca.user = e.member AND ca.course = e.course
        WHERE {where_clause}
        ORDER BY e.creation DESC
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        params,
        as_dict=True,
    )

    # Derive a friendly status string the frontend can render directly
    from datetime import date
    today = date.today()
    for r in rows:
        progress = float(r.get("progress") or 0)
        access_end = r.get("access_end")
        is_active = r.get("is_active")
        if access_end and access_end < today:
            r["status"] = "Expired"
        elif is_active == 0:
            r["status"] = "Suspended"
        elif progress >= 100:
            r["status"] = "Completed"
        else:
            r["status"] = "Active"
        # Stringify dates for JSON
        for fld in ("enrollment_date", "creation", "access_end"):
            if r.get(fld):
                r[fld] = str(r[fld])

    # Total count for pagination
    total_row = frappe.db.sql(
        f"""
        SELECT COUNT(*) AS total
        FROM `tabLMS Enrollment` e
        LEFT JOIN `tabLMS Course` c ON c.name = e.course
        WHERE {where_clause}
        """,
        {k: v for k, v in params.items() if k not in ("limit", "offset")},
        as_dict=True,
    )

    return {
        "data": rows,
        "total": int(total_row[0].total) if total_row else len(rows),
        "limit": limit,
        "offset": offset,
    }


# ---------------------------------------------------------------------------
# 35. admin_get_dashboard_summary  (admin only)
# ---------------------------------------------------------------------------
# Single-shot dashboard stats — replaces N+1 client-side aggregation.
# Returns counts + most-recent rows for users / courses / enrollments / payments.

@frappe.whitelist()
def admin_get_dashboard_summary():
    """Return one consolidated dashboard payload."""
    user = frappe.session.user
    if "System Manager" not in frappe.get_roles(user):
        frappe.throw(_("Only administrators can view the dashboard."), frappe.PermissionError)

    # Counts
    users_total = frappe.db.count("User", {"enabled": 1, "user_type": "Website User"})
    courses_total = frappe.db.count("LMS Course", {"published": 1})
    enrollments_total = frappe.db.count("LMS Enrollment")

    # Revenue (this month + lifetime)
    revenue_lifetime = frappe.db.sql(
        """SELECT COALESCE(SUM(final_amount), 0) AS t
           FROM `tabPayment Transaction`
           WHERE status = 'Completed' AND currency = 'ETB'""",
        as_dict=True,
    )[0].t

    revenue_month = frappe.db.sql(
        """SELECT COALESCE(SUM(final_amount), 0) AS t
           FROM `tabPayment Transaction`
           WHERE status = 'Completed' AND currency = 'ETB'
             AND completed_at >= DATE_FORMAT(NOW(), '%%Y-%%m-01')""",
        as_dict=True,
    )[0].t

    # Recent enrollments (joined with course title)
    recent_enrollments = frappe.db.sql(
        """SELECT e.name, e.member, e.member_name, e.course, c.title AS course_title,
                  e.progress, e.creation
           FROM `tabLMS Enrollment` e
           LEFT JOIN `tabLMS Course` c ON c.name = e.course
           ORDER BY e.creation DESC
           LIMIT 5""",
        as_dict=True,
    )
    for r in recent_enrollments:
        r["creation"] = str(r["creation"]) if r.get("creation") else None

    # Recent payments
    recent_payments = frappe.db.get_all(
        "Payment Transaction",
        fields=["name", "user", "course", "course_title", "final_amount", "currency",
                "payment_method", "status", "creation"],
        order_by="creation desc",
        page_length=5,
    )
    for p in recent_payments:
        if p.get("creation"):
            p["creation"] = str(p["creation"])

    return {
        "counts": {
            "users": users_total,
            "courses": courses_total,
            "enrollments": enrollments_total,
        },
        "revenue": {
            "lifetime_etb": float(revenue_lifetime or 0),
            "this_month_etb": float(revenue_month or 0),
        },
        "recent_enrollments": recent_enrollments,
        "recent_payments": recent_payments,
    }


# --- Restored stock LMS hook target ---
# frappe/lms `main` hooks.py wires has_permission -> lms.lms.api.check_app_permission.
# Our fork api.py predates it; this self-contained version restores the hook.
@frappe.whitelist()
def check_app_permission():
    """Check if the current user may access the LMS app (has_permission hook)."""
    if frappe.session.user == "Administrator":
        return True
    roles = set(frappe.get_roles())
    return bool(roles & {"LMS Student", "Course Creator", "Moderator",
                         "Batch Evaluator", "LMS Admin", "System Manager"})


# ---------------------------------------------------------------------------
# Restored from stock frappe/lms: imported by lms/install.py (after_install)
# and patches/v2_0/give_discussions_permissions.py. The Delta overlay had
# dropped it, which broke fresh installs of the app (prod was installed
# before the overlay existed, so it never noticed).
# ---------------------------------------------------------------------------
def give_discussions_permission():
	doctypes = ["Discussion Topic", "Discussion Reply"]
	roles = ["LMS Student", "Course Creator", "Moderator", "Batch Evaluator"]
	for doctype in doctypes:
		for role in roles:
			if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role}):
				frappe.get_doc(
					{
						"doctype": "Custom DocPerm",
						"parent": doctype,
						"role": role,
						"read": 1,
						"write": 1,
						"create": 1,
						"delete": 1,
						"if_owner": 0 if role == "Moderator" else 1,
					}
				).save()
