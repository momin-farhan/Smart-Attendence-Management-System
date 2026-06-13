# Smart Attendance Management System

A Django-based attendance platform where teachers create time-limited QR check-ins and students mark attendance from their phones with location verification.

## Highlights

- Teacher-led lecture creation with QR code generation
- Time-limited attendance links
- Location-aware attendance validation using browser geolocation
- Student-only and teacher-only access control
- In-app mobile QR scanner
- Attendance history and CSV export
- Lecture-wise teacher reports and CSV export
- Contact form with admin review support
- Demo data command for quick project showcase

## Main Flow

1. Admin creates teacher accounts and assigns them to the `teacher` group.
2. Students register normally and are assigned the `student` role.
3. A teacher creates a lecture with subject, location, allowed radius, and QR validity time.
4. The system generates a QR code and direct attendance link.
5. A student scans the QR from a phone.
6. The app checks:
   - QR expiry time
   - duplicate attendance
   - student location
   - distance from lecture point
7. If valid, attendance is marked and saved.

## Tech Stack

- Python
- Django
- SQLite for local development
- QR generation with `qrcode`
- Image handling with `Pillow`
- WhiteNoise + Waitress for deployment support

## Project Structure

```text
smart_attendance/
|-- attendance/              # Main app: models, views, forms, templates, tests
|-- smart_attendance/        # Project settings, URLs, ASGI/WSGI
|-- manage.py
|-- requirements.txt
|-- DEPLOYMENT.md
`-- README.md
```

## Local Setup

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open:

```text
http://127.0.0.1:8000/
```

## Demo Data

Load ready-made demo teachers, students, lectures, attendance, and contact messages:

```bash
python manage.py seed_demo_data
```

Demo accounts:

- Teacher: `demo_teacher1` / `DemoPass123!`
- Teacher: `demo_teacher2` / `DemoPass123!`
- Student: `demo_student1` / `DemoPass123!`
- Student: `demo_student2` / `DemoPass123!`
- Student: `demo_student3` / `DemoPass123!`

## Useful Commands

Run checks:

```bash
python manage.py check
```

Run tests:

```bash
python manage.py test
```

Create a superuser:

```bash
python manage.py createsuperuser
```

Collect static files:

```bash
python manage.py collectstatic --noinput
```

## Core Routes

- `/` - home dashboard
- `/register/` - student registration
- `/login/` - login
- `/scan/` - in-app QR scanner
- `/lectures/create/` - teacher lecture creation
- `/mark/<lecture_id>/` - student attendance page
- `/attendance/history/` - student attendance history
- `/contact/` - contact page

## Deployment

Deployment and production-security notes are documented in:

- [DEPLOYMENT.md](./DEPLOYMENT.md)

## Notes

- Teacher accounts are created by admin, not by public signup.
- Attendance is protected by both view-level duplicate checks and a database-level unique constraint.
- Uploaded media and generated QR images are stored locally in development.
