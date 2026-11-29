from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.patients import cpf
from apps.patients.models import Patient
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


class Command(BaseCommand):
    help = "Cria usuários e pacientes fictícios para demonstração (só com DJANGO_DEBUG=1)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo só pode rodar com DJANGO_DEBUG=1.")

        for username, role, first_name, last_name in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"role": role, "first_name": first_name, "last_name": last_name},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
                self.stdout.write(f"Usuário criado: {username} ({role})")

        created_patients = 0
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
            created_patients += int(created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Pronto: {created_patients} pacientes novos. "
                f"Usuários de demo (senha {DEMO_PASSWORD}): recepcao, medico."
            )
        )
