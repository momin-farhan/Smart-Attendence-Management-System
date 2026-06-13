from django.contrib.auth.models import Group

ROLE_TEACHER = "teacher"
ROLE_STUDENT = "student"
ROLE_CHOICES = (
    (ROLE_TEACHER, "Teacher"),
    (ROLE_STUDENT, "Student"),
)


def ensure_role_groups():
    groups = {}
    for role_name, _ in ROLE_CHOICES:
        groups[role_name], _ = Group.objects.get_or_create(name=role_name)
    return groups


def assign_role(user, role_name):
    groups = ensure_role_groups()
    user.groups.clear()
    user.groups.add(groups[role_name])


def get_user_role(user):
    if not user.is_authenticated:
        return None

    for role_name, _ in ROLE_CHOICES:
        if user.groups.filter(name=role_name).exists():
            return role_name
    return None


def user_has_role(user, role_name):
    return get_user_role(user) == role_name
