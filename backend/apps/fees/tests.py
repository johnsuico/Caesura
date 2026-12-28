from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.fees.models import FeeCategory, Payment, StudentFee
from apps.schools.models import School, SchoolYear
from apps.students.models import Student, StudentGuardian

User = get_user_model()


class FeeAPITests(APITestCase):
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
        self.student = Student.objects.create(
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
        StudentGuardian.objects.create(
            student=self.student,
            user=self.parent,
            name="Pat Guardian",
            relationship="mother",
            is_primary=True,
        )
        self.category = FeeCategory.objects.create(school=self.school, name="Instrument Rental")
        self.fee = StudentFee.objects.create(
            student=self.student,
            category=self.category,
            school_year=self.year,
            amount=Decimal("240.00"),
            due_date=timezone.localdate() + timedelta(days=14),
        )
        self.other_fee = StudentFee.objects.create(
            student=self.other_student,
            category=self.category,
            school_year=self.year,
            amount=Decimal("240.00"),
        )

    def test_director_can_create_fee_category(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/fee-categories/",
            {"school": self.school.id, "name": "Uniform"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)

    def test_parent_cannot_create_fee_category(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/fee-categories/",
            {"school": self.school.id, "name": "Uniform"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_unpaid_fee_derives_unpaid_status(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get(f"/api/student-fees/{self.fee.id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "unpaid")
        self.assertEqual(Decimal(resp.data["paid_amount"]), Decimal("0.00"))
        self.assertEqual(Decimal(resp.data["balance"]), Decimal("240.00"))

    def test_partial_then_paid_via_payments(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/payments/",
            {"student_fee": self.fee.id, "amount": "100.00", "method": "cash"},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.data["recorded_by"], self.director.id)
        resp = self.client.get(f"/api/student-fees/{self.fee.id}/")
        self.assertEqual(resp.data["status"], "partial")
        self.assertEqual(Decimal(resp.data["paid_amount"]), Decimal("100.00"))
        self.assertEqual(Decimal(resp.data["balance"]), Decimal("140.00"))

        resp = self.client.post(
            "/api/payments/",
            {
                "student_fee": self.fee.id,
                "amount": "140.00",
                "method": "check",
                "reference": "1042",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        resp = self.client.get(f"/api/student-fees/{self.fee.id}/")
        self.assertEqual(resp.data["status"], "paid")
        self.assertEqual(Decimal(resp.data["balance"]), Decimal("0.00"))
        self.assertEqual(Payment.objects.filter(student_fee=self.fee).count(), 2)

    def test_zero_payment_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/payments/",
            {"student_fee": self.fee.id, "amount": "0.00", "method": "cash"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_status_filter(self):
        Payment.objects.create(
            student_fee=self.other_fee,
            amount=Decimal("240.00"),
            method="card",
            recorded_by=self.director,
        )
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/student-fees/?status=unpaid")
        self.assertEqual([r["id"] for r in resp.data["results"]], [self.fee.id])
        resp = self.client.get("/api/student-fees/?status=paid")
        self.assertEqual([r["id"] for r in resp.data["results"]], [self.other_fee.id])

    def test_parent_sees_only_linked_child_fees_and_payments(self):
        Payment.objects.create(
            student_fee=self.fee, amount=Decimal("50.00"), method="cash", recorded_by=self.director
        )
        Payment.objects.create(
            student_fee=self.other_fee,
            amount=Decimal("50.00"),
            method="cash",
            recorded_by=self.director,
        )
        self.client.force_authenticate(self.parent)
        resp = self.client.get("/api/student-fees/")
        self.assertEqual([r["id"] for r in resp.data["results"]], [self.fee.id])
        resp = self.client.get("/api/payments/")
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["student_fee"], self.fee.id)

    def test_summary_aggregates_and_scopes(self):
        Payment.objects.create(
            student_fee=self.fee, amount=Decimal("240.00"), method="card", recorded_by=self.director
        )
        self.client.force_authenticate(self.director)
        resp = self.client.get(f"/api/student-fees/summary/?school_year={self.year.id}")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(Decimal(resp.data["totals"]["assessed"]), Decimal("480.00"))
        self.assertEqual(Decimal(resp.data["totals"]["paid"]), Decimal("240.00"))
        self.assertEqual(Decimal(resp.data["totals"]["balance"]), Decimal("240.00"))
        self.assertEqual(len(resp.data["by_student"]), 2)

        self.client.force_authenticate(self.parent)
        resp = self.client.get(f"/api/student-fees/summary/?school_year={self.year.id}")
        self.assertEqual(len(resp.data["by_student"]), 1)
        self.assertEqual(resp.data["by_student"][0]["student"], self.student.id)

    def test_summary_requires_school_year(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/student-fees/summary/")
        self.assertEqual(resp.status_code, 400)
