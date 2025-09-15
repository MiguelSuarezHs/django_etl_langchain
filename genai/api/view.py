import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from ..services.agent_etl_service import AgentETL
from .serializer import AgentETLSerializer
from rest_framework.permissions import IsAuthenticated

# Configuración del logger
# Obtiene un logger con el nombre del módulo actual (__name__)
logger = logging.getLogger(__name__)

class AgentETLQueryView(APIView):
    """
    Recibe una consulta en lenguaje natural y la delega al agente de LangChain.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AgentETLSerializer
    
    def post(self, request, *args, **kwargs):
        logger.info(f"Recibida una nueva solicitud de consulta del usuario: {request.user}")
        
        serializer = self.serializer_class(data=request.data)
        
        if not serializer.is_valid():
            # Log de advertencia con los detalles de los errores de validación
            logger.warning(f"Error de validación en la solicitud: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        query = serializer.validated_data.get('user_query')

        if not query:
            logger.warning("La solicitud fue válida pero el campo 'user_query' estaba vacío.")
            return Response({"error": "La consulta ('user_query') no puede estar vacía."}, status=status.HTTP_400_BAD_REQUEST)

        logger.info(f"Consulta validada del usuario {request.user}: '{query}'")

        try:
            # Instanciar el servicio y crear el agente
            agentETL = AgentETL()
            agent_executor = agentETL.create_agent()
            
            logger.info("Invocando el agente de LangChain...")
            result = agent_executor.invoke({"input": query})
            logger.info("El agente de LangChain respondió exitosamente.")
            
            # Extraer la respuesta del agente
            response_data = result.get('output', 'No se obtuvo una respuesta clara del agente.')
            
            return Response({"response": response_data}, status=status.HTTP_200_OK)
        
        except Exception as e:
            # Log de error CRÍTICO. 
            logger.error("Error inesperado al procesar la consulta con el agente de LangChain.", exc_info=True)
            
            # Respuesta GENÉRICA para el usuario final.
            generic_response = {
                "error": "Ocurrió un error inesperado al procesar su solicitud. Por favor, intente de nuevo más tarde."
            }
            return Response(generic_response, status=status.HTTP_500_INTERNAL_SERVER_ERROR)