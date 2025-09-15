from rest_framework import serializers

class AgentETLSerializer(serializers.Serializer):
    """
    Valida que el 'input_text' sea proporcionado y sea una cadena de texto.
    """
    user_query = serializers.CharField(max_length=25000, help_text="Petición del usuario para el agente de LangChain")