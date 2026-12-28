"""Role-based read scoping shared by every app that exposes student data.

Staff (director / assistant) see everything. Students see only themselves.
Parents see only the students linked to them through a ``StudentGuardian``
row whose ``user`` is their account (see DECISIONS D13 / D17). Every other
role sees nothing. Returns ``None`` for unrestricted (staff), otherwise a
set of student primary keys to filter by.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist


def visible_student_ids(user):
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    if user.is_assistant_or_above:
        return None
    if user.role == get_user_model().Role.STUDENT:
        try:
            return {user.student_profile.pk}
        except ObjectDoesNotExist:
            return set()
    if user.role == get_user_model().Role.PARENT:
        from apps.students.models import StudentGuardian

        return set(StudentGuardian.objects.filter(user=user).values_list("student_id", flat=True))
    return set()


def is_staff(user):
    return bool(user and getattr(user, "is_authenticated", False) and user.is_assistant_or_above)
