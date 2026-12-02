from rest_framework import serializers


class EvolutionCreateSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=5000)
    # Consulta à qual a evolução se refere (opcional).
    appointment = serializers.IntegerField(required=False, allow_null=True, min_value=1)
