import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

# Importa el serializer y la función de servicio
from .serializer import ProcessFileSerializer
from ..services.file_operations import process_file_from_project_folder

# Configuración del logger para este módulo
logger = logging.getLogger(__name__)

class ProcessFileView(APIView):
    """
    Vista de API para procesar un archivo de texto plano.
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request, *args, **kwargs):
        logger.info(f"Recibida solicitud para procesar archivo del usuario: {request.user}")
        
        serializer = ProcessFileSerializer(data=request.data)
        if not serializer.is_valid():
            # Log de advertencia con los detalles de los errores de validación
            logger.warning(f"Error de validación en la solicitud de procesamiento: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        filename = serializer.validated_data.get('filename')
        logger.info(f"Petición validada. Se procesará el archivo '{filename}' para el usuario {request.user}.")

        try:
            # La vista llama al servicio que contiene la lógica de negocio
            df = process_file_from_project_folder(filename)

            # Construcción de la respuesta exitosa
            response_data = {
                "message": "Archivo procesado exitosamente.",
                "registros_procesados": len(df),
                "nombre_archivo": filename
            }
            
            logger.info(f"Archivo '{filename}' procesado exitosamente. Se encontraron {len(df)} registros.")
            return Response(response_data, status=status.HTTP_200_OK)

        except ValidationError as e:
            # Error de validación de negocio (ej. formato de archivo incorrecto)
            logger.warning(f"Error de validación al procesar '{filename}': {e}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
        except FileNotFoundError:
            # Error específico cuando el archivo no existe
            error_msg = f"El archivo '{filename}' no fue encontrado en el servidor."
            logger.warning(f"Intento de acceso a archivo no existente por usuario {request.user}: '{filename}'")
            return Response({"error": error_msg}, status=status.HTTP_404_NOT_FOUND)
        
        except Exception as e:
            # Captura cualquier otra excepción no esperada (ej. IOError, errores de pandas, etc.)
            logger.error(f"Error inesperado al procesar el archivo '{filename}'.", exc_info=True)
            
            # Respuesta GENÉRICA y segura para el usuario final.
            generic_response = {
                "error": "Ocurrió un error interno al procesar el archivo. Por favor, contacte al administrador."
            }
            return Response(generic_response, status=status.HTTP_500_INTERNAL_SERVER_ERROR)