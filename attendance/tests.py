import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Attendance, ContactMessage, Lecture
from .role_utils import ROLE_STUDENT, ROLE_TEACHER, assign_role, ensure_role_groups

TEST_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class AttendanceViewsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        ensure_role_groups()
        self.teacher = get_user_model().objects.create_user(
            username="teacher",
            password="secret123",
        )
        assign_role(self.teacher, ROLE_TEACHER)
        self.student = get_user_model().objects.create_user(
            username="student",
            password="secret123",
        )
        assign_role(self.student, ROLE_STUDENT)

    def test_register_assigns_student_role_by_default(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newstudent",
                "email": "student@example.com",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(username="newstudent")
        self.assertTrue(user.groups.filter(name=ROLE_STUDENT).exists())

    def test_register_page_hides_role_selector(self):
        response = self.client.get(reverse("register"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "name=\"role\"")
        self.assertContains(response, "Teacher accounts are created by the admin.")

    def test_login_page_mentions_admin_created_teacher_credentials(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Teachers should sign in using the credentials created by the admin.")

    def test_login_invalid_credentials_shows_clear_error_message(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.student.username, "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Please check both fields and try again.",
        )

    def test_contact_page_is_public(self):
        response = self.client.get(reverse("contact_us"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Send a message")
        self.assertContains(response, "Contact us")

    def test_home_uses_cross_origin_referrer_policy_for_map_tiles(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("Referrer-Policy"),
            "strict-origin-when-cross-origin",
        )
        self.assertContains(response, "viewport-fit=cover")

    def test_authenticated_contact_submission_is_saved(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("contact_us"),
            {
                "name": "student",
                "email": "student@example.com",
                "subject": "Need help",
                "message": "Please help with QR scanning.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Message received")
        contact_message = ContactMessage.objects.get()
        self.assertEqual(contact_message.user, self.student)
        self.assertEqual(contact_message.subject, "Need help")

    def test_teacher_can_create_lecture_and_generate_qr_code(self):
        self.client.force_login(self.teacher)

        response = self.client.post(
            reverse("create_lecture"),
            {
                "subject": "Math",
                "valid_minutes": 5,
                "latitude": 28.6139,
                "longitude": 77.2090,
                "allowed_radius_meters": 150,
            },
        )

        self.assertEqual(response.status_code, 200)
        lecture = Lecture.objects.get()
        self.assertEqual(lecture.teacher, self.teacher)
        self.assertEqual(lecture.subject, "Math")
        self.assertEqual(lecture.latitude, 28.6139)
        self.assertEqual(lecture.longitude, 77.2090)
        self.assertEqual(lecture.allowed_radius_meters, 150)
        self.assertTrue(lecture.qr_code.name.endswith(f"lecture_{lecture.id}.png"))
        self.assertTrue(Path(TEST_MEDIA_ROOT, lecture.qr_code.name).exists())
        self.assertContains(response, "QR expiry countdown")
        self.assertContains(response, "Students can scan this QR until the countdown reaches zero.")

    def test_teacher_create_lecture_page_shows_location_helper(self):
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("create_lecture"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Use my current location")
        self.assertContains(response, "Pick lecture location on the map")
        self.assertContains(response, "Preview on map")

    def test_teacher_create_lecture_invalid_submission_shows_field_errors(self):
        self.client.force_login(self.teacher)

        response = self.client.post(reverse("create_lecture"), {})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fix the highlighted fields.")
        self.assertContains(response, "Enter a lecture subject before generating the QR code.")
        self.assertContains(
            response,
            "Allow location access or click the map to choose the lecture point before generating the QR.",
        )

    def test_student_can_open_qr_scan_page(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("scan_qr"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start camera scanner")
        self.assertContains(response, "Open scanned link")
        self.assertContains(response, "Hold the QR inside this frame")
        self.assertContains(response, "Best on phone")

    def test_student_can_open_attendance_history_page(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Biology",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=lecture,
            latitude=28.6139,
            longitude=77.2090,
        )

        response = self.client.get(reverse("attendance_history"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Attendance history")
        self.assertContains(response, "Biology")

    def test_student_dashboard_shows_total_present_and_absent_percentages(self):
        self.client.force_login(self.student)
        past_lecture_present = Lecture.objects.create(
            teacher=self.teacher,
            subject="Biology",
            valid_until=timezone.now() - timezone.timedelta(minutes=15),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Lecture.objects.create(
            teacher=self.teacher,
            subject="Chemistry",
            valid_until=timezone.now() - timezone.timedelta(minutes=5),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=past_lecture_present,
            latitude=28.6139,
            longitude=77.2090,
        )

        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Total lectures")
        self.assertContains(response, "Present %")
        self.assertContains(response, "Absent %")
        self.assertContains(
            response,
            '<strong class="metric-value">2</strong>',
            html=True,
        )
        self.assertContains(response, "50%")

    def test_student_can_export_attendance_history_csv(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Chemistry",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=lecture,
            latitude=28.6139,
            longitude=77.2090,
        )

        response = self.client.get(reverse("export_attendance_history"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("my_attendance_history.csv", response["Content-Disposition"])
        self.assertContains(response, "Chemistry")

    def test_teacher_cannot_open_qr_scan_page(self):
        self.client.force_login(self.teacher)

        response = self.client.get(reverse("scan_qr"))

        self.assertEqual(response.status_code, 403)

    def test_student_cannot_open_teacher_lecture_page(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("create_lecture"))

        self.assertEqual(response.status_code, 403)

    def test_teacher_can_open_lecture_attendance_report(self):
        self.client.force_login(self.teacher)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="English",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=lecture,
            latitude=28.6139,
            longitude=77.2090,
        )

        response = self.client.get(reverse("lecture_attendance_report", args=[lecture.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Student check-ins")
        self.assertContains(response, self.student.username)

    def test_teacher_can_export_lecture_attendance_report_csv(self):
        self.client.force_login(self.teacher)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Economics",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=lecture,
            latitude=28.6139,
            longitude=77.2090,
        )

        response = self.client.get(
            reverse("export_lecture_attendance_report", args=[lecture.id])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn(
            f"lecture_{lecture.id}_attendance_report.csv",
            response["Content-Disposition"],
        )
        self.assertContains(response, "Economics")
        self.assertContains(response, self.student.username)

    def test_student_marks_attendance_when_inside_allowed_radius(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Math",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=300,
        )

        first_response = self.client.post(
            reverse("mark_attendance", args=[lecture.id]),
            {"latitude": 28.6140, "longitude": 77.2091},
        )
        second_response = self.client.post(
            reverse("mark_attendance", args=[lecture.id]),
            {"latitude": 28.6140, "longitude": 77.2091},
        )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(
            Attendance.objects.filter(student=self.student, lecture=lecture).count(),
            1,
        )
        attendance = Attendance.objects.get(student=self.student, lecture=lecture)
        self.assertEqual(attendance.latitude, 28.6140)
        self.assertEqual(attendance.longitude, 77.2091)

    def test_student_outside_allowed_radius_is_rejected(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Physics",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )

        response = self.client.post(
            reverse("mark_attendance", args=[lecture.id]),
            {"latitude": 28.7041, "longitude": 77.1025},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Location check failed")
        self.assertFalse(Attendance.objects.filter(student=self.student, lecture=lecture).exists())

    def test_mark_attendance_invalid_submission_shows_field_errors(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Geography",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )

        response = self.client.post(reverse("mark_attendance", args=[lecture.id]), {})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fix the highlighted fields.")
        self.assertContains(
            response,
            "Allow location access on your device before marking attendance, then try again.",
        )

    def test_mark_attendance_page_shows_mobile_guidance(self):
        self.client.force_login(self.student)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Civics",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )

        response = self.client.get(reverse("mark_attendance", args=[lecture.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Best on phone")
        self.assertContains(response, "one hand")

    def test_database_blocks_duplicate_attendance_for_same_student_and_lecture(self):
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="History",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )
        Attendance.objects.create(
            student=self.student,
            lecture=lecture,
            latitude=28.6139,
            longitude=77.2090,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    student=self.student,
                    lecture=lecture,
                    latitude=28.6139,
                    longitude=77.2090,
                )

    def test_teacher_cannot_mark_attendance_as_student(self):
        self.client.force_login(self.teacher)
        lecture = Lecture.objects.create(
            teacher=self.teacher,
            subject="Science",
            valid_until=self._future_time(),
            latitude=28.6139,
            longitude=77.2090,
            allowed_radius_meters=100,
        )

        response = self.client.get(reverse("mark_attendance", args=[lecture.id]))

        self.assertEqual(response.status_code, 403)

    @staticmethod
    def _future_time():
        return timezone.now() + timezone.timedelta(minutes=5)


class AttendanceAdminTests(TestCase):
    def setUp(self):
        self.superuser = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="secret123",
        )

    def test_admin_can_open_lecture_changelist(self):
        self.client.force_login(self.superuser)

        response = self.client.get(reverse("admin:attendance_lecture_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select lecture to change")

    def test_admin_can_open_attendance_changelist(self):
        self.client.force_login(self.superuser)

        response = self.client.get(reverse("admin:attendance_attendance_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select attendance to change")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class SeedDemoDataCommandTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def test_seed_demo_data_creates_demo_records(self):
        call_command("seed_demo_data")

        self.assertTrue(get_user_model().objects.filter(username="demo_teacher1").exists())
        self.assertTrue(get_user_model().objects.filter(username="demo_student1").exists())
        self.assertTrue(Lecture.objects.filter(subject="Data Structures").exists())
        self.assertTrue(Attendance.objects.filter(student__username="demo_student1").exists())
        self.assertTrue(ContactMessage.objects.filter(subject="Scanner demo question").exists())
