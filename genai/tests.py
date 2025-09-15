import logging
from unittest.mock import patch
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken

# --- Configuración del Logger ---
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

User = get_user_model()

class GenaiAPITestCase(APITestCase):
    
    def setUp(self):
        """
        Configura el entorno para la prueba de la API del agente.
        Crea un usuario y genera un token JWT.
        """
        logger.info("\n=================================================")
        logger.info("INICIANDO CONFIGURACIÓN DE PRUEBA (API - GenAI)")
        logger.info("=================================================")

        self.user = User.objects.create_user(username='testuser_genai', password='testpassword123', email='test_genai@example.com')
        logger.info(f"Usuario de prueba '{self.user.username}' creado.")

        refresh = RefreshToken.for_user(self.user)
        self.token = str(refresh.access_token)
        logger.info("Token JWT generado para autenticación.")
        
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token}')
    
    # Usamos @patch para "simular" o "mockear" la respuesta del agente de LangChain.
    # Esto hace que la prueba sea rápida y no dependa de una llamada real a la API de Google,
    # lo cual es una buena práctica para pruebas unitarias de APIs.
    @patch('genai.services.agent_etl_service.AgentExecutor.invoke')
    def test_agent_etl_query_success(self, mock_invoke):
        """
        Prueba el endpoint del agente con una consulta en lenguaje natural.
        Espera una respuesta 200 OK.
        """
        logger.info("\n--- INICIANDO PRUEBA: test_agent_etl_query_success (200 OK) ---")
        
        # Configuramos el valor que retornará el 'mock' cuando sea llamado.
        mock_invoke.return_value = {'output': 'Esta es una respuesta simulada del agente.'}
        
        url = reverse('agent-etl-query')
        data = {'user_query': 'Dime los nombres de los usuarios de Bogotá'}
        
        logger.info(f"Enviando petición POST a '{url}' con la consulta: {data}")
        response = self.client.post(url, data, format='json')
        
        logger.info(f"Respuesta recibida. Código de estado: {response.status_code}")
        logger.info(f"Contenido de la respuesta: {response.data}")
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('response', response.data)
        self.assertEqual(response.data['response'], 'Esta es una respuesta simulada del agente.')
        
        logger.info("VERIFICACIÓN COMPLETA: El endpoint del agente respondió correctamente.")
        logger.info("--- PRUEBA FINALIZADA: test_agent_etl_query_success ---\n")