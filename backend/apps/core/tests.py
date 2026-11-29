import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_endpoint_responde(client):
    response = client.get(reverse("health"))
    assert response.status_code in (200, 503)
    assert "status" in response.json()
