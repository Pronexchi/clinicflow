from django.contrib import admin

from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("name", "cpf", "birth_date", "phone", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "cpf", "phone", "email")
