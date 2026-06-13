from django.contrib import admin
from django.utils.html import format_html

from .models import Attendance, ContactMessage, Lecture


class AttendanceInline(admin.TabularInline):
    model = Attendance
    extra = 0
    fields = ("student", "marked_at", "latitude", "longitude")
    readonly_fields = fields
    show_change_link = True


@admin.register(Lecture)
class LectureAdmin(admin.ModelAdmin):
    list_display = (
        "subject",
        "teacher",
        "created_at",
        "valid_until",
        "allowed_radius_meters",
        "attendance_count",
        "qr_preview",
    )
    list_filter = ("teacher", "created_at", "valid_until")
    search_fields = ("subject", "teacher__username", "teacher__email")
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "qr_preview")
    autocomplete_fields = ("teacher",)
    inlines = [AttendanceInline]

    @admin.display(description="Attendance")
    def attendance_count(self, obj):
        return obj.attendance_set.count()

    @admin.display(description="QR Code")
    def qr_preview(self, obj):
        if not obj.qr_code:
            return "Not generated"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">Open QR image</a>',
            obj.qr_code.url,
        )


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "lecture_subject",
        "lecture_teacher",
        "marked_at",
        "latitude",
        "longitude",
    )
    list_filter = ("marked_at", "lecture")
    search_fields = (
        "student__username",
        "student__email",
        "lecture__subject",
        "lecture__teacher__username",
    )
    ordering = ("-marked_at",)
    date_hierarchy = "marked_at"
    autocomplete_fields = ("student", "lecture")

    @admin.display(description="Lecture")
    def lecture_subject(self, obj):
        return obj.lecture.subject

    @admin.display(description="Teacher")
    def lecture_teacher(self, obj):
        return obj.lecture.teacher.username


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "created_at")
    list_filter = ("created_at",)
    search_fields = ("name", "email", "subject", "message")
    ordering = ("-created_at",)
