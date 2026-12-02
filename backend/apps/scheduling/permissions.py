from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.users.models import Role


class AdminWritesStaffReads(BasePermission):
    """Profissionais e horários de atendimento: todos leem, só o admin altera."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_admin_role


class AppointmentPermission(BasePermission):
    """Todos consultam; só admin e recepcionista agendam, remarcam e cancelam."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_admin_role or user.role == Role.RECEPTIONIST
