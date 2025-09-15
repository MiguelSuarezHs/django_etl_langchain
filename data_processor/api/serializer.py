from rest_framework import serializers

class ProcessFileSerializer(serializers.Serializer):
    """
    Valida que el 'filename' sea proporcionado y sea una cadena de texto.
    """
    filename = serializers.CharField(max_length=255, help_text="Nombre del archivo a procesar (ej: datos.txt)")

    # Aquí podrías añadir validaciones más complejas si fuera necesario.
    # Por ejemplo, validar que el nombre del archivo termine en .txt
    def validate_filename(self, value):
        if not value.endswith('.txt'):
            raise serializers.ValidationError("El archivo debe tener la extensión .txt")
        return value