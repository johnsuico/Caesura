"""API tests for the CSV import & export slice (SPEC.md section 5.8)."""

import csv
import io
import re
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.events.models import AttendanceRecord, Event
from apps.fees.models import FeeCategory, Payment, StudentFee
from apps.music.models import MusicPart, MusicSelection
from apps.inventory.models import EquipmentItem
from apps.schools.models import School, SchoolYear
from apps.students.models import Student

from .services import (
    ATTENDANCE_EXPORT_COLUMNS,
    FEES_EXPORT_COLUMNS,
    INVENTORY_EXPORT_COLUMNS,
    MUSIC_EXPORT_COLUMNS,
    STUDENT_EXPORT_COLUMNS,
)

User = get_user_model()

BOM = "\ufeff"


def upload(name, content, filename="upload.csv", content_type="text/csv"):
    """Build a SimpleUploadedFile-like object for multipart tests."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    if isinstance(content, str):
        content = content.encode("utf-8")
    return SimpleUploadedFile(filename, content, content_type=content_type)


class ImportExportAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.other_school = School.objects.create(name="Other High", short_name="OTH")
        self.year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
        self.prev_year = SchoolYear.objects.create(school=self.school, start_year=2024)
        self.other_year = SchoolYear.objects.create(school=self.other_school, start_year=2025)
        self.director = User.objects.create_user(
            username="dir",
            email="dir@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.DIRECTOR,
            school=self.school,
        )
        self.parent = User.objects.create_user(
            username="parent",
            email="parent@test.local",
            password="pw12345678",
            first_name="Pat",
            last_name="Guardian",
            role=User.Role.PARENT,
            school=self.school,
        )
        self.student_user = User.objects.create_user(
            username="sam",
            email="sam@test.local",
            password="pw12345678",
            first_name="Sam",
            last_name="Student",
            role=User.Role.STUDENT,
            school=self.school,
        )
        self.sam = Student.objects.create(
            school=self.school,
            user=self.student_user,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.grace = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )
        # Fees across two school years (for the school_year export filter).
        category = FeeCategory.objects.create(school=self.school, name="Band Dues")
        sam_fee = StudentFee.objects.create(
            student=self.sam, category=category, school_year=self.year, amount=Decimal("100.00")
        )
        Payment.objects.create(student_fee=sam_fee, amount=Decimal("40.00"), method=Payment.Method.CASH)
        StudentFee.objects.create(
            student=self.sam, category=category, school_year=self.prev_year, amount=Decimal("999.00")
        )
        StudentFee.objects.create(
            student=self.grace, category=category, school_year=self.year, amount=Decimal("50.00")
        )
        # Attendance records across two events (for the school_year filter).
        self.event = Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Fall Rehearsal",
            event_type=Event.Type.REHEARSAL,
            starts_at=timezone.now() - timedelta(days=1),
        )
        self.prev_event = Event.objects.create(
            school=self.school,
            school_year=self.prev_year,
            title="Spring Rehearsal",
            event_type=Event.Type.REHEARSAL,
            starts_at=timezone.now() - timedelta(days=400),
        )
        AttendanceRecord.objects.create(
            event=self.event, student=self.sam, status=AttendanceRecord.Status.PRESENT
        )
        AttendanceRecord.objects.create(
            event=self.prev_event, student=self.grace, status=AttendanceRecord.Status.ABSENT
        )

    # -- helpers ------------------------------------------------------------

    def preview(self, kind, content, **kwargs):
        return self.client.post(
            "/api/import-export/preview/",
            {"kind": kind, "file": upload("upload.csv", content), **kwargs},
            format="multipart",
        )

    def commit(self, kind, content, **kwargs):
        return self.client.post(
            "/api/import-export/commit/",
            {"kind": kind, "file": upload("upload.csv", content), **kwargs},
            format="multipart",
        )

    def export(self, kind, **params):
        return self.client.get("/api/import-export/export/", {"kind": kind, **params})

    def csv_rows(self, response):
        text = response.content.decode("utf-8-sig")
        return list(csv.reader(io.StringIO(text)))

    # -- auth & permissions ---------------------------------------------------

    def test_unauthenticated_preview_rejected(self):
        resp = self.preview("students", "First Name,Last Name,Grade,Instrument,Section\n")
        self.assertEqual(resp.status_code, 401)

    def test_parent_forbidden(self):
        self.client.force_authenticate(self.parent)
        resp = self.preview("students", "First Name,Last Name,Grade,Instrument,Section\n")
        self.assertEqual(resp.status_code, 403)

    def test_student_forbidden(self):
        self.client.force_authenticate(self.student_user)
        resp = self.commit("students", "First Name,Last Name,Grade,Instrument,Section\n")
        self.assertEqual(resp.status_code, 403)

    def test_unauthenticated_export_rejected(self):
        self.assertEqual(self.export("students").status_code, 401)

    # -- templates ------------------------------------------------------------

    def test_templates_each_kind(self):
        self.client.force_authenticate(self.director)
        for kind in ("students", "inventory", "music"):
            with self.subTest(kind=kind):
                resp = self.client.get("/api/import-export/templates/", {"kind": kind})
                self.assertEqual(resp.status_code, 200)
                self.assertEqual(resp.data["kind"], kind)
                self.assertTrue(resp.data["fields"])
                for field in resp.data["fields"]:
                    self.assertEqual(
                        set(field.keys()), {"name", "required", "aliases", "example"}
                    )
                self.assertTrue(resp.data["sample_csv"].strip())

    def test_templates_unknown_kind(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/import-export/templates/", {"kind": "bogus"})
        self.assertEqual(resp.status_code, 400)

    def test_templates_missing_kind(self):
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.get("/api/import-export/templates/").status_code, 400)

    # -- preview guards ----------------------------------------------------------

    def test_preview_unknown_kind(self):
        self.client.force_authenticate(self.director)
        resp = self.preview("bogus", "a,b\n1,2\n")
        self.assertEqual(resp.status_code, 400)

    def test_preview_missing_file(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/import-export/preview/", {"kind": "students"}, format="multipart"
        )
        self.assertEqual(resp.status_code, 400)

    def test_preview_empty_file(self):
        self.client.force_authenticate(self.director)
        resp = self.preview("students", "")
        self.assertEqual(resp.status_code, 400)

    def test_preview_duplicate_header(self):
        self.client.force_authenticate(self.director)
        resp = self.preview("students", "First Name,first name,Last Name,Grade,Instrument,Section\n")
        self.assertEqual(resp.status_code, 400)

    def test_preview_too_large(self):
        self.client.force_authenticate(self.director)
        big = b"x" * (5 * 1024 * 1024 + 1)
        resp = self.client.post(
            "/api/import-export/preview/",
            {"kind": "students", "file": upload("big.csv", big)},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 413)

    # -- preview behaviour --------------------------------------------------------

    def test_preview_alias_headers_no_db_writes(self):
        self.client.force_authenticate(self.director)
        before = Student.objects.count()
        resp = self.preview(
            "students",
            "Student First Name,Family Name,Gr,Main Instrument,Ensemble Section\n"
            "Ada,Lovelace,9th,Flute,Woodwinds\n",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_rows"], 1)
        self.assertEqual(resp.data["valid_rows"], 1)
        self.assertEqual(resp.data["error_count"], 0)
        self.assertEqual(resp.data["school"], self.school.id)
        self.assertEqual(resp.data["preview"][0]["first_name"], "Ada")
        self.assertEqual(resp.data["preview"][0]["grade"], 9)
        self.assertEqual(Student.objects.count(), before)

    def test_preview_invalid_rows_reported_with_row_numbers(self):
        self.client.force_authenticate(self.director)
        resp = self.preview(
            "students",
            "First Name,Last Name,Grade,Instrument,Section\n"
            "Valid,Row,10,Tuba,Brass\n"          # row 2: fine
            "Bad,Row,8,Kazoo,Marching\n",        # row 3: bad grade + instrument
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_rows"], 2)
        self.assertEqual(resp.data["valid_rows"], 1)
        fields = {(e["row"], e["field"]) for e in resp.data["errors"]}
        self.assertIn((3, "grade"), fields)
        self.assertIn((3, "instrument"), fields)
        self.assertTrue(all(e["row"] == 3 for e in resp.data["errors"]))

    def test_preview_collects_all_errors_per_row(self):
        self.client.force_authenticate(self.director)
        resp = self.preview(
            "students",
            "First Name,Last Name,Grade,Instrument,Section\n"
            ", ,30,Pipe Organ,Space\n",
        )
        self.assertEqual(resp.status_code, 200)
        row_fields = {e["field"] for e in resp.data["errors"]}
        self.assertIn("first_name", row_fields)
        self.assertIn("last_name", row_fields)
        self.assertIn("grade", row_fields)
        self.assertIn("instrument", row_fields)

    def test_preview_caps_preview_rows_at_fifty(self):
        self.client.force_authenticate(self.director)
        lines = ["First Name,Last Name,Grade,Instrument,Section"]
        lines += [f"Kid{i},Number{i},9,Flute,Woodwinds" for i in range(60)]
        resp = self.preview("students", "\n".join(lines) + "\n")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["total_rows"], 60)
        self.assertEqual(resp.data["valid_rows"], 60)
        self.assertEqual(len(resp.data["preview"]), 50)

    def test_preview_duration_parsing(self):
        self.client.force_authenticate(self.director)
        resp = self.preview(
            "music",
            "Title,Duration\n"
            "Plain Seconds,240\n"
            "Minutes Seconds,4:00\n"
            "Bad Duration,4:60\n",
        )
        self.assertEqual(resp.status_code, 200)
        by_title = {row["title"]: row for row in resp.data["preview"]}
        self.assertEqual(by_title["Plain Seconds"]["duration_seconds"], 240)
        self.assertEqual(by_title["Minutes Seconds"]["duration_seconds"], 240)
        self.assertNotIn("Bad Duration", by_title)
        self.assertEqual(
            [(e["row"], e["field"]) for e in resp.data["errors"]], [(4, "duration_seconds")]
        )

    def test_preview_school_param(self):
        self.client.force_authenticate(self.director)
        resp = self.preview(
            "students",
            "First Name,Last Name,Grade,Instrument,Section\nA,B,9,Flute,Woodwinds\n",
            school=str(self.school.id),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["school"], self.school.id)
        resp = self.preview(
            "students",
            "First Name,Last Name,Grade,Instrument,Section\nA,B,9,Flute,Woodwinds\n",
            school="99999",
        )
        self.assertEqual(resp.status_code, 400)

    # -- commit -------------------------------------------------------------------

    def test_commit_students_creates_then_updates(self):
        self.client.force_authenticate(self.director)
        content = (
            "First Name,Last Name,Grade,Instrument,Section\n"
            "Nina,Simone,9,Flute,Woodwinds\n"
            "Marcus,Webb,12,Trumpet,Brass\n"
        )
        resp = self.commit("students", content)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            (resp.data["created"], resp.data["updated"], resp.data["skipped"], resp.data["total_rows"]),
            (2, 0, 0, 2),
        )
        self.assertEqual(Student.objects.filter(school=self.school).count(), 4)  # sam + grace + 2

        resp = self.commit("students", content)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            (resp.data["created"], resp.data["updated"], resp.data["skipped"]),
            (0, 2, 0),
        )
        self.assertEqual(Student.objects.filter(school=self.school).count(), 4)

    def test_commit_students_matches_by_email(self):
        self.client.force_authenticate(self.director)
        content = (
            "First Name,Last Name,Grade,Instrument,Section,Email\n"
            "Nina,Simone,9,Flute,Woodwinds,nina@example.edu\n"
        )
        resp = self.commit("students", content)
        self.assertEqual(resp.data["created"], 1)
        # Same email, different name/grade -> still one row (updated).
        resp = self.commit(
            "students",
            "First Name,Last Name,Grade,Instrument,Section,Email\n"
            "Renamed,Person,11,Tuba,Brass,nina@example.edu\n",
        )
        self.assertEqual((resp.data["created"], resp.data["updated"]), (0, 1))
        nina = Student.objects.get(email="nina@example.edu")
        self.assertEqual(nina.first_name, "Renamed")
        self.assertEqual(nina.grade, 11)

    def test_commit_skips_invalid_rows(self):
        self.client.force_authenticate(self.director)
        before = Student.objects.count()
        resp = self.commit(
            "students",
            "First Name,Last Name,Grade,Instrument,Section\n"
            "Good,Row,10,Tuba,Brass\n"
            "Bad,Row,8,Kazoo,Marching\n",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            (resp.data["created"], resp.data["updated"], resp.data["skipped"], resp.data["total_rows"]),
            (1, 0, 1, 2),
        )
        self.assertTrue(resp.data["errors"])
        self.assertEqual(resp.data["created"] + resp.data["updated"] + resp.data["skipped"], resp.data["total_rows"])
        self.assertEqual(Student.objects.count(), before + 1)

    def test_commit_inventory_serial_upsert(self):
        self.client.force_authenticate(self.director)
        content = (
            "Name,Category,Serial Number,Condition,Value\n"
            "Bach 37 Trumpet,instrument,SN-001,good,1200.50\n"
        )
        resp = self.commit("inventory", content)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual((resp.data["created"], resp.data["updated"]), (1, 0))
        self.assertEqual(EquipmentItem.objects.count(), 1)
        item = EquipmentItem.objects.get()
        self.assertEqual(item.serial_number, "SN-001")
        self.assertEqual(item.condition, "good")
        self.assertEqual(item.value, Decimal("1200.50"))

        # Same serial, changed name/condition -> update, not a new row.
        resp = self.commit(
            "inventory",
            "Name,Category,Serial Number,Condition,Value\n"
            "Bach 37 Trumpet (renamed),instrument,SN-001,fair,1100.00\n",
        )
        self.assertEqual((resp.data["created"], resp.data["updated"]), (0, 1))
        self.assertEqual(EquipmentItem.objects.count(), 1)
        item.refresh_from_db()
        self.assertEqual(item.name, "Bach 37 Trumpet (renamed)")
        self.assertEqual(item.condition, "fair")

    def test_commit_music_part_upsert(self):
        self.client.force_authenticate(self.director)
        content = (
            "Title,Composer,Grade Level,Duration,Instrument,Copies\n"
            "Riverbend Fanfare,Local Band,2.5,240,Flute,4\n"
        )
        resp = self.commit("music", content)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual((resp.data["created"], resp.data["updated"]), (1, 0))
        selection = MusicSelection.objects.get(title="Riverbend Fanfare")
        self.assertEqual(selection.duration_seconds, 240)  # plain number = seconds
        self.assertEqual(MusicPart.objects.get(selection=selection).copies, 4)

        # Re-import with more copies -> selection + part updated, nothing new.
        resp = self.commit(
            "music",
            "Title,Composer,Grade Level,Duration,Instrument,Copies\n"
            "Riverbend Fanfare,Local Band,2.5,4:00,Flute,6\n",
        )
        self.assertEqual((resp.data["created"], resp.data["updated"]), (0, 1))
        self.assertEqual(MusicSelection.objects.count(), 1)
        self.assertEqual(MusicPart.objects.count(), 1)
        selection.refresh_from_db()
        self.assertEqual(selection.duration_seconds, 240)  # 4:00 is also 240s
        self.assertEqual(MusicPart.objects.get(selection=selection).copies, 6)

    def test_commit_music_blank_composer_matches_blank_only(self):
        self.client.force_authenticate(self.director)
        resp = self.commit(
            "music",
            "Title,Composer,Grade Level\n"
            "Same Title,,3\n"
            "Same Title,Someone Else,3\n",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual((resp.data["created"], resp.data["updated"]), (2, 0))
        self.assertEqual(MusicSelection.objects.count(), 2)

    # -- export ---------------------------------------------------------------------

    def assert_export_header(self, resp, columns):
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp["Content-Type"].startswith("text/csv"))
        self.assertTrue(resp.content.decode("utf-8").startswith(BOM))
        self.assertRegex(
            resp["Content-Disposition"],
            r'^attachment; filename="caesura-[a-z]+-\d{4}-\d{2}-\d{2}\.csv"$',
        )
        rows = self.csv_rows(resp)
        self.assertEqual(rows[0], columns)
        return rows

    def test_export_students(self):
        self.client.force_authenticate(self.director)
        rows = self.assert_export_header(self.export("students"), STUDENT_EXPORT_COLUMNS)
        names = {(row[1], row[2]) for row in rows[1:]}
        self.assertEqual(names, {("Sam", "Student"), ("Grace", "Holloway")})

    def test_export_inventory(self):
        self.client.force_authenticate(self.director)
        EquipmentItem.objects.create(
            school=self.school, name="Shako", category=EquipmentItem.Category.UNIFORM
        )
        rows = self.assert_export_header(self.export("inventory"), INVENTORY_EXPORT_COLUMNS)
        self.assertEqual([row[1] for row in rows[1:]], ["Shako"])

    def test_export_music(self):
        self.client.force_authenticate(self.director)
        selection = MusicSelection.objects.create(
            school=self.school, title="Crimson Tide", composer="Martha Shaw"
        )
        MusicPart.objects.create(selection=selection, instrument="Flute", copies=22)
        rows = self.assert_export_header(self.export("music"), MUSIC_EXPORT_COLUMNS)
        self.assertEqual(len(rows), 2)  # header + one part row
        self.assertEqual(rows[1][1], "Crimson Tide")
        self.assertEqual(rows[1][9], "Flute")  # instrument column

    def test_export_attendance(self):
        self.client.force_authenticate(self.director)
        rows = self.assert_export_header(self.export("attendance"), ATTENDANCE_EXPORT_COLUMNS)
        self.assertEqual(len(rows), 3)  # header + 2 records
        self.assertIn("Fall Rehearsal", {row[1] for row in rows[1:]})

    def test_export_fees(self):
        self.client.force_authenticate(self.director)
        rows = self.assert_export_header(self.export("fees"), FEES_EXPORT_COLUMNS)
        self.assertEqual(len(rows), 4)  # header + 3 fees (sam x2 years + grace)
        sam_current = [r for r in rows[1:] if r[1] == "Sam" and r[5] == "2025-26"][0]
        self.assertEqual(sam_current[6], "100.00")  # amount
        self.assertEqual(sam_current[8], "40.00")   # paid
        self.assertEqual(sam_current[9], "60.00")   # balance
        self.assertEqual(sam_current[10], "partial")

    def test_export_fees_school_year_filter(self):
        self.client.force_authenticate(self.director)
        rows = self.assert_export_header(
            self.export("fees", school_year=str(self.year.id)), FEES_EXPORT_COLUMNS
        )
        self.assertEqual(len(rows), 3)  # header + 2 fees in 2025-26
        self.assertTrue(all(row[5] == "2025-26" for row in rows[1:]))

    def test_export_attendance_school_year_filter(self):
        self.client.force_authenticate(self.director)
        rows = self.assert_export_header(
            self.export("attendance", school_year=str(self.prev_year.id)),
            ATTENDANCE_EXPORT_COLUMNS,
        )
        self.assertEqual(len(rows), 2)  # header + only the prev-year record
        self.assertEqual(rows[1][1], "Spring Rehearsal")

    def test_export_school_year_from_other_school(self):
        self.client.force_authenticate(self.director)
        resp = self.export("fees", school_year=str(self.other_year.id))
        self.assertEqual(resp.status_code, 400)

    def test_export_school_year_not_applicable(self):
        self.client.force_authenticate(self.director)
        resp = self.export("students", school_year=str(self.year.id))
        self.assertEqual(resp.status_code, 400)

    def test_export_unknown_kind(self):
        self.client.force_authenticate(self.director)
        self.assertEqual(self.export("bogus").status_code, 400)

    def test_export_students_round_trip(self):
        """The exported students CSV must re-import with zero errors."""
        self.client.force_authenticate(self.director)
        exported = self.export("students").content.decode("utf-8-sig")
        resp = self.preview("students", exported)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["error_count"], 0)
        self.assertEqual(resp.data["total_rows"], 2)
        self.assertEqual(resp.data["valid_rows"], 2)