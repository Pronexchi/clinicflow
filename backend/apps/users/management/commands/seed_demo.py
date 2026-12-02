from datetime import date, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.patients import cpf
from apps.patients.models import Patient
from apps.records import services as record_services
from apps.scheduling import services
from apps.scheduling.models import Appointment, AppointmentStatus, Professional, WorkingHours
from apps.users.models import Role, User

DEMO_PASSWORD = "clinicflow123"

DEMO_USERS = [
    ("recepcao", Role.RECEPTIONIST, "Rita", "Recepção"),
    ("medico", Role.PROFESSIONAL, "Marcos", "Almeida"),
]

DEMO_PATIENTS = [
    "Ana Beatriz Lima", "Bruno Carvalho", "Camila Rocha", "Daniel Pereira",
    "Eduarda Martins", "Felipe Souza", "Gabriela Nunes", "Heitor Ribeiro",
    "Isabela Costa", "João Pedro Alves", "Karina Teixeira", "Lucas Barbosa",
    "Mariana Freitas", "Nicolas Araújo", "Olívia Cardoso", "Paulo Henrique Dias",
    "Queila Moreira", "Rafael Mendes", "Sofia Ramos", "Thiago Gomes",
    "Ursula Pinto", "Vítor Correia", "Wanessa Lopes", "Yara Monteiro",
    "Zeca Batista",
]

MORNING = (time(8, 0), time(12, 0))
AFTERNOON = (time(14, 0), time(18, 0))

# (nome, especialidade, registro, duração, usuário de demo, {dia da semana: [janelas]})
DEMO_PROFESSIONALS = [
    ("Dr. Marcos Almeida", "Clínica geral", "CRM-CE 10001", 30, "medico",
     {day: [MORNING, AFTERNOON] for day in range(0, 5)}),
    ("Dra. Helena Prado", "Cardiologia", "CRM-CE 10002", 30, None,
     {1: [MORNING], 3: [MORNING]}),
    ("Dr. Rafael Menezes", "Dermatologia", "CRM-CE 10003", 20, None,
     {0: [(time(13, 0), time(17, 0))], 2: [(time(13, 0), time(17, 0))], 4: [(time(13, 0), time(17, 0))]}),
]


class Command(BaseCommand):
    help = "Cria usuários, pacientes, profissionais e consultas fictícios (só com DJANGO_DEBUG=1)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo só pode rodar com DJANGO_DEBUG=1.")

        users = self._create_users()
        new_patients = self._create_patients()
        professionals = self._create_professionals(users)
        booked = self._create_appointments(professionals)
        evolutions = self._create_evolutions(professionals)

        self.stdout.write(
            self.style.SUCCESS(
                f"Pronto: {new_patients} pacientes novos, {len(professionals)} profissionais "
                f"{booked} consultas e {evolutions} evoluções de prontuário novas. "
                f"Usuários de demo (senha {DEMO_PASSWORD}): recepcao, medico."
            )
        )

    def _create_users(self):
        users = {}
        for username, role, first_name, last_name in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"role": role, "first_name": first_name, "last_name": last_name},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
                self.stdout.write(f"Usuário criado: {username} ({role})")
            users[username] = user
        return users

    def _create_patients(self):
        created_total = 0
        for index, name in enumerate(DEMO_PATIENTS, start=1):
            _, created = Patient.objects.get_or_create(
                cpf=cpf.generate(index),
                defaults={
                    "name": name,
                    "birth_date": date(1955 + (index * 3) % 50, 1 + index % 12, 1 + index % 28),
                    "phone": f"(85) 9{9000 + index:04d}-{1000 + index * 13:04d}",
                    "email": f"paciente{index}@exemplo.com",
                },
            )
            created_total += int(created)
        return created_total

    def _create_professionals(self, users):
        professionals = []
        for name, specialty, registration, minutes, username, schedule in DEMO_PROFESSIONALS:
            professional, _ = Professional.objects.get_or_create(
                name=name,
                defaults={
                    "specialty": specialty,
                    "registration": registration,
                    "slot_minutes": minutes,
                    "user": users.get(username) if username else None,
                },
            )
            if not professional.working_hours.exists():
                for weekday, windows in schedule.items():
                    for start_time, end_time in windows:
                        WorkingHours.objects.create(
                            professional=professional,
                            weekday=weekday,
                            start_time=start_time,
                            end_time=end_time,
                        )
            professionals.append(professional)
        return professionals

    def _create_appointments(self, professionals):
        patients = list(Patient.objects.filter(is_active=True).order_by("id")[:12])
        if not patients:
            return 0

        today = timezone.localdate()
        booked = 0
        for offset in range(1, 8):
            day = today + timedelta(days=offset)
            for number, professional in enumerate(professionals):
                if Appointment.objects.filter(professional=professional, start__date=day).exists():
                    continue
                slots = services.free_slots(professional, day)
                for position in (0, 2):
                    if position >= len(slots):
                        continue
                    patient = patients[(offset * 3 + number * 5 + position) % len(patients)]
                    try:
                        services.book_appointment(
                            patient=patient, professional=professional, start=slots[position][0]
                        )
                        booked += 1
                    except ValidationError:
                        continue
        return booked

    def _create_evolutions(self, professionals):
        """Algumas evoluções de exemplo para os pacientes do Dr. Marcos (usuário `medico`)."""
        doctor = next((p for p in professionals if p.user_id), None)
        if doctor is None:
            return 0
        patient_ids = list(
            Appointment.objects.filter(professional=doctor, status=AppointmentStatus.SCHEDULED)
            .order_by("patient_id")
            .values_list("patient_id", flat=True)
            .distinct()[:3]
        )
        created = 0
        try:
            for patient in Patient.objects.filter(pk__in=patient_ids):
                if record_services.count_evolutions(patient.pk):
                    continue
                record_services.add_evolution(
                    patient=patient,
                    author=doctor.user,
                    professional=doctor,
                    text="Paciente em acompanhamento de rotina. Sem queixas no momento; manter conduta.",
                )
                created += 1
        except APIException:
            self.stdout.write(
                self.style.WARNING("MongoDB indisponível: evoluções de demonstração não foram criadas.")
            )
        return created
