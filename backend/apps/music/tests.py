import os
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework import serializers
from rest_framework.test import APITestCase

from apps.events.models import Event
from apps.music.models import MusicPart, MusicSelection, Setlist, SetlistItem
from apps.music.serializers import MusicSelectionSerializer
from apps.schools.models import School, SchoolYear

User = get_user_model()


class MusicAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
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
        self.selection = MusicSelection.objects.create(
            school=self.school,
            title="Crimson Tide",
            composer="Martha Shaw",
            grade_level=Decimal("4.0"),
            duration_seconds=372,
            publisher="C. Alan Hansen",
            storage_location="Shelf A-3",
        )
        MusicPart.objects.create(selection=self.selection, instrument="Flute", copies=22)
        self.event = Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Friday Game",
            event_type="game",
            starts_at=timezone.now() + timedelta(days=3),
            requires_uniform=True,
        )
        self.setlist = Setlist.objects.create(
            school=self.school, event=self.event, title="Halftime Program"
        )
        SetlistItem.objects.create(setlist=self.setlist, selection=self.selection, order=1)

    def test_director_can_create_selection(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-selections/",
            {
                "school": self.school.id,
                "title": "Riverbend Fanfare",
                "composer": "Local Band",
                "grade_level": "2.5",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["part_count"], 0)
        self.assertEqual(resp.data["parts"], [])

    def test_parent_can_read_but_not_write(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.get("/api/music-selections/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["parts"][0]["instrument"], "Flute")
        resp = self.client.post(
            "/api/music-selections/",
            {"school": self.school.id, "title": "Nope"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_music_part_copies_and_duplicate_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-parts/",
            {"selection": self.selection.id, "instrument": "Clarinet", "copies": 14},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        resp = self.client.post(
            "/api/music-parts/",
            {"selection": self.selection.id, "instrument": "Flute", "copies": 5},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            "/api/music-parts/",
            {"selection": self.selection.id, "instrument": "Oboe", "copies": 0},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_setlist_items_listed_and_duplicate_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get(f"/api/setlist-items/?setlist={self.setlist.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["selection_title"], "Crimson Tide")
        resp = self.client.post(
            "/api/setlist-items/",
            {"setlist": self.setlist.id, "selection": self.selection.id, "order": 2},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_setlist_cross_school_event_rejected(self):
        other_school = School.objects.create(name="Other High", short_name="OTHER")
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/setlists/",
            {"school": other_school.id, "event": self.event.id, "title": "Wrong"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_selection_search_by_composer(self):
        # A second selection with a different composer, so count == 1
        # actually proves the search filtered (a missing SearchFilter
        # backend would return both and this test would catch it).
        MusicSelection.objects.create(
            school=self.school, title="Riverbend Fanfare", composer="Local Band"
        )
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/music-selections/?search=Shaw")
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["title"], "Crimson Tide")
        resp = self.client.get("/api/music-selections/?search=zzz-no-match")
        self.assertEqual(resp.data["count"], 0)


class MusicPdfAttachmentTests(APITestCase):
    """PDF attachments on MusicSelection (Phase 3 slice 2, D28).

    Uploads are redirected to a temporary MEDIA_ROOT so no test file is
    ever written into the real backend/media directory; TemporaryDirectory
    cleans everything up afterwards.
    """

    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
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
        self.selection = MusicSelection.objects.create(
            school=self.school, title="Crimson Tide", composer="Martha Shaw"
        )
        media_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(media_tmp.cleanup)
        media_override = override_settings(MEDIA_ROOT=media_tmp.name)
        media_override.enable()
        self.addCleanup(media_override.disable)

    @staticmethod
    def _pdf_upload(name="score.pdf", content=b"%PDF-1.4 fake score", content_type="application/pdf"):
        return SimpleUploadedFile(name, content, content_type=content_type)

    def test_staff_can_upload_pdf_via_multipart_post(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-selections/",
            {
                "school": self.school.id,
                "title": "Fanfare for a File",
                "pdf_file": self._pdf_upload(),
            },
            format="multipart",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["pdf_filename"], "score.pdf")
        self.assertTrue(resp.data["pdf_url"].startswith("/media/music_pdfs/"))
        self.assertTrue(resp.data["pdf_url"].endswith("score.pdf"))
        selection = MusicSelection.objects.get(pk=resp.data["id"])
        self.assertTrue(selection.pdf_file.name.endswith("score.pdf"))
        self.assertTrue(os.path.exists(selection.pdf_file.path))
        # The stored file is readable back through the API.
        resp = self.client.get(f"/api/music-selections/{selection.pk}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["pdf_filename"], "score.pdf")

    def test_non_pdf_extension_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-selections/",
            {
                "school": self.school.id,
                "title": "Not a PDF",
                "pdf_file": self._pdf_upload(name="score.txt", content=b"just text"),
            },
            format="multipart",
        )
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertIn("pdf_file", resp.data)
        self.assertFalse(MusicSelection.objects.filter(title="Not a PDF").exists())

    def test_non_pdf_content_type_rejected(self):
        # A .pdf extension but a non-PDF declared content type: the
        # serializer's content-type check must catch what the extension
        # validator lets through.
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-selections/",
            {
                "school": self.school.id,
                "title": "Disguised",
                "pdf_file": self._pdf_upload(name="score.pdf", content=b"<html>", content_type="text/html"),
            },
            format="multipart",
        )
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertIn("pdf_file", resp.data)

    def test_oversized_pdf_rejected_by_serializer_validation(self):
        # Unit-test the size cap without allocating a real 26 MB upload:
        # a stand-in file object whose size attribute exceeds 25 MB.
        class FakeOversizedFile:
            name = "huge.pdf"
            content_type = "application/pdf"
            size = 26 * 1024 * 1024

        serializer = MusicSelectionSerializer()
        with self.assertRaises(serializers.ValidationError) as ctx:
            serializer.validate_pdf_file(FakeOversizedFile())
        # Make sure it is the size complaint, not some unrelated failure.
        self.assertIn("25 MB", str(ctx.exception))

        # Exactly at the cap is fine.
        class FakeAtLimitFile:
            name = "limit.pdf"
            content_type = "application/pdf"
            size = 25 * 1024 * 1024

        self.assertIs(serializer.validate_pdf_file(FakeAtLimitFile()).name, "limit.pdf")

    def test_parent_cannot_upload_pdf(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.patch(
            f"/api/music-selections/{self.selection.pk}/",
            {"pdf_file": self._pdf_upload()},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 403)
        self.selection.refresh_from_db()
        self.assertFalse(self.selection.pdf_file)

    def test_staff_can_attach_pdf_via_multipart_patch(self):
        self.client.force_authenticate(self.director)
        resp = self.client.patch(
            f"/api/music-selections/{self.selection.pk}/",
            {"pdf_file": self._pdf_upload(name="halftime.pdf")},
            format="multipart",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.data["pdf_filename"], "halftime.pdf")
        self.selection.refresh_from_db()
        self.assertTrue(self.selection.pdf_file.name.endswith("halftime.pdf"))
        self.assertTrue(os.path.exists(self.selection.pdf_file.path))

    def test_json_create_still_works_without_pdf_file(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/music-selections/",
            {"school": self.school.id, "title": "JSON Only"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertIsNone(resp.data["pdf_file"])
        self.assertIsNone(resp.data["pdf_filename"])
        self.assertIsNone(resp.data["pdf_url"])

    def test_read_response_shape_unchanged_for_selection_without_pdf(self):
        # Existing fields keep working; pdf_* are simply null.
        self.client.force_authenticate(self.parent)
        resp = self.client.get("/api/music-selections/")
        self.assertEqual(resp.status_code, 200)
        row = resp.data["results"][0]
        self.assertEqual(row["title"], "Crimson Tide")
        self.assertEqual(row["part_count"], 0)
        self.assertIsNone(row["pdf_url"])
