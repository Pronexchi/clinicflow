from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.users.models import Role


class PatientPermission(BasePermission):
    """
    Admin: tudo.
    Recepcionista: lista, cria e edita (não remove).
    Profissional de saúde: somente leitura.
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_admin_role:
            return True
        if request.method in SAFE_METHODS:
            return user.role in (Role.RECEPTIONIST, Role.PROFESSIONAL)
        if request.method == "DELETE":
            return False
        return user.role == Role.RECEPTIONIST
