from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("attendance", "0003_contactmessage"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="attendance",
            constraint=models.UniqueConstraint(
                fields=("student", "lecture"),
                name="unique_attendance_per_student_lecture",
            ),
        ),
    ]
