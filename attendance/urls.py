from django.contrib.auth.views import LoginView
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path("", views.home, name="home"),
    path("contact/", views.contact_us, name="contact_us"),
    path(
        "login/",
        LoginView.as_view(
            authentication_form=LoginForm,
            template_name="attendance/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register, name="register"),
    path("scan/", views.scan_qr, name="scan_qr"),
    path("attendance/history/", views.attendance_history, name="attendance_history"),
    path(
        "attendance/history/export/",
        views.export_attendance_history,
        name="export_attendance_history",
    ),
    path("lectures/create/", views.create_lecture, name="create_lecture"),
    path(
        "lectures/<int:lecture_id>/report/",
        views.lecture_attendance_report,
        name="lecture_attendance_report",
    ),
    path(
        "lectures/<int:lecture_id>/report/export/",
        views.export_lecture_attendance_report,
        name="export_lecture_attendance_report",
    ),
    path("mark/<int:lecture_id>/", views.mark_attendance, name="mark_attendance"),
]
