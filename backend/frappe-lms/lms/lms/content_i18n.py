"""
Amharic course-content translations for Delta SPMU Academy.

Every translatable English content field gets a sibling ``<field>_am`` custom
field. The English field stays the source of truth (grading, search, links,
certificates); the ``_am`` sibling is optional and read endpoints simply return
both so the portals can pick per the student's language of instruction.

Schema
------
Run (idempotent; wired into scripts/deploy-backend.sh)::

    bench --site <site> execute lms.lms.content_i18n.setup_content_translation_fields

Bulk translation workflow
-------------------------
Staging/dev content is periodically replaced by a prod dump
(scripts/sync-prod-courses.sh), so translations are kept in the repo as a JSON
file and imported per environment::

    bench --site <site> execute lms.lms.content_i18n.export_content \\
        --kwargs '{"path": "/tmp/content-export.json"}'
    bench --site <site> execute lms.lms.content_i18n.import_translations \\
        --kwargs '{"path": "/tmp/am.json"}'

Import only fills empty ``_am`` fields unless ``overwrite=1`` and skips any
entry whose English source changed since it was translated (hash mismatch).
"""

import hashlib
import json

import frappe


# DocType -> list of (amharic_field, english_source_field)
TRANSLATABLE = {
    "LMS Category": [("category_am", "category")],
    "LMS Course": [
        ("title_am", "title"),
        ("short_introduction_am", "short_introduction"),
        ("description_am", "description"),
        ("learning_outcomes_am", "learning_outcomes"),
    ],
    "Course Chapter": [("title_am", "title")],
    "Course Lesson": [("title_am", "title"), ("content_am", "content")],
    "LMS Quiz": [("title_am", "title")],
    "LMS Question": [("question_am", "question")]
    + [(f"option_{i}_am", f"option_{i}") for i in range(1, 5)],
}


def setup_content_translation_fields():
    """Create the optional ``*_am`` custom fields (idempotent)."""
    from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

    def am(fieldname, label, fieldtype, insert_after):
        return {
            "fieldname": fieldname,
            "label": label,
            "fieldtype": fieldtype,
            "insert_after": insert_after,
            "translatable": 0,
        }

    create_custom_fields({
        "LMS Category": [am("category_am", "Category (Amharic)", "Data", "category")],
        "LMS Course": [
            am("title_am", "Title (Amharic)", "Data", "title"),
            am("short_introduction_am", "Short Introduction (Amharic)", "Small Text", "short_introduction"),
            am("description_am", "Description (Amharic)", "Text Editor", "description"),
            am("learning_outcomes_am", "Learning Outcomes (Amharic)", "Long Text", "description_am"),
        ],
        "Course Chapter": [am("title_am", "Title (Amharic)", "Data", "title")],
        "Course Lesson": [
            am("title_am", "Title (Amharic)", "Data", "title"),
            am("content_am", "Content (Amharic)", "Long Text", "content"),
        ],
        "LMS Quiz": [am("title_am", "Title (Amharic)", "Data", "title")],
        "LMS Question": [am("question_am", "Question (Amharic)", "Long Text", "question")]
        + [
            am(f"option_{i}_am", f"Option {i} (Amharic)", "Small Text", f"option_{i}")
            for i in range(1, 5)
        ],
    }, ignore_validate=True)
    frappe.db.commit()
    print("Amharic content fields ready.")


def am_fields(doctype, only=None):
    """Return the ``_am`` columns of *doctype* that exist on this site.

    Read endpoints call this so they keep working on a site where
    ``setup_content_translation_fields`` has not run yet.
    """
    wanted = [am for am, _src in TRANSLATABLE.get(doctype, [])]
    if only is not None:
        wanted = [f for f in wanted if f in only]
    try:
        return [f for f in wanted if frappe.db.has_column(doctype, f)]
    except Exception:
        return []


def fill_am(rows, doctype, key="name", only=None):
    """Attach ``_am`` values to already-fetched dict *rows* in one query.

    Used where an endpoint builds rows from a fixed field list we don't want
    to disturb. Missing columns/values become ``None``.
    """
    fields = am_fields(doctype, only)
    rows = [r for r in rows if r]
    if not rows:
        return rows
    if not fields:
        for r in rows:
            for f in [am for am, _s in TRANSLATABLE.get(doctype, []) if only is None or am in only]:
                r.setdefault(f, None)
        return rows
    names = list({r.get(key) for r in rows if r.get(key)})
    values = {}
    if names:
        for v in frappe.get_all(
            doctype,
            filters={"name": ["in", names]},
            fields=["name"] + fields,
            limit_page_length=0,
        ):
            values[v["name"]] = v
    for r in rows:
        src = values.get(r.get(key), {})
        for f in fields:
            r[f] = src.get(f)
    return rows


def attach_category_am(rows, key="category"):
    """Add ``category_am`` (the category's Amharic label) to course *rows*."""
    rows = [r for r in rows if r]
    labels = {}
    if am_fields("LMS Category"):
        cats = list({r.get(key) for r in rows if r.get(key)})
        if cats:
            labels = {
                c["name"]: c.get("category_am")
                for c in frappe.get_all(
                    "LMS Category",
                    filters={"name": ["in", cats]},
                    fields=["name", "category_am"],
                    limit_page_length=0,
                )
            }
    for r in rows:
        r["category_am"] = labels.get(r.get(key))
    return rows


# ---------------------------------------------------------------------------
# Bulk export / import
# ---------------------------------------------------------------------------

def _hash(text):
    return hashlib.sha1((text or "").strip().encode("utf-8")).hexdigest()[:16]


def _source_value(doctype, row, src_field):
    value = row.get(src_field)
    # Lessons seeded by script keep their HTML in ``body``; the API falls back
    # to it when ``content`` is empty, so translate what students actually see.
    if doctype == "Course Lesson" and src_field == "content" and not (value or "").strip():
        value = row.get("body")
    return value


def _rows_for(doctype):
    src_fields = [s for _am, s in TRANSLATABLE[doctype]]
    fields = ["name"] + [f for f in src_fields if frappe.db.has_column(doctype, f)]
    fields += am_fields(doctype)
    if doctype == "Course Lesson" and frappe.db.has_column(doctype, "body"):
        fields.append("body")
    if doctype in ("Course Chapter", "Course Lesson", "LMS Quiz") and frappe.db.has_column(doctype, "course"):
        fields.append("course")
    return frappe.get_all(doctype, fields=fields, order_by="creation asc", limit_page_length=0)


def export_content(path="/tmp/deltaspmu-content-export.json"):
    """Write every translatable English field (+ current Amharic) to *path*."""
    question_course = {}
    for row in frappe.get_all(
        "LMS Quiz Question",
        filters={"parenttype": "LMS Quiz"},
        fields=["parent", "question"],
        limit_page_length=0,
    ):
        question_course[row["question"]] = frappe.db.get_value("LMS Quiz", row["parent"], "course")

    entries = []
    for doctype, pairs in TRANSLATABLE.items():
        for row in _rows_for(doctype):
            course = row.get("course")
            if doctype == "LMS Course":
                course = row["name"]
            elif doctype == "LMS Question":
                course = question_course.get(row["name"])
            for am, src in pairs:
                source = _source_value(doctype, row, src)
                if not (source or "").strip():
                    continue
                entries.append({
                    "doctype": doctype,
                    "name": row["name"],
                    "course": course,
                    "field": am,
                    "source_field": src,
                    "source_hash": _hash(source),
                    "source": source,
                    "translation": row.get(am) or "",
                })

    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"version": 1, "lang": "am", "entries": entries}, fh, ensure_ascii=False, indent=1)
    print(f"Exported {len(entries)} translatable fields to {path}")
    return len(entries)


def import_translations(path, overwrite=0, dry_run=0):
    """Apply ``_am`` values from a JSON file produced from ``export_content``."""
    overwrite = int(overwrite or 0)
    dry_run = int(dry_run or 0)
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)

    stats = {"applied": 0, "kept_existing": 0, "stale": 0, "missing_doc": 0,
             "missing_field": 0, "empty": 0}
    stale = []
    columns = {dt: set(am_fields(dt)) for dt in TRANSLATABLE}

    for e in data.get("entries", []):
        doctype, name, field = e.get("doctype"), e.get("name"), e.get("field")
        translation = (e.get("translation") or "").strip()
        if not translation:
            stats["empty"] += 1
            continue
        if field not in columns.get(doctype, ()):
            stats["missing_field"] += 1
            continue
        src_field = e.get("source_field")
        read = [src_field, field]
        if doctype == "Course Lesson" and src_field == "content":
            read.append("body")
        row = frappe.db.get_value(doctype, name, read, as_dict=True)
        if not row:
            stats["missing_doc"] += 1
            continue
        if e.get("source_hash") and _hash(_source_value(doctype, row, src_field)) != e["source_hash"]:
            stats["stale"] += 1
            stale.append(f"{doctype}/{name}.{field}")
            continue
        if (row.get(field) or "").strip() and not overwrite:
            stats["kept_existing"] += 1
            continue
        if not dry_run:
            frappe.db.set_value(doctype, name, field, translation, update_modified=False)
        stats["applied"] += 1

    if not dry_run:
        frappe.db.commit()
        frappe.clear_cache()
    print(("DRY RUN " if dry_run else "") + json.dumps(stats))
    for s in stale[:50]:
        print("  stale:", s)
    return stats
