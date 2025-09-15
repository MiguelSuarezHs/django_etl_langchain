import os
import logging
from django.test import TestCase
from data_processor.services.file_processor import FileProcessor
from django.conf import settings
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken

# --- Configuración del Logger ---
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

User = get_user_model()

class FileProcessorTestCase(TestCase):
    
    def setUp(self):
        """
        Se ejecuta antes de cada prueba para configurar el entorno.
        """
        logger.info("=================================================")
        logger.info("INICIANDO CONFIGURACIÓN DE PRUEBA (setUp)")
        logger.info("=================================================")
        
        dummy_file_path = 'dummy_PRUEBA_20250129.txt'
        logger.info(f"Creando archivo temporal: {dummy_file_path}")
        with open(dummy_file_path, 'w') as f:
            f.write('')
            
        self.processor = FileProcessor(dummy_file_path)
        os.remove(dummy_file_path)
        logger.info("Configuración completada. Instancia de FileProcessor creada.")

    def test_process_single_line_correctly(self):
        """
        Verifica que una línea completa del archivo .txt se mapea correctamente.
        """
        logger.info("\n--- INICIANDO PRUEBA: test_process_single_line_correctly ---")
        linea_de_prueba = '5         CC 1019300947     SEVILLA , YENIFER DURAN                                                                             30248422100    A36837815,1260         170999,999772         21063541      2025-01-07          -9   3015460261                                   Bogot, D.C.                                      BOGOT, D. C.                                     2025-01-071994-10-17AVIBENEFICIARIO DE LEY ,                                                                                               FCentro                                                                                                                                                                                                                                                                                                                                                                                                                      107 Hall Bancario                                                                                     14 Masivo                     jenniefersevil94@gmail.com                                                          Linea telefonica-whatsapp-Mensaje de texto-Correo electronico-Correspondencia fisica'
        logger.info("Línea de prueba cargada.")
        
        file_date = self.processor._get_date_from_filename()
        logger.info(f"Fecha extraída del nombre de archivo: {file_date.strftime('%Y-%m-%d')}")
        
        logger.info("Paso 1: Extrayendo datos de la línea (columnas fijas y parte flexible)...")
        fixed_columns, flexible_data = self.processor._extract_data_from_line(linea_de_prueba)
        logging.debug(f"Datos de columnas fijas extraídos: {fixed_columns}")
        logging.debug(f"Datos de parte flexible extraídos: {flexible_data}")
        
        logger.info("Paso 2: Mapeando datos extraídos al formato de registro final...")
        actual_record = self.processor._map_raw_to_record(fixed_columns, flexible_data, file_date)
        logging.debug(f"Registro final generado: {actual_record}")

        expected_record = {
            'tipo_documento': 'CC', 'documento': '1019300947', 'nombre': 'SEVILLA , YENIFER DURAN',
            'producto': '30248', 'poliza': '422100', 'periodo': 'A', 'valor_asegurado': '36837815,1260',
            'valor_prima': '170999,999772', 'telefono_1': '3015460261', 'correo_electronico': 'jenniefersevil94@gmail.com',
            'fecha_entrega_colmena': '2025-01-29', 'mes_a_trabajar': 'Enero', 'nombre_db': 'dummy_PRUEBA_20250129.txt',
            'telefono': '1', 'whatsapp': '1', 'texto': '1', 'email': '1', 'fisica': '1',
            'mejor_canal': 'texto', 'contactar_al': '3015460261'
        }
        logger.info("Paso 3: Verificando que los datos generados coincidan con los esperados...")
        
        for key, value in expected_record.items():
            self.assertEqual(actual_record[key], value, f"El campo '{key}' no coincide. Esperado: '{value}', Obtenido: '{actual_record[key]}'")
        
        logger.info("VERIFICACIÓN COMPLETA: El procesamiento de la línea es correcto.")
        logger.info("--- PRUEBA FINALIZADA: test_process_single_line_correctly ---\n")

    def test_determine_best_contact_channel(self):
        """
        Valida la lógica de _determine_best_contact_channel con varios escenarios.
        """
        logger.info("\n--- INICIANDO PRUEBA: test_determine_best_contact_channel ---")

        # Escenario 1
        logger.info("Escenario 1: Todos los canales disponibles. Debe elegir 'texto'.")
        record_1 = {'texto': '1', 'email': '1', 'telefono': '1', 'whatsapp': '1', 'fisica': '1', 'telefono_1': '111', 'correo_electronico': 'test@test.com'}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_1)
        self.assertEqual(mejor_canal, 'texto')
        self.assertEqual(contactar_al, '111')
        logger.info(" -> Resultado Escenario 1: CORRECTO")

        # Escenario 2
        logger.info("Escenario 2: Sin canales autorizados. Debe elegir 'texto' por defecto.")
        record_2 = {'texto': '', 'email': '', 'telefono': '', 'whatsapp': '', 'fisica': '', 'telefono_1': '222', 'correo_electronico': 'test@test.com'}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_2)
        self.assertEqual(mejor_canal, 'texto')
        self.assertEqual(contactar_al, '222')
        logger.info(" -> Resultado Escenario 2: CORRECTO")

        # Escenario 3
        logger.info("Escenario 3: Canal 'texto' sin teléfono. Debe pasar a 'email'.")
        record_3 = {'texto': '1', 'email': '1', 'telefono_1': '', 'telefono_2': '', 'telefono_3': '', 'correo_electronico': 'fallback@test.com'}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_3)
        self.assertEqual(mejor_canal, 'email')
        self.assertEqual(contactar_al, 'fallback@test.com')
        logger.info(" -> Resultado Escenario 3: CORRECTO")
        
        # Escenario 4
        logger.info("Escenario 4: Canal 'email' sin correo. Debe pasar a 'texto'.")
        record_4 = {'texto': '1', 'email': '1', 'telefono_1': '444', 'correo_electronico': ''}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_4)
        self.assertEqual(mejor_canal, 'texto')
        self.assertEqual(contactar_al, '444')
        logger.info(" -> Resultado Escenario 4: CORRECTO")

        # Escenario 5
        logger.info("Escenario 5: Sin información de contacto. Campos deben quedar vacíos.")
        record_5 = {'texto': '', 'email': '', 'telefono_1': '', 'correo_electronico': ''}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_5)
        self.assertEqual(mejor_canal, '')
        self.assertEqual(contactar_al, '')
        logger.info(" -> Resultado Escenario 5: CORRECTO")

        # Escenario 6
        logger.info("Escenario 6: Prioridad de teléfonos (debe elegir telefono_2).")
        record_6 = {'texto': '1', 'telefono_1': '', 'telefono_2': '666', 'telefono_3': '777'}
        mejor_canal, contactar_al = self.processor._determine_best_contact_channel(record_6)
        self.assertEqual(mejor_canal, 'texto')
        self.assertEqual(contactar_al, '666')
        logger.info(" -> Resultado Escenario 6: CORRECTO")
        
        logger.info("--- PRUEBA FINALIZADA: test_determine_best_contact_channel ---")

class DataProcessorAPITestCase(APITestCase):
    
    def setUp(self):
        """
        Configura el entorno para cada prueba de API.
        Crea un usuario, genera un token JWT y un archivo de prueba.
        """
        logger.info("\n=================================================")
        logger.info("INICIANDO CONFIGURACIÓN DE PRUEBA (API - DataProcessor)")
        logger.info("=================================================")

        # 1. Crear un usuario de prueba
        self.user = User.objects.create_user(username='testuser', password='testpassword123', email='test@example.com')
        logger.info(f"Usuario de prueba '{self.user.username}' creado.")

        # 2. Generar un token JWT para el usuario
        refresh = RefreshToken.for_user(self.user)
        self.token = str(refresh.access_token)
        logger.info("Token JWT generado para autenticación.")
        
        # 3. Autenticar el cliente de pruebas
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token}')
        
        # 4. Crear un archivo de prueba en el directorio de entrada
        self.test_filename = "PRUEBA_20250914.txt"
        self.test_filepath = os.path.join(settings.INPUT_DIR, self.test_filename)
        os.makedirs(settings.INPUT_DIR, exist_ok=True) # Asegura que el directorio exista
        with open(self.test_filepath, 'w') as f:
            f.write('CC 12345678     TEST USER...') # Contenido mínimo para que el archivo no esté vacío
        logger.info(f"Archivo de prueba '{self.test_filename}' creado en '{self.test_filepath}'.")

    def tearDown(self):
        """
        Limpia el entorno después de cada prueba.
        """
        if os.path.exists(self.test_filepath):
            os.remove(self.test_filepath)
            logger.info(f"Archivo de prueba '{self.test_filename}' eliminado.")
        logger.info("Limpieza finalizada.")


    def test_process_file_success(self):
        """
        Prueba el endpoint de procesamiento de archivos con un archivo existente.
        Espera una respuesta 200 OK.
        """
        logger.info("\n--- INICIANDO PRUEBA: test_process_file_success (200 OK) ---")
        
        # Obtenemos la URL del endpoint usando su nombre para evitar hardcodearla
        url = reverse('process-file')
        data = {'filename': self.test_filename}
        
        logger.info(f"Enviando petición POST a '{url}' con los datos: {data}")
        response = self.client.post(url, data, format='json')
        
        logger.info(f"Respuesta recibida. Código de estado: {response.status_code}")
        logger.info(f"Contenido de la respuesta: {response.data}")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('registros_procesados', response.data)
        logger.info("VERIFICACIÓN COMPLETA: El endpoint respondió correctamente.")
        logger.info("--- PRUEBA FINALIZADA: test_process_file_success ---\n")

    def test_process_file_not_found(self):
        """
        Prueba el endpoint de procesamiento con un archivo que no existe.
        Espera una respuesta 404 Not Found.
        """
        logger.info("\n--- INICIANDO PRUEBA: test_process_file_not_found (404 Not Found) ---")
        
        url = reverse('process-file')
        non_existent_file = 'archivo_que_no_existe_20250101.txt'
        data = {'filename': non_existent_file}
        
        logger.info(f"Enviando petición POST a '{url}' con un archivo inexistente: {data}")
        response = self.client.post(url, data, format='json')

        logger.info(f"Respuesta recibida. Código de estado: {response.status_code}")
        logger.info(f"Contenido de la respuesta: {response.data}")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertIn('error', response.data)
        logger.info("VERIFICACIÓN COMPLETA: El endpoint manejó el error de archivo no encontrado correctamente.")
        logger.info("--- PRUEBA FINALIZADA: test_process_file_not_found ---\n")