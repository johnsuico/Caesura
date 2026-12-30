"""CSV import & export services (SPEC.md section 5.8, Phase 1B Slice 7).

Model-less helpers (cf. D24 / D26): parsing and validation are pure
functions of the uploaded CSV text, so ``preview`` never writes to the
database, while ``commit_*`` re-validates server-side and upserts only the
valid rows inside one transaction. Export builds CSV text from the live
querysets, using the same derived values the API already returns
(``EquipmentItem.current_status``, ``StudentFee.total_paid()/balance/
fee_status``, ``SchoolYear.label``) so an export never stores anything.
"""

import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone

from apps.events.models import AttendanceRecord
from apps.fees.models import StudentFee
from apps.fees.views import annotate_paid
from apps.inventory.models import Condition, EquipmentItem
from apps.music.models import MusicPart, MusicSelection
from apps.students.models import Student

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
PREVIEW_ROW_LIMIT = 50

IMPORT_KINDS = ("students", "inventory", "music")
EXPORT_KINDS = ("students", "inventory", "music", "attendance", "fees")


class ImportExportError(Exception):
    """Input error the views translate into a 400/413 response."""

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------------------
# Field definitions, aliases, and templates
# ---------------------------------------------------------------------------


def _field(name, required, aliases, example):
    return {"name": name, "required": required, "aliases": aliases, "example": example}


STUDENT_FIELDS = [
    _field("first_name", True, ["first name", "firstname", "student first name", "given name", "first"], "Jordan"),
    _field("last_name", True, ["last name", "lastname", "student last name", "family name", "surname", "last"], "Rivera"),
    _field("grade", True, ["grade", "gr", "class", "grade level"], "11"),
    _field("instrument", True, ["instrument", "primary instrument", "main instrument"], "Flute"),
    _field("section", True, ["section", "section name", "ensemble section"], "Woodwinds"),
    _field("email", False, ["email", "email address", "student email"], "jordan.rivera@example.edu"),
    _field("phone", False, ["phone", "phone number", "student phone", "contact phone"], "555-0101"),
    _field("date_of_birth", False, ["date of birth", "dob", "birthdate", "birth date"], "2009-04-17"),
    _field("address", False, ["address", "home address", "street address", "mailing address"], "12 Elm St"),
    _field("emergency_contact_name", False, ["emergency contact name", "emergency contact", "emergency name", "ec name"], "Alex Rivera"),
    _field("emergency_contact_phone", False, ["emergency contact phone", "emergency phone", "emergency number", "ec phone"], "555-0102"),
    _field("notes", False, ["notes", "note", "comments", "remarks"], ""),
    _field("is_active", False, ["is active", "active"], "true"),
]

INVENTORY_FIELDS = [
    _field("name", True, ["name", "item name", "equipment name", "item"], "Bach 37 Trumpet"),
    _field("category", True, ["category", "item category", "classification"], "instrument"),
    _field("item_type", False, ["item type", "type", "subtype"], "Trumpet"),
    _field("serial_number", False, ["serial number", "serial", "serial no", "serialnumber", "sn"], "TR-0042"),
    _field("condition", False, ["condition", "item condition", "state"], "good"),
    _field("storage_location", False, ["storage location", "location", "storage", "where stored"], "Band Room, Cabinet 3"),
    _field("value", False, ["value", "amount", "worth", "price", "cost"], "1250.00"),
    _field("notes", False, ["notes", "note", "comments", "remarks"], ""),
    _field("is_active", False, ["is active", "active"], "true"),
]

MUSIC_FIELDS = [
    _field("title", True, ["title", "selection", "piece", "work", "selection title"], "Crimson Tide"),
    _field("composer", False, ["composer", "composer/arranger", "written by", "by"], "Martha Shaw"),
    _field("arranger", False, ["arranger", "arranged by"], "Local Arranger"),
    _field("grade_level", False, ["grade level", "grade", "grading", "difficulty"], "4.0"),
    _field("duration_seconds", False, ["duration", "duration seconds", "length", "time"], "6:12"),
    _field("publisher", False, ["publisher", "publishing company", "published by"], "C. Alan Hansen"),
    _field("storage_location", False, ["storage location", "storage", "file location"], "Shelf A-3"),
    _field("notes", False, ["notes", "note", "comments"], ""),
    _field("instrument", False, ["instrument", "part", "part instrument", "section instrument"], "Flute"),
    _field("copies", False, ["copies", "number of copies", "count", "quantity", "qty"], "22"),
    _field("part_location", False, ["part location", "part storage", "part file location"], "Box 2"),
    _field("part_notes", False, ["part notes", "part note"], ""),
]

FIELDS_BY_KIND = {
    "students": STUDENT_FIELDS,
    "inventory": INVENTORY_FIELDS,
    "music": MUSIC_FIELDS,
}

STUDENT_SAMPLE_CSV = (
    "First Name,Last Name,Grade,Instrument,Section,Email,Phone,Date of Birth,Address,"
    "Emergency Contact Name,Emergency Contact Phone,Notes,Is Active\n"
    "Jordan,Rivera,11,Flute,Woodwinds,jordan.rivera@example.edu,555-0101,2009-04-17,"
    "12 Elm St,Alex Rivera,555-0102,,true\n"
    "Maya,Rivera,9,Trumpet,Brass,,,,,,,\n"
)

INVENTORY_SAMPLE_CSV = (
    "Name,Category,Item Type,Serial Number,Condition,Storage Location,Value,Notes,Is Active\n"
    "Bach 37 Trumpet,instrument,Trumpet,TR-0042,good,\"Band Room, Cabinet 3\",1250.00,,true\n"
    "Shako,uniform,,,fair,Uniform Room,,,true\n"
)

MUSIC_SAMPLE_CSV = (
    "Title,Composer,Grade Level,Duration,Publisher,Storage Location,Instrument,Copies,Part Location\n"
    "Crimson Tide,Martha Shaw,4.0,6:12,C. Alan Hansen,Shelf A-3,Flute,22,Box 2\n"
    "Crimson Tide,Martha Shaw,4.0,6:12,C. Alan Hansen,Shelf A-3,Trumpet,18,Box 2\n"
    "Riverbend Fanfare,Local Band,2.5,180,,,,\n"
)

SAMPLE_CSV_BY_KIND = {
    "students": STUDENT_SAMPLE_CSV,
    "inventory": INVENTORY_SAMPLE_CSV,
    "music": MUSIC_SAMPLE_CSV,
}


def templates_for(kind):
    """Field metadata + sample CSV for one import kind (views.TemplateView)."""
    if kind not in IMPORT_KINDS:
        raise ImportExportError(f"Unknown kind '{kind}'. Valid kinds: {', '.join(IMPORT_KINDS)}.")
    return {
        "kind": kind,
        "fields": FIELDS_BY_KIND[kind],
        "sample_csv": SAMPLE_CSV_BY_KIND[kind],
    }


# ---------------------------------------------------------------------------
# Header auto-detection
# ---------------------------------------------------------------------------


def normalize_header(text):
    """Strip BOM/whitespace, lowercase, remove every non-alphanumeric char.

    ``"First Name"`` -> ``firstname``, ``"Serial No."`` -> ``serialno``.
    """
    return re.sub(r"[^a-z0-9]", "", (text or "").lstrip("\ufeff").strip().lower())


def _alias_map(kind):
    """normalized alias -> canonical field name, for one kind."""
    mapping = {}
    for field in FIELDS_BY_KIND[kind]:
        for alias in [field["name"], *field["aliases"]]:
            mapping[normalize_header(alias)] = field["name"]
    return mapping


def decode_upload(data):
    """Decode raw upload bytes: strip a UTF-8 BOM, prefer UTF-8, fall back to latin-1."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def parse_csv(data, kind):
    """Parse an uploaded CSV into ``(rows, column_labels)``.

    ``rows`` is a list of ``(row_number, {canonical_field: raw_value})``
    dicts; row numbers are 1-based with the header as row 1, so the first
    data row is row 2. Unrecognized columns are ignored; a duplicate
    normalized header or a file without a usable header row raises
    ``ImportExportError`` (400).
    """
    if kind not in IMPORT_KINDS:
        raise ImportExportError(f"Unknown kind '{kind}'. Valid kinds: {', '.join(IMPORT_KINDS)}.")
    text = decode_upload(data)
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader)
    except StopIteration:
        raise ImportExportError("The uploaded file is empty.") from None
    if not any((cell or "").strip() for cell in header):
        raise ImportExportError("The uploaded file has no header row.")

    alias_map = _alias_map(kind)
    columns = []  # (row label, canonical field name or None)
    seen = set()
    for cell in header:
        normalized = normalize_header(cell)
        if not normalized:
            columns.append(((cell or "").strip() or "(blank)", None))
            continue
        canonical = alias_map.get(normalized)
        if canonical is None:
            # Unrecognized columns are ignored (Charms/CutTime extras).
            columns.append(((cell or "").strip(), None))
            continue
        if canonical in seen:
            raise ImportExportError(
                f"Duplicate column '{cell.strip()}' maps to '{canonical}' twice; "
                "each field may appear only once."
            )
        seen.add(canonical)
        columns.append(((cell or "").strip(), canonical))

    rows = []
    for index, raw_row in enumerate(reader):
        row_number = index + 2  # header is row 1
        if not any((cell or "").strip() for cell in raw_row):
            continue  # skip blank lines entirely
        row = {}
        for position, (_, canonical) in enumerate(columns):
            if canonical is None:
                continue
            value = raw_row[position] if position < len(raw_row) else ""
            row[canonical] = (value or "").strip()
        rows.append((row_number, row))
    return rows, [label for label, _ in columns]


# ---------------------------------------------------------------------------
# Value parsing helpers (each raises ValueError with a user-facing message)
# ---------------------------------------------------------------------------


def parse_grade(value):
    """Accept '9', '9th', 'Grade 9', ' gr. 11 ' -> int in {9..12}."""
    match = re.search(r"\d+", value or "")
    if not match:
        raise ValueError("must be a grade number between 9 and 12")
    grade = int(match.group())
    if grade not in (9, 10, 11, 12):
        raise ValueError(f"'{value}' is not a valid grade; expected 9, 10, 11, or 12")
    return grade


def parse_choice(value, choices):
    """Case-insensitive match against ``choices``; returns the canonical value."""
    needle = (value or "").strip().lower()
    for choice in choices:
        if needle == choice.lower():
            return choice
    raise ValueError(f"'{value}' is not a valid choice; expected one of: {', '.join(choices)}")


def parse_category(value):
    """Inventory category: 'pit equipment' / 'pit_equipment' / 'pit' all mean pit_equipment."""
    normalized = re.sub(r"[\s-]+", "_", (value or "").strip().lower())
    if normalized == "pit":
        normalized = "pit_equipment"
    return parse_choice(normalized, [choice for choice, _ in EquipmentItem.Category.choices])


def parse_date(value):
    """Accept YYYY-MM-DD, MM/DD/YYYY, or M/D/YYYY."""
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime((value or "").strip(), fmt).date()
        except ValueError:
            continue
    raise ValueError(f"'{value}' is not a valid date; use YYYY-MM-DD or MM/DD/YYYY")


def parse_bool(value, default=True):
    normalized = (value or "").strip().lower()
    if normalized == "":
        return default
    if normalized in ("true", "1", "yes"):
        return True
    if normalized in ("false", "0", "no"):
        return False
    raise ValueError(f"'{value}' is not a valid true/false value; use true/false, 1/0, or yes/no")


def parse_decimal(value, minimum=Decimal("0")):
    try:
        parsed = Decimal((value or "").strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f"'{value}' is not a valid number") from None
    if parsed < minimum:
        raise ValueError(f"'{value}' must be at least {minimum}")
    return parsed


def parse_int(value, minimum=1):
    text = (value or "").strip()
    try:
        parsed = int(text)
    except ValueError:
        raise ValueError(f"'{value}' is not a whole number") from None
    if parsed < minimum:
        raise ValueError(f"'{value}' must be at least {minimum}")
    return parsed


def parse_duration(value):
    """Plain numbers are seconds ('240'); mm:ss ('4:00') is minutes:seconds."""
    text = (value or "").strip()
    if re.fullmatch(r"\d+", text):
        return int(text)
    match = re.fullmatch(r"(\d+):([0-5]\d)", text)
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))
    raise ValueError(f"'{value}' is not a valid duration; use seconds ('240') or mm:ss ('4:00')")


def parse_email(value):
    try:
        validate_email(value)
    except ValidationError:
        raise ValueError(f"'{value}' is not a valid email address") from None
    return value


# ---------------------------------------------------------------------------
# Per-row validation (collects ALL errors for a row)
# ---------------------------------------------------------------------------


def _error(row_number, field, message, value):
    return {"row": row_number, "field": field, "message": message, "value": value}


def validate_students_row(row_number, row):
    errors = []
    cleaned = {}

    for name in ("first_name", "last_name"):
        value = row.get(name, "")
        if not value:
            errors.append(_error(row_number, name, "is required", value))
        else:
            cleaned[name] = value

    raw_grade = row.get("grade", "")
    if not raw_grade:
        errors.append(_error(row_number, "grade", "is required", raw_grade))
    else:
        try:
            cleaned["grade"] = parse_grade(raw_grade)
        except ValueError as exc:
            errors.append(_error(row_number, "grade", str(exc), raw_grade))

    for name, choices in (
        ("instrument", [value for value, _ in Student.INSTRUMENT_CHOICES]),
        ("section", [value for value, _ in Student.SECTION_CHOICES]),
    ):
        value = row.get(name, "")
        if not value:
            errors.append(_error(row_number, name, "is required", value))
        else:
            try:
                cleaned[name] = parse_choice(value, choices)
            except ValueError as exc:
                errors.append(_error(row_number, name, str(exc), value))

    email = row.get("email", "")
    if email:
        try:
            parse_email(email)
            cleaned["email"] = email
        except ValueError as exc:
            errors.append(_error(row_number, "email", str(exc), email))
    else:
        cleaned["email"] = ""

    for name in ("phone", "address", "emergency_contact_name", "emergency_contact_phone", "notes"):
        cleaned[name] = row.get(name, "")

    dob = row.get("date_of_birth", "")
    if dob:
        try:
            cleaned["date_of_birth"] = parse_date(dob)
        except ValueError as exc:
            errors.append(_error(row_number, "date_of_birth", str(exc), dob))
    else:
        cleaned["date_of_birth"] = None

    try:
        cleaned["is_active"] = parse_bool(row.get("is_active", ""), default=True)
    except ValueError as exc:
        errors.append(_error(row_number, "is_active", str(exc), row.get("is_active", "")))

    return cleaned, errors


def validate_inventory_row(row_number, row):
    errors = []
    cleaned = {}

    name = row.get("name", "")
    if not name:
        errors.append(_error(row_number, "name", "is required", name))
    else:
        cleaned["name"] = name

    category = row.get("category", "")
    if not category:
        errors.append(_error(row_number, "category", "is required", category))
    else:
        try:
            cleaned["category"] = parse_category(category)
        except ValueError as exc:
            errors.append(_error(row_number, "category", str(exc), category))

    for name_key in ("item_type", "serial_number", "storage_location", "notes"):
        cleaned[name_key] = row.get(name_key, "")

    condition = row.get("condition", "")
    if condition:
        try:
            cleaned["condition"] = parse_choice(
                condition, [choice for choice, _ in Condition.choices]
            )
        except ValueError as exc:
            errors.append(_error(row_number, "condition", str(exc), condition))
    else:
        cleaned["condition"] = Condition.GOOD

    value = row.get("value", "")
    if value:
        try:
            cleaned["value"] = parse_decimal(value)
        except ValueError as exc:
            errors.append(_error(row_number, "value", str(exc), value))
    else:
        cleaned["value"] = None

    try:
        cleaned["is_active"] = parse_bool(row.get("is_active", ""), default=True)
    except ValueError as exc:
        errors.append(_error(row_number, "is_active", str(exc), row.get("is_active", "")))

    return cleaned, errors


def validate_music_row(row_number, row):
    errors = []
    cleaned = {}

    title = row.get("title", "")
    if not title:
        errors.append(_error(row_number, "title", "is required", title))
    else:
        cleaned["title"] = title

    for name_key in ("composer", "arranger", "publisher", "storage_location", "notes"):
        cleaned[name_key] = row.get(name_key, "")

    grade_level = row.get("grade_level", "")
    if grade_level:
        try:
            cleaned["grade_level"] = parse_decimal(grade_level)
        except ValueError as exc:
            errors.append(_error(row_number, "grade_level", str(exc), grade_level))
    else:
        cleaned["grade_level"] = None

    duration = row.get("duration_seconds", "")
    if duration:
        try:
            cleaned["duration_seconds"] = parse_duration(duration)
        except ValueError as exc:
            errors.append(_error(row_number, "duration_seconds", str(exc), duration))
    else:
        cleaned["duration_seconds"] = None

    instrument = row.get("instrument", "")
    cleaned["instrument"] = instrument
    if instrument:
        # Part row: title + composer identify the selection, instrument the part.
        copies = row.get("copies", "")
        if copies:
            try:
                cleaned["copies"] = parse_int(copies, minimum=1)
            except ValueError as exc:
                errors.append(_error(row_number, "copies", str(exc), copies))
        else:
            cleaned["copies"] = 1
        cleaned["part_location"] = row.get("part_location", "")
        cleaned["part_notes"] = row.get("part_notes", "")
    else:
        cleaned["copies"] = None
        cleaned["part_location"] = ""
        cleaned["part_notes"] = ""

    return cleaned, errors


VALIDATORS = {
    "students": validate_students_row,
    "inventory": validate_inventory_row,
    "music": validate_music_row,
}


def preview_csv(data, kind):
    """Pure validation pass: parse + validate every row, no DB writes.

    Returns the ``preview`` payload: kind, total/valid/error counts, the
    full per-row error list, and up to ``PREVIEW_ROW_LIMIT`` normalized
    valid rows.
    """
    rows, _columns = parse_csv(data, kind)
    validate = VALIDATORS[kind]
    errors = []
    valid_rows = []
    for row_number, row in rows:
        cleaned, row_errors = validate(row_number, row)
        if row_errors:
            errors.extend(row_errors)
        else:
            valid_rows.append((row_number, cleaned))
    return {
        "kind": kind,
        "total_rows": len(rows),
        "valid_rows": len(valid_rows),
        "error_count": len(errors),
        "errors": errors,
        "preview": [cleaned for _, cleaned in valid_rows[:PREVIEW_ROW_LIMIT]],
    }


# ---------------------------------------------------------------------------
# Commit (upsert) — re-validates, then writes only valid rows atomically
# ---------------------------------------------------------------------------


def _cleaned_to_serializable(row):
    """Normalize cleaned values for JSON (dates -> ISO strings)."""
    out = {}
    for key, value in row.items():
        if hasattr(value, "isoformat"):
            out[key] = value.isoformat()
        else:
            out[key] = value
    return out


def commit_preview(data, kind, school):
    """Run the same validation as preview; returns (valid_rows, errors)."""
    rows, _columns = parse_csv(data, kind)
    validate = VALIDATORS[kind]
    errors = []
    valid_rows = []
    for row_number, row in rows:
        cleaned, row_errors = validate(row_number, row)
        if row_errors:
            errors.extend(row_errors)
        else:
            valid_rows.append((row_number, cleaned))
    return valid_rows, errors


def commit_students(school, valid_rows):
    """Upsert students: by (school, email) when email is set, else by
    (school, first_name, last_name, grade). Matched rows count as updated
    even when nothing changed. StudentEnsemble rows are never created
    (membership stays per-school-year, D16)."""
    created = updated = 0
    for _row_number, row in valid_rows:
        if row["email"]:
            existing = Student.objects.filter(school=school, email=row["email"]).first()
        else:
            existing = Student.objects.filter(
                school=school,
                first_name=row["first_name"],
                last_name=row["last_name"],
                grade=row["grade"],
            ).first()
        if existing is not None:
            for key in (
                "first_name", "last_name", "grade", "instrument", "section", "email",
                "phone", "date_of_birth", "address", "emergency_contact_name",
                "emergency_contact_phone", "notes", "is_active",
            ):
                setattr(existing, key, row[key])
            existing.save()
            updated += 1
        else:
            Student.objects.create(school=school, **row)
            created += 1
    return created, updated


def commit_inventory(school, valid_rows):
    """Upsert equipment by (school, serial_number) when a serial is set,
    else by (school, name, category)."""
    created = updated = 0
    for _row_number, row in valid_rows:
        if row["serial_number"]:
            existing = EquipmentItem.objects.filter(
                school=school, serial_number=row["serial_number"]
            ).first()
        else:
            existing = EquipmentItem.objects.filter(
                school=school, name=row["name"], category=row["category"]
            ).first()
        if existing is not None:
            for key in (
                "name", "category", "item_type", "serial_number", "condition",
                "storage_location", "value", "notes", "is_active",
            ):
                setattr(existing, key, row[key])
            existing.save()
            updated += 1
        else:
            EquipmentItem.objects.create(school=school, **row)
            created += 1
    return created, updated


def commit_music(school, valid_rows):
    """Upsert MusicSelection by (school, title, composer) — a blank composer
    matches only blank composers — then upsert MusicPart rows by
    (selection, instrument). Part rows carry title + composer, so they can
    create their selection when it does not exist yet."""
    created = updated = 0
    for _row_number, row in valid_rows:
        existing = MusicSelection.objects.filter(
            school=school, title=row["title"], composer=row["composer"]
        ).first()
        selection_fields = {
            "grade_level": row["grade_level"],
            "duration_seconds": row["duration_seconds"],
            "arranger": row["arranger"],
            "publisher": row["publisher"],
            "storage_location": row["storage_location"],
            "notes": row["notes"],
        }
        if existing is not None:
            for key, value in selection_fields.items():
                setattr(existing, key, value)
            existing.save()
            updated += 1
        else:
            existing = MusicSelection.objects.create(
                school=school,
                title=row["title"],
                composer=row["composer"],
                **selection_fields,
            )
            created += 1
        if row["instrument"]:
            MusicPart.objects.update_or_create(
                selection=existing,
                instrument=row["instrument"],
                defaults={
                    "copies": row["copies"],
                    "location": row["part_location"],
                    "notes": row["part_notes"],
                },
            )
    return created, updated


COMMITTERS = {
    "students": commit_students,
    "inventory": commit_inventory,
    "music": commit_music,
}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

STUDENT_EXPORT_COLUMNS = [
    "id", "first_name", "last_name", "grade", "instrument", "section", "email", "phone",
    "date_of_birth", "address", "emergency_contact_name", "emergency_contact_phone",
    "notes", "is_active",
]

INVENTORY_EXPORT_COLUMNS = [
    "id", "name", "category", "item_type", "serial_number", "condition", "storage_location",
    "value", "notes", "is_active", "current_status",
]

MUSIC_EXPORT_COLUMNS = [
    "id", "title", "composer", "arranger", "grade_level", "duration_seconds", "publisher",
    "storage_location", "notes", "instrument", "copies", "part_location", "part_notes",
]

ATTENDANCE_EXPORT_COLUMNS = [
    "event_id", "event_title", "event_type", "starts_at", "student_id", "first_name",
    "last_name", "status", "note",
]

FEES_EXPORT_COLUMNS = [
    "student_id", "first_name", "last_name", "category", "school_year_id", "school_year",
    "amount", "due_date", "paid_amount", "balance", "status",
]


def _fmt_date(value):
    return value.isoformat() if value else ""


def _fmt_datetime(value):
    return timezone.localtime(value).isoformat() if value else ""


def export_students_csv(school):
    queryset = Student.objects.filter(school=school).order_by("last_name", "first_name")
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(STUDENT_EXPORT_COLUMNS)
    for student in queryset:
        writer.writerow([
            student.id, student.first_name, student.last_name, student.grade,
            student.instrument, student.section, student.email, student.phone,
            _fmt_date(student.date_of_birth), student.address,
            student.emergency_contact_name, student.emergency_contact_phone,
            student.notes, str(student.is_active).lower(),
        ])
    return buffer.getvalue()


def export_inventory_csv(school):
    queryset = EquipmentItem.objects.filter(school=school).order_by("category", "name")
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(INVENTORY_EXPORT_COLUMNS)
    for item in queryset:
        writer.writerow([
            item.id, item.name, item.category, item.item_type, item.serial_number,
            item.condition, item.storage_location,
            f"{item.value:.2f}" if item.value is not None else "",
            item.notes, str(item.is_active).lower(), item.current_status,
        ])
    return buffer.getvalue()


def export_music_csv(school):
    """One row per part; selections without parts emit one row with the part
    columns blank. Ordered by title, then instrument (blank first)."""
    queryset = (
        MusicSelection.objects.filter(school=school)
        .prefetch_related("parts")
        .order_by("title")
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(MUSIC_EXPORT_COLUMNS)
    for selection in queryset:
        parts = list(selection.parts.all())
        if not parts:
            parts = [None]
        for part in sorted(parts, key=lambda p: (p.instrument if p else "")):
            writer.writerow([
                selection.id, selection.title, selection.composer, selection.arranger,
                f"{selection.grade_level:.1f}" if selection.grade_level is not None else "",
                selection.duration_seconds if selection.duration_seconds is not None else "",
                selection.publisher, selection.storage_location, selection.notes,
                part.instrument if part else "",
                part.copies if part else "",
                part.location if part else "",
                part.notes if part else "",
            ])
    return buffer.getvalue()


def export_attendance_csv(school, school_year=None):
    queryset = (
        AttendanceRecord.objects.filter(event__school=school)
        .select_related("event", "student")
        .order_by("event__starts_at", "student__last_name", "student__first_name")
    )
    if school_year is not None:
        queryset = queryset.filter(event__school_year=school_year)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(ATTENDANCE_EXPORT_COLUMNS)
    for record in queryset:
        writer.writerow([
            record.event_id, record.event.title, record.event.event_type,
            _fmt_datetime(record.event.starts_at), record.student_id,
            record.student.first_name, record.student.last_name,
            record.status, record.note,
        ])
    return buffer.getvalue()


def export_fees_csv(school, school_year=None):
    queryset = annotate_paid(
        StudentFee.objects.filter(student__school=school)
        .select_related("student", "category", "school_year")
    ).order_by("due_date", "student__last_name", "student__first_name")
    if school_year is not None:
        queryset = queryset.filter(school_year=school_year)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(FEES_EXPORT_COLUMNS)
    for fee in queryset:
        writer.writerow([
            fee.student_id, fee.student.first_name, fee.student.last_name,
            fee.category.name, fee.school_year_id, fee.school_year.label,
            f"{fee.amount:.2f}", _fmt_date(fee.due_date),
            f"{fee.total_paid():.2f}", f"{fee.balance:.2f}", fee.fee_status,
        ])
    return buffer.getvalue()


EXPORTERS = {
    "students": export_students_csv,
    "inventory": export_inventory_csv,
    "music": export_music_csv,
}


def export_csv(kind, school, school_year=None):
    """Build the CSV text for one export kind. ``school_year`` only applies
    to attendance (event's year) and fees (fee's year); passing it for any
    other kind is a 400."""
    if kind not in EXPORT_KINDS:
        raise ImportExportError(f"Unknown kind '{kind}'. Valid kinds: {', '.join(EXPORT_KINDS)}.")
    if kind == "attendance":
        return export_attendance_csv(school, school_year)
    if kind == "fees":
        return export_fees_csv(school, school_year)
    if school_year is not None:
        raise ImportExportError(f"The school_year filter does not apply to '{kind}' exports.")
    return EXPORTERS[kind](school)