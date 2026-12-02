"""Quem pode ler e escrever no prontuário.

- Profissional de saúde: lê e escreve, mas só de pacientes que têm (ou tiveram) consulta
  agendada com ele. Consulta cancelada não conta.
- Administrador: somente leitura.
- Recepcionista: sem acesso (dado clínico sensível).
"""
from rest_framework.exceptions import PermissionDenied

from apps.scheduling.models import Appointment, AppointmentStatus, Professional
from apps.users.models import Role

NO_RELATION = "Você só acessa o prontuário de pacientes com consulta agendada com você."


def _professional_with_access(user, patient):
    professional = Professional.objects.filter(user=user).first()
    has_appointment = (
        professional is not None
        and Appointment.objects.filter(
            professional=professional, patient=patient, status=AppointmentStatus.SCHEDULED
        ).exists()
    )
    if not has_appointment:
        raise PermissionDenied(NO_RELATION)
    return professional


def ensure_can_read(user, patient) -> None:
    if user.is_admin_role:
        return
    if user.role == Role.PROFESSIONAL:
        _professional_with_access(user, patient)
        return
    raise PermissionDenied("Seu perfil não tem acesso ao prontuário.")


def ensure_can_write(user, patient) -> Professional:
    if user.role != Role.PROFESSIONAL:
        raise PermissionDenied("Somente o profissional de saúde registra evoluções no prontuário.")
    return _professional_with_access(user, patient)
