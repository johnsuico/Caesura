from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.events.models import Event
from apps.music.models import MusicPart, MusicSelection, Setlist, SetlistItem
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
