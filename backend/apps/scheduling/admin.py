from django.contrib import admin

from .models import Appointment, Professional, WorkingHours


class WorkingHoursInline(admin.TabularInline):
    model = WorkingHours
    extra = 1


@admin.register(Professional)
class ProfessionalAdmin(admin.ModelAdmin):
    list_display = ("name", "specialty", "slot_minutes", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "specialty")
    inlines = [WorkingHoursInline]


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("start", "professional", "patient", "status")
    list_filter = ("status", "professional")
    search_fields = ("patient__name", "professional__name")
    date_hierarchy = "start"
