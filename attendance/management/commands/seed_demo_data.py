from datetime import timedelta
from io import BytesIO

import qrcode
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from attendance.models import Attendance, ContactMessage, Lecture
from attendance.role_utils import ROLE_STUDENT, ROLE_TEACHER, assign_role, ensure_role_groups


DEMO_PASSWORD = "DemoPass123!"
DEMO_BASE_URL = "http://127.0.0.1:8000"


class Command(BaseCommand):
    help = "Create or refresh demo users, lectures, attendance, and contact messages."

    def handle(self, *args, **options):
        ensure_role_groups()
        User = get_user_model()
        now = timezone.now()

        teacher_specs = [
            {
                "username": "demo_teacher1",
                "email": "teacher1@demo.local",
                "first_name": "Anita",
                "last_name": "Sharma",
            },
            {
                "username": "demo_teacher2",
                "email": "teacher2@demo.local",
                "first_name": "Rahul",
                "last_name": "Mehta",
            },
        ]
        student_specs = [
            {
                "username": "demo_student1",
                "email": "student1@demo.local",
                "first_name": "Aarav",
                "last_name": "Patel",
            },
            {
                "username": "demo_student2",
                "email": "student2@demo.local",
                "first_name": "Diya",
                "last_name": "Singh",
            },
            {
                "username": "demo_student3",
                "email": "student3@demo.local",
                "first_name": "Kabir",
                "last_name": "Verma",
            },
        ]

        lecture_specs = [
            {
                "teacher": "demo_teacher1",
                "subject": "Data Structures",
                "created_at": now - timedelta(hours=6),
                "valid_until": now - timedelta(hours=4, minutes=45),
                "latitude": 28.6139,
                "longitude": 77.2090,
                "allowed_radius_meters": 120,
                "attendees": ["demo_student1", "demo_student2"],
                "attendance_minutes_after_create": 20,
            },
            {
                "teacher": "demo_teacher1",
                "subject": "Python Lab",
                "created_at": now - timedelta(days=1, hours=2),
                "valid_until": now - timedelta(days=1, hours=1, minutes=40),
                "latitude": 28.6142,
                "longitude": 77.2088,
                "allowed_radius_meters": 150,
                "attendees": ["demo_student1", "demo_student3"],
                "attendance_minutes_after_create": 25,
            },
            {
                "teacher": "demo_teacher2",
                "subject": "Database Systems",
                "created_at": now - timedelta(days=2, hours=1),
                "valid_until": now - timedelta(days=2, minutes=35),
                "latitude": 28.6129,
                "longitude": 77.2105,
                "allowed_radius_meters": 100,
                "attendees": ["demo_student2"],
                "attendance_minutes_after_create": 18,
            },
            {
                "teacher": "demo_teacher2",
                "subject": "Operating Systems",
                "created_at": now - timedelta(minutes=15),
                "valid_until": now + timedelta(minutes=105),
                "latitude": 28.6134,
                "longitude": 77.2085,
                "allowed_radius_meters": 90,
                "attendees": ["demo_student1"],
                "attendance_minutes_after_create": 8,
            },
            {
                "teacher": "demo_teacher1",
                "subject": "Computer Networks",
                "created_at": now - timedelta(minutes=10),
                "valid_until": now + timedelta(minutes=110),
                "latitude": 28.6146,
                "longitude": 77.2096,
                "allowed_radius_meters": 110,
                "attendees": [],
                "attendance_minutes_after_create": 0,
            },
        ]

        contact_specs = [
            {
                "user": "demo_student1",
                "name": "Aarav Patel",
                "email": "student1@demo.local",
                "subject": "Scanner demo question",
                "message": "Testing the QR scanner flow on mobile for the demo setup.",
                "created_at": now - timedelta(hours=3),
            },
            {
                "user": "demo_student2",
                "name": "Diya Singh",
                "email": "student2@demo.local",
                "subject": "Attendance report check",
                "message": "Verifying that attendance history and exports are showing correctly.",
                "created_at": now - timedelta(hours=1, minutes=30),
            },
        ]

        with transaction.atomic():
            teachers = self._sync_users(User, teacher_specs, ROLE_TEACHER)
            students = self._sync_users(User, student_specs, ROLE_STUDENT)
            lectures = self._sync_lectures(lecture_specs, teachers)
            attendance_count = self._sync_attendance(lecture_specs, lectures, students)
            contact_count = self._sync_contacts(contact_specs, students)

        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
        self.stdout.write("Teachers:")
        for username in teachers:
            self.stdout.write(f"  - {username} / {DEMO_PASSWORD}")
        self.stdout.write("Students:")
        for username in students:
            self.stdout.write(f"  - {username} / {DEMO_PASSWORD}")
        self.stdout.write(
            f"Created or refreshed {len(lectures)} lectures, {attendance_count} attendance records, and {contact_count} contact messages."
        )

    def _sync_users(self, User, specs, role_name):
        users = {}
        for spec in specs:
            user, _ = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "first_name": spec["first_name"],
                    "last_name": spec["last_name"],
                },
            )
            user.email = spec["email"]
            user.first_name = spec["first_name"]
            user.last_name = spec["last_name"]
            user.is_active = True
            user.set_password(DEMO_PASSWORD)
            user.save()
            assign_role(user, role_name)
            users[user.username] = user
        return users

    def _sync_lectures(self, specs, teachers):
        lectures = {}
        for spec in specs:
            lecture, _ = Lecture.objects.update_or_create(
                teacher=teachers[spec["teacher"]],
                subject=spec["subject"],
                defaults={
                    "valid_until": spec["valid_until"],
                    "latitude": spec["latitude"],
                    "longitude": spec["longitude"],
                    "allowed_radius_meters": spec["allowed_radius_meters"],
                },
            )
            Lecture.objects.filter(pk=lecture.pk).update(created_at=spec["created_at"])
            lecture.refresh_from_db()
            self._save_qr_code(lecture)
            lectures[(spec["teacher"], spec["subject"])] = lecture
        return lectures

    def _sync_attendance(self, lecture_specs, lectures, students):
        expected_pairs = set()
        count = 0

        for spec in lecture_specs:
            lecture = lectures[(spec["teacher"], spec["subject"])]
            for index, student_username in enumerate(spec["attendees"]):
                expected_pairs.add((students[student_username].pk, lecture.pk))
                latitude = round(spec["latitude"] + 0.0001 * (index + 1), 7)
                longitude = round(spec["longitude"] + 0.0001 * (index + 1), 7)
                attendance, _ = Attendance.objects.update_or_create(
                    student=students[student_username],
                    lecture=lecture,
                    defaults={
                        "latitude": latitude,
                        "longitude": longitude,
                    },
                )
                marked_at = spec["created_at"] + timedelta(
                    minutes=spec["attendance_minutes_after_create"] + index
                )
                Attendance.objects.filter(pk=attendance.pk).update(marked_at=marked_at)
                count += 1

        stale_demo_attendance = Attendance.objects.filter(
            lecture_id__in=[lecture.pk for lecture in lectures.values()],
            student__username__startswith="demo_",
        )
        for attendance in stale_demo_attendance:
            if (attendance.student_id, attendance.lecture_id) not in expected_pairs:
                attendance.delete()

        return count

    def _sync_contacts(self, specs, students):
        usernames = [spec["user"] for spec in specs]
        ContactMessage.objects.filter(user__username__in=usernames).delete()

        for spec in specs:
            message = ContactMessage.objects.create(
                user=students[spec["user"]],
                name=spec["name"],
                email=spec["email"],
                subject=spec["subject"],
                message=spec["message"],
            )
            ContactMessage.objects.filter(pk=message.pk).update(created_at=spec["created_at"])

        return len(specs)

    def _save_qr_code(self, lecture):
        qr_url = f"{DEMO_BASE_URL}/mark/{lecture.pk}/"
        image = qrcode.make(qr_url)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        if lecture.qr_code:
            lecture.qr_code.delete(save=False)
        lecture.qr_code.save(
            f"lecture_{lecture.pk}.png",
            ContentFile(buffer.getvalue()),
            save=True,
        )
