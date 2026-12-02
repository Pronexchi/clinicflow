from rest_framework.routers import SimpleRouter

from .views import AppointmentViewSet, ProfessionalViewSet, WorkingHoursViewSet

router = SimpleRouter()
router.register("professionals", ProfessionalViewSet, basename="professional")
router.register("working-hours", WorkingHoursViewSet, basename="working-hours")
router.register("appointments", AppointmentViewSet, basename="appointment")

urlpatterns = router.urls
