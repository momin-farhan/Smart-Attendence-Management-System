import csv
from datetime import timedelta
from functools import wraps
from io import BytesIO
from math import atan2, cos, radians, sin, sqrt

import qrcode
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.files.base import ContentFile
from django.db import IntegrityError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import AttendanceLocationForm, ContactForm, LectureForm, RegisterForm
from .models import Attendance, ContactMessage, Lecture
from .role_utils import (
    ROLE_STUDENT,
    ROLE_TEACHER,
    assign_role,
    get_user_role,
    user_has_role,
)


def role_required(role_name):
    def decorator(view_func):
        @login_required(login_url="login")
        @wraps(view_func)
        def wrapped_view(request, *args, **kwargs):
            if not user_has_role(request.user, role_name):
                raise PermissionDenied("You do not have access to this page.")
            return view_func(request, *args, **kwargs)

        return wrapped_view

    return decorator


def _distance_meters(origin_lat, origin_lng, target_lat, target_lng):
    earth_radius_meters = 6371000
    lat_delta = radians(target_lat - origin_lat)
    lng_delta = radians(target_lng - origin_lng)
    origin_lat_radians = radians(origin_lat)
    target_lat_radians = radians(target_lat)

    haversine = (
        sin(lat_delta / 2) ** 2
        + cos(origin_lat_radians)
        * cos(target_lat_radians)
        * sin(lng_delta / 2) ** 2
    )
    arc = 2 * atan2(sqrt(haversine), sqrt(1 - haversine))
    return earth_radius_meters * arc


def _save_qr_code(lecture, qr_url):
    img = qrcode.make(qr_url)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    lecture.qr_code.save(
        f"lecture_{lecture.id}.png",
        ContentFile(buffer.getvalue()),
        save=True,
    )


def _teacher_lecture_queryset(user):
    return (
        Lecture.objects.filter(teacher=user)
        .annotate(attendance_count=Count("attendance"))
        .order_by("-created_at")
    )


def _student_attendance_queryset(user):
    return (
        Attendance.objects.filter(student=user)
        .select_related("lecture", "lecture__teacher")
        .order_by("-marked_at")
    )


def _csv_response(filename):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def home(request):
    role = get_user_role(request.user)
    context = {"role": role}

    if role == ROLE_TEACHER:
        teacher_lectures = _teacher_lecture_queryset(request.user)
        context["lectures"] = teacher_lectures[:10]
        context["lecture_count"] = teacher_lectures.count()
        context["active_lecture_count"] = teacher_lectures.filter(
            valid_until__gt=timezone.now()
        ).count()
    elif role == ROLE_STUDENT:
        student_attendance = _student_attendance_queryset(request.user)
        attendance_count = student_attendance.count()
        total_lectures = Lecture.objects.filter(
            Q(valid_until__lte=timezone.now()) | Q(attendance__student=request.user)
        ).distinct().count()
        absent_count = max(total_lectures - attendance_count, 0)

        context["attendance_records"] = student_attendance[:10]
        context["attendance_count"] = attendance_count
        context["teacher_count"] = (
            student_attendance.values("lecture__teacher").distinct().count()
        )
        context["total_lectures"] = total_lectures
        context["present_percentage"] = (
            round((attendance_count / total_lectures) * 100) if total_lectures else 0
        )
        context["absent_percentage"] = (
            round((absent_count / total_lectures) * 100) if total_lectures else 0
        )

    return render(request, "attendance/home.html", context)


def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            assign_role(user, ROLE_STUDENT)
            login(request, user)
            return redirect("home")
    else:
        form = RegisterForm()

    return render(request, "attendance/register.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("home")


def contact_us(request):
    role = get_user_role(request.user)
    submitted = False

    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            contact_message = form.save(commit=False)
            if request.user.is_authenticated:
                contact_message.user = request.user
            contact_message.save()
            submitted = True
            initial = {}
            if request.user.is_authenticated:
                initial = {
                    "name": request.user.username,
                    "email": request.user.email,
                }
            form = ContactForm(initial=initial)
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                "name": request.user.username,
                "email": request.user.email,
            }
        form = ContactForm(initial=initial)

    return render(
        request,
        "attendance/contact_us.html",
        {"form": form, "role": role, "submitted": submitted},
    )


@role_required(ROLE_STUDENT)
def scan_qr(request):
    return render(
        request,
        "attendance/scan_qr.html",
        {"role": get_user_role(request.user)},
    )


@role_required(ROLE_STUDENT)
def attendance_history(request):
    attendance_records = _student_attendance_queryset(request.user)
    return render(
        request,
        "attendance/attendance_history.html",
        {
            "attendance_records": attendance_records,
            "attendance_count": attendance_records.count(),
            "role": get_user_role(request.user),
        },
    )


@role_required(ROLE_STUDENT)
def export_attendance_history(request):
    attendance_records = _student_attendance_queryset(request.user)
    response = _csv_response("my_attendance_history.csv")
    writer = csv.writer(response)
    writer.writerow(
        [
            "Subject",
            "Teacher",
            "Marked At",
            "Student Latitude",
            "Student Longitude",
            "Lecture Valid Until",
        ]
    )
    for record in attendance_records:
        writer.writerow(
            [
                record.lecture.subject,
                record.lecture.teacher.username,
                record.marked_at.isoformat(),
                record.latitude,
                record.longitude,
                record.lecture.valid_until.isoformat(),
            ]
        )
    return response


@role_required(ROLE_TEACHER)
def create_lecture(request):
    if request.method == "POST":
        form = LectureForm(request.POST)
        if form.is_valid():
            lecture = form.save(commit=False)
            lecture.teacher = request.user
            lecture.valid_until = timezone.now() + timedelta(
                minutes=form.cleaned_data["valid_minutes"]
            )
            lecture.save()

            qr_url = request.build_absolute_uri(
                reverse("mark_attendance", args=[lecture.id])
            )
            _save_qr_code(lecture, qr_url)

            return render(
                request,
                "attendance/qr.html",
                {"lecture": lecture, "qr_url": qr_url, "role": get_user_role(request.user)},
            )
    else:
        form = LectureForm()

    return render(
        request,
        "attendance/create_lecture.html",
        {"form": form, "role": get_user_role(request.user)},
    )


@role_required(ROLE_TEACHER)
def lecture_attendance_report(request, lecture_id):
    lecture = get_object_or_404(_teacher_lecture_queryset(request.user), pk=lecture_id)
    attendance_records = lecture.attendance_set.select_related("student").order_by("-marked_at")
    return render(
        request,
        "attendance/lecture_report.html",
        {
            "lecture": lecture,
            "attendance_records": attendance_records,
            "attendance_count": attendance_records.count(),
            "role": get_user_role(request.user),
        },
    )


@role_required(ROLE_TEACHER)
def export_lecture_attendance_report(request, lecture_id):
    lecture = get_object_or_404(Lecture, pk=lecture_id, teacher=request.user)
    attendance_records = lecture.attendance_set.select_related("student").order_by("-marked_at")
    response = _csv_response(f"lecture_{lecture.id}_attendance_report.csv")
    writer = csv.writer(response)
    writer.writerow(
        [
            "Lecture",
            "Teacher",
            "Student Username",
            "Student Email",
            "Marked At",
            "Student Latitude",
            "Student Longitude",
            "Lecture Latitude",
            "Lecture Longitude",
            "Allowed Radius (m)",
            "Valid Until",
        ]
    )
    for record in attendance_records:
        writer.writerow(
            [
                lecture.subject,
                lecture.teacher.username,
                record.student.username,
                record.student.email,
                record.marked_at.isoformat(),
                record.latitude,
                record.longitude,
                lecture.latitude,
                lecture.longitude,
                lecture.allowed_radius_meters,
                lecture.valid_until.isoformat(),
            ]
        )
    return response


@role_required(ROLE_STUDENT)
def mark_attendance(request, lecture_id):
    lecture = get_object_or_404(Lecture, pk=lecture_id)
    existing_attendance = Attendance.objects.filter(
        student=request.user,
        lecture=lecture,
    ).first()

    if timezone.now() > lecture.valid_until:
        return render(
            request,
            "attendance/attendance_result.html",
            {"lecture": lecture, "status": "expired", "role": get_user_role(request.user)},
        )

    if not all(
        value is not None
        for value in (lecture.latitude, lecture.longitude, lecture.allowed_radius_meters)
    ):
        return render(
            request,
            "attendance/attendance_result.html",
            {
                "lecture": lecture,
                "status": "location_not_configured",
                "role": get_user_role(request.user),
            },
        )

    if existing_attendance:
        return render(
            request,
            "attendance/attendance_result.html",
            {
                "lecture": lecture,
                "status": "already_marked",
                "attendance": existing_attendance,
                "role": get_user_role(request.user),
            },
        )

    if request.method == "POST":
        form = AttendanceLocationForm(request.POST)
        if form.is_valid():
            student_latitude = form.cleaned_data["latitude"]
            student_longitude = form.cleaned_data["longitude"]
            distance_meters = _distance_meters(
                lecture.latitude,
                lecture.longitude,
                student_latitude,
                student_longitude,
            )

            if distance_meters > lecture.allowed_radius_meters:
                return render(
                    request,
                    "attendance/attendance_result.html",
                    {
                        "lecture": lecture,
                        "status": "outside_range",
                        "distance_meters": round(distance_meters, 2),
                        "role": get_user_role(request.user),
                    },
                )

            try:
                attendance = Attendance.objects.create(
                    student=request.user,
                    lecture=lecture,
                    latitude=student_latitude,
                    longitude=student_longitude,
                )
                status = "marked"
            except IntegrityError:
                attendance = Attendance.objects.filter(
                    student=request.user,
                    lecture=lecture,
                ).first()
                if attendance is None:
                    raise
                status = "already_marked"

            return render(
                request,
                "attendance/attendance_result.html",
                {
                    "lecture": lecture,
                    "status": status,
                    "attendance": attendance,
                    "distance_meters": round(distance_meters, 2),
                    "role": get_user_role(request.user),
                },
            )
    else:
        form = AttendanceLocationForm()

    return render(
        request,
        "attendance/mark_attendance.html",
        {"lecture": lecture, "form": form, "role": get_user_role(request.user)},
    )
