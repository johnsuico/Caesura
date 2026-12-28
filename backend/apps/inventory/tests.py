from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.inventory.models import Checkout, EquipmentItem, RepairTicket
from apps.schools.models import School
from apps.students.models import Student

User = get_user_model()


def _make_user(username, email, role, school):
    return User.objects.create_user(
        username=username,
        email=email,
        password="pw12345678",
        first_name=username.capitalize(),
        last_name="Test",
        role=role,
        school=school,
    )


class InventoryAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.other_school = School.objects.create(name="Other High", short_name="OTHER")
        self.director = _make_user("dir", "dir@test.local", User.Role.DIRECTOR, self.school)
        self.assistant = _make_user(
            "asst", "asst@test.local", User.Role.ASSISTANT, self.school
        )
        self.parent = _make_user("par", "par@test.local", User.Role.PARENT, self.school)
        self.student_user = _make_user(
            "sam", "sam@test.local", User.Role.STUDENT, self.school
        )
        self.student = Student.objects.create(
            user=self.student_user,
            school=self.school,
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
        self.flute = EquipmentItem.objects.create(
            school=self.school, name="Yamaha Flute", category="instrument", item_type="Flute",
            serial_number="FL-001", storage_location="Band Room, Cabinet 1",
        )
        self.shako = EquipmentItem.objects.create(
            school=self.school, name="Shako — Size M", category="uniform", item_type="Shako",
            serial_number="UN-001",
        )

    # -- helpers ---------------------------------------------------------
    def _checkout_payload(self, item=None, student=None, **overrides):
        payload = {
            "equipment_item": (item or self.flute).id,
            "checked_out_to": (student or self.student).id,
            "due_back": (timezone.now() + timedelta(days=7)).isoformat(),
        }
        payload.update(overrides)
        return payload

    # -- equipment --------------------------------------------------------
    def test_equipment_requires_auth(self):
        self.assertEqual(self.client.get("/api/equipment-items/").status_code, 401)

    def test_director_can_create_equipment(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/equipment-items/",
            {"school": self.school.id, "name": "New Tuba", "category": "instrument", "item_type": "Tuba"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["current_status"], "available")

    def test_student_cannot_create_equipment(self):
        self.client.force_authenticate(self.student_user)
        resp = self.client.post(
            "/api/equipment-items/",
            {"school": self.school.id, "name": "New Tuba", "category": "instrument"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_equipment_filter_by_category_and_search(self):
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.get("/api/equipment-items/?category=uniform").data["count"], 1)
        self.assertEqual(self.client.get("/api/equipment-items/?search=Yamaha").data["count"], 1)

    # -- checkout ---------------------------------------------------------
    def test_director_can_checkout_and_status_is_derived(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post("/api/checkouts/", self._checkout_payload(), format="json")
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data["is_open"])
        self.assertEqual(resp.data["student_full_name"], "Sam Student")
        detail = self.client.get(f"/api/equipment-items/{self.flute.id}/").data
        self.assertEqual(detail["current_status"], "checked_out")
        self.assertFalse(detail["is_available"])
        self.assertIsNotNone(detail["active_checkout"])

    def test_second_open_checkout_rejected(self):
        Checkout.objects.create(
            equipment_item=self.flute,
            checked_out_to=self.student,
            checked_out_by=self.director,
        )
        self.client.force_authenticate(self.director)
        resp = self.client.post("/api/checkouts/", self._checkout_payload(student=self.other_student), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_checkout_cross_school_student_rejected(self):
        outsider = Student.objects.create(
            school=self.other_school, first_name="Out", last_name="Sider", grade=10,
            instrument="Tuba", section="Brass",
        )
        self.client.force_authenticate(self.director)
        resp = self.client.post("/api/checkouts/", self._checkout_payload(student=outsider), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_student_cannot_create_checkout(self):
        self.client.force_authenticate(self.student_user)
        resp = self.client.post("/api/checkouts/", self._checkout_payload(), format="json")
        self.assertEqual(resp.status_code, 403)

    def test_student_sees_only_own_checkouts(self):
        Checkout.objects.create(
            equipment_item=self.flute, checked_out_to=self.student, checked_out_by=self.director
        )
        Checkout.objects.create(
            equipment_item=self.shako, checked_out_to=self.other_student, checked_out_by=self.director
        )
        self.client.force_authenticate(self.student_user)
        data = self.client.get("/api/checkouts/").data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["checked_out_to"], self.student.id)

    def test_parent_sees_no_checkouts_without_guardian_link(self):
        Checkout.objects.create(
            equipment_item=self.flute, checked_out_to=self.student, checked_out_by=self.director
        )
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/checkouts/").data["count"], 0)

    def test_parent_sees_linked_child_checkouts_only(self):
        from apps.students.models import StudentGuardian

        StudentGuardian.objects.create(
            student=self.student, user=self.parent, name="Pat Parent", is_primary=True
        )
        Checkout.objects.create(
            equipment_item=self.flute, checked_out_to=self.student, checked_out_by=self.director
        )
        Checkout.objects.create(
            equipment_item=self.shako, checked_out_to=self.other_student, checked_out_by=self.director
        )
        self.client.force_authenticate(self.parent)
        data = self.client.get("/api/checkouts/").data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["checked_out_to"], self.student.id)

    def test_return_closes_checkout_and_frees_item(self):
        self.client.force_authenticate(self.director)
        created = self.client.post("/api/checkouts/", self._checkout_payload(), format="json").data
        resp = self.client.post(
            f"/api/checkouts/{created['id']}/return/",
            {"condition_in": "fair", "return_notes": "Key cap missing"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertFalse(resp.data["is_open"])
        self.assertEqual(resp.data["condition_in"], "fair")
        self.assertIsNotNone(resp.data["returned_at"])
        self.assertEqual(
            self.client.get(f"/api/equipment-items/{self.flute.id}/").data["current_status"], "available"
        )
        # Double return is a 400, not a silent no-op.
        self.assertEqual(
            self.client.post(f"/api/checkouts/{created['id']}/return/", {}, format="json").status_code,
            400,
        )
        # The item can be checked out again after return.
        self.assertEqual(
            self.client.post("/api/checkouts/", self._checkout_payload(student=self.other_student), format="json").status_code,
            201,
        )

    def test_overdue_detection(self):
        Checkout.objects.create(
            equipment_item=self.flute,
            checked_out_to=self.student,
            checked_out_by=self.director,
            checked_out_at=timezone.now() - timedelta(days=10),
            due_back=timezone.now() - timedelta(days=1),
        )
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.get("/api/checkouts/?overdue=true").data["count"], 1)
        self.assertEqual(self.client.get("/api/equipment-items/?status=overdue").data["count"], 1)
        self.assertEqual(
            self.client.get(f"/api/equipment-items/{self.flute.id}/").data["current_status"], "overdue"
        )

    def test_checkouts_are_not_editable_or_deletable(self):
        checkout = Checkout.objects.create(
            equipment_item=self.flute, checked_out_to=self.student, checked_out_by=self.director
        )
        self.client.force_authenticate(self.director)
        self.assertEqual(self.client.patch(f"/api/checkouts/{checkout.id}/", {"notes": "x"}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/checkouts/{checkout.id}/").status_code, 405)

    # -- repair tickets ---------------------------------------------------
    def test_assistant_can_create_repair_ticket_and_it_blocks_checkout(self):
        self.client.force_authenticate(self.assistant)
        resp = self.client.post(
            "/api/repair-tickets/",
            {"equipment_item": self.flute.id, "issue": "Cracked neck joint"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data["is_open"])
        self.assertEqual(
            self.client.get(f"/api/equipment-items/{self.flute.id}/").data["current_status"], "in_repair"
        )
        resp = self.client.post("/api/checkouts/", self._checkout_payload(), format="json")
        self.assertEqual(resp.status_code, 400)

    def test_resolving_repair_ticket_frees_item_and_sets_resolved_at(self):
        ticket = RepairTicket.objects.create(
            equipment_item=self.flute, reported_by=self.director, issue="Sticky low C"
        )
        self.client.force_authenticate(self.director)
        resp = self.client.patch(
            f"/api/repair-tickets/{ticket.id}/", {"status": "resolved"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data["is_open"])
        self.assertIsNotNone(resp.data["resolved_at"])
        self.assertEqual(
            self.client.get(f"/api/equipment-items/{self.flute.id}/").data["current_status"], "available"
        )
