from django.core.cache import cache
from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    """Verifica se a API, o Postgres e o Redis estão respondendo."""
    checks = {}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "erro"
    try:
        cache.set("health", "ok", timeout=5)
        checks["redis"] = "ok" if cache.get("health") == "ok" else "erro"
    except Exception:
        checks["redis"] = "erro"
    status = 200 if all(v == "ok" for v in checks.values()) else 503
    return Response({"status": "ok" if status == 200 else "degradado", **checks}, status=status)
