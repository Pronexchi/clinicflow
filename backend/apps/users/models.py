from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Administrador"
    RECEPTIONIST = "receptionist", "Recepcionista"
    PROFESSIONAL = "professional", "Profissional de saúde"


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # Quem é criado pelo createsuperuser já nasce com o perfil de administrador.
        extra_fields.setdefault("role", Role.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    role = models.CharField(
        "perfil", max_length=20, choices=Role.choices, default=Role.RECEPTIONIST
    )

    objects = UserManager()

    @property
    def is_admin_role(self) -> bool:
        return self.is_superuser or self.role == Role.ADMIN
