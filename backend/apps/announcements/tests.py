from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.announcements.models import Announcement
from apps.ensembles.models import Ensemble, StudentEnsemble
from apps.schools.models import School, SchoolYear
from apps.students.models import Student, StudentGuardian

User = get_user_model()


class AnnouncementAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.other_school = School.objects.create(name="Other High", short_name="OTH")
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
        self.student_user = User.objects.create_user(
            username="sam",
            email="sam@test.local",
            password="pw12345678",
            first_name="Sam",
            last_name="Student",
            role=User.Role.STUDENT,
            school=self.school,
        )
        self.student = Student.objects.create(
            school=self.school,
            user=self.student_user,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.other_student = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )
        StudentGuardian.objects.create(
            student=self.student,
            user=self.parent,
            name="Pat Guardian",
            relationship="mother",
            is_primary=True,
        )
        self.ensemble = Ensemble.objects.create(school=self.school, name="Marching Band")
        StudentEnsemble.objects.create(
            student=self.student, ensemble=self.ensemble, school_year=self.year, section=None
        )
        now = timezone.now()
        self._all = Announcement.objects.create(
            school=self.school, author=self.director, title="All", body="for everyone"
        )
        self._grade11 = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Grade 11",
            body="grade",
            audience_type=Announcement.Audience.GRADE,
            audience_target="11",
        )
        self._grade12 = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Grade 12",
            body="grade",
            audience_type=Announcement.Audience.GRADE,
            audience_target="12",
        )
        self._brass = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Brass",
            body="section",
            audience_type=Announcement.Audience.SECTION,
            audience_target="Brass",
        )
        self._ensemble = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Marching",
            body="ensemble",
            audience_type=Announcement.Audience.ENSEMBLE,
            ensemble=self.ensemble,
        )
        self._future = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Future",
            body="scheduled",
            published_at=now + timedelta(days=7),
        )
        self._expired = Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Expired",
            body="old",
            expires_at=now - timedelta(days=1),
        )
        self._pinned = Announcement.objects.create(
            school=self.school, author=self.director, title="Pinned", body="top", is_pinned=True
        )

    def _titles(self, resp):
        self.assertEqual(resp.status_code, 200, resp.data)
        return [row["title"] for row in resp.data["results"]]

    def test_staff_see_everything_pinned_first(self):
        self.client.force_authenticate(self.director)
        titles = self._titles(self.client.get("/api/announcements/"))
        self.assertEqual(titles[0], "Pinned")
        for title in ("All", "Grade 11", "Grade 12", "Brass", "Marching", "Future", "Expired"):
            self.assertIn(title, titles)

    def test_parent_sees_only_linked_children_audiences(self):
        self.client.force_authenticate(self.parent)
        titles = set(self._titles(self.client.get("/api/announcements/")))
        # Child Sam is grade 11, Woodwinds, Marching Band. No grade 12, no
        # Brass, no scheduled, no expired.
        self.assertEqual(titles, {"Pinned", "All", "Grade 11", "Marching"})

    def test_student_sees_own_audiences(self):
        self.client.force_authenticate(self.student_user)
        titles = set(self._titles(self.client.get("/api/announcements/")))
        self.assertEqual(titles, {"Pinned", "All", "Grade 11", "Marching"})

    def test_director_creates_and_stamps_author(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "New",
                "body": "Hello",
                "audience_type": "all",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["author"], self.director.id)
        self.assertEqual(resp.data["audience_label"], "All students")

    def test_parent_cannot_create(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "Nope",
                "body": "x",
            },
        )
        self.assertEqual(resp.status_code, 403)

    def test_grade_target_must_be_valid_grade(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "Bad",
                "body": "x",
                "audience_type": "grade",
                "audience_target": "13",
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_ensemble_post_needs_ensemble_fk(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "Bad",
                "body": "x",
                "audience_type": "ensemble",
                "audience_target": "Marching Band",
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_cross_school_ensemble_rejected(self):
        other_ensemble = Ensemble.objects.create(school=self.other_school, name="Elsewhere")
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "Bad",
                "body": "x",
                "audience_type": "ensemble",
                "ensemble": other_ensemble.id,
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_expires_must_be_after_published(self):
        now = timezone.now()
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/announcements/",
            {
                "school": self.school.id,
                "title": "Bad",
                "body": "x",
                "published_at": now + timedelta(days=2),
                "expires_at": now + timedelta(days=1),
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_unauthenticated_sees_nothing(self):
        resp = self.client.get("/api/announcements/")
        self.assertEqual(resp.status_code, 401)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AnnouncementEmailTests(APITestCase):
    """Email-on-create for live posts (D29). Uses the locmem backend so
    ``django.core.mail.outbox`` collects what would be sent."""

    def setUp(self):
        # Fresh outbox per test; the locmem backend appends to this module
        # attribute once it has been initialised at least once.
        from django.core import mail

        mail.outbox = []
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
        self.student = Student.objects.create(
            school=self.school,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
            email="sam@school.test",
        )
        self.grade12_student = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
            email="grace@school.test",
        )
        StudentGuardian.objects.create(
            student=self.student,
            user=None,
            name="Pat Guardian",
            relationship="mother",
            email="pat@home.test",
            is_primary=True,
        )
        StudentGuardian.objects.create(
            student=self.grade12_student,
            user=None,
            name="Gale Holloway",
            relationship="father",
            email="gale@home.test",
            is_primary=True,
        )

    def _post(self, data):
        self.client.force_authenticate(self.director)
        return self.client.post("/api/announcements/", data)

    def _live_all(self, title="Band Picnic"):
        return self._post(
            {
                "school": self.school.id,
                "title": title,
                "body": "Bring instruments.",
                "audience_type": "all",
            }
        )

    def test_live_all_announcement_emails_students_and_guardians(self):
        from django.core import mail

        resp = self._live_all("Band Picnic")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn("Band Picnic", message.subject)
        self.assertIn("Test High", message.subject)
        self.assertEqual(
            sorted(message.to),
            ["gale@home.test", "grace@school.test", "pat@home.test", "sam@school.test"],
        )

    def test_grade_audience_only_emails_that_grade(self):
        from django.core import mail

        resp = self._post(
            {
                "school": self.school.id,
                "title": "Grade 11 Meeting",
                "body": "Room 4.",
                "audience_type": "grade",
                "audience_target": "11",
            }
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            sorted(mail.outbox[0].to), ["pat@home.test", "sam@school.test"]
        )

    def test_ensemble_audience_emails_members_and_guardians(self):
        from django.core import mail

        year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
        ensemble = Ensemble.objects.create(school=self.school, name="Marching Band")
        StudentEnsemble.objects.create(
            student=self.student, ensemble=ensemble, school_year=year, section=None
        )
        resp = self._post(
            {
                "school": self.school.id,
                "title": "Marching Call",
                "body": "Field at 6.",
                "audience_type": "ensemble",
                "ensemble": ensemble.id,
            }
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            sorted(mail.outbox[0].to), ["pat@home.test", "sam@school.test"]
        )

    def test_scheduled_announcement_sends_no_email(self):
        from django.core import mail

        now = timezone.now()
        resp = self._post(
            {
                "school": self.school.id,
                "title": "Later",
                "body": "scheduled",
                "published_at": (now + timedelta(days=7)).isoformat(),
            }
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_expired_announcement_sends_no_email(self):
        from django.core import mail

        now = timezone.now()
        resp = self._post(
            {
                "school": self.school.id,
                "title": "Old",
                "body": "expired",
                "expires_at": (now - timedelta(days=1)).isoformat(),
            }
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_update_sends_no_additional_email(self):
        from django.core import mail

        resp = self._live_all("First Title")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 1)
        announcement_id = resp.data["id"]
        self.client.force_authenticate(self.director)
        resp = self.client.patch(
            f"/api/announcements/{announcement_id}/", {"title": "Renamed"}
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_blank_emails_skipped_and_duplicates_deduped(self):
        from django.core import mail

        # Student with no email address at all.
        Student.objects.create(
            school=self.school,
            first_name="No",
            last_name="Email",
            grade=11,
            instrument="Percussion",
            section="Percussion",
        )
        # Same address on two students and on a guardian of one of them.
        Student.objects.create(
            school=self.school,
            first_name="Dup",
            last_name="Late",
            grade=12,
            instrument="Voice",
            section="Brass",
            email="sam@school.test",
        )
        StudentGuardian.objects.create(
            student=self.student,
            user=None,
            name="Second Guardian",
            relationship="father",
            email="SAM@school.test",  # same address, different case
            is_primary=False,
        )
        resp = self._live_all("Dedupe Check")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 1)
        recipients = mail.outbox[0].to
        self.assertEqual(len(recipients), len(set(recipients)))
        self.assertEqual(
            sorted(recipients),
            ["gale@home.test", "grace@school.test",
             "pat@home.test", "sam@school.test"],
        )

    def test_email_failure_does_not_fail_the_post(self):
        from django.core import mail

        with self.assertLogs("apps.announcements.views", level="ERROR"):
            with mock.patch(
                "apps.announcements.views.send_announcement_email",
                side_effect=Exception("smtp exploded"),
            ):
                resp = self._live_all("Broken SMTP")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(len(mail.outbox), 0)
