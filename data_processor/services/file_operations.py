import logging
import os

import pandas as pd
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from ..models import Registro
from .file_processor import FileProcessor

# Obtiene una instancia del logger para este módulo.
logger = logging.getLogger(__name__)


def process_file_from_project_folder(filename: str) -> pd.DataFrame:
    """
    Orquesta la validación, procesamiento y guardado de un archivo de datos.
    ...
    """
    logger.info(f"Iniciando el proceso de orquestación para el archivo: '{filename}'")
    
    # Valida que el nombre de archivo no contenga rutas (ej. ../) para evitar Path Traversal.
    safe_filename = os.path.basename(filename)
    if safe_filename != filename:
        logger.warning(f"Intento de Path Traversal detectado. Nombre de archivo rechazado: '{filename}'")
        raise ValidationError(f"Nombre de archivo no válido: '{filename}'")

    # Construye la ruta completa y segura hacia el archivo.
    file_path = os.path.join(settings.INPUT_DIR, safe_filename)
    logger.debug(f"Ruta de archivo construida: '{file_path}'")

    try:
        # Delega la lógica de lectura y parseo del archivo a la clase especializada.
        logger.info(f"Delegando el procesamiento del archivo a FileProcessor.")
        processor = FileProcessor(file_path)
        df_processed = processor.process()
        logger.info(f"Procesamiento del archivo finalizado. Se obtuvieron {len(df_processed)} registros.")

        if df_processed.empty:
            logger.warning(f"El archivo '{filename}' no contenía datos válidos o estaba vacío. Finalizando proceso.")
            return df_processed

        # Guarda los datos en las ubicaciones de destino.
        _save_dataframe_to_database(df_processed)
        _save_dataframe_to_csv(df_processed, f"processed_{safe_filename}")

        logger.info(f"Proceso para el archivo '{filename}' completado exitosamente.")
        return df_processed

    except FileNotFoundError:
        logger.error(f"El archivo especificado no fue encontrado en: '{file_path}'")
        raise
    except Exception as e:
        logger.error(f"Ocurrió un error inesperado al procesar el archivo '{filename}'.", exc_info=True)
        raise IOError(f"Ocurrió un error al procesar el contenido del archivo: {e}")


def _save_dataframe_to_database(df: pd.DataFrame):
    """
    Guarda un DataFrame en la base de datos de forma atómica y eficiente
    ...
    """
    df_for_db = df.where(pd.notna(df), None)

    registros_a_crear = [
        Registro(**row)
        for row in df_for_db.to_dict('records')
    ]
    
    if not registros_a_crear:
        logger.info("No hay registros para guardar en la base de datos.")
        return

    logger.info(f"Iniciando guardado en base de datos de {len(registros_a_crear)} registros.")
    try:
        with transaction.atomic():
            Registro.objects.bulk_create(registros_a_crear)
        logger.info(f"Se guardaron exitosamente {len(registros_a_crear)} registros en la base de datos.")
        
    except IntegrityError:
        # Log de error con traceback para diagnosticar violaciones de constraints.
        logger.error("Error de integridad al guardar en la base de datos. Verifique datos duplicados o restricciones.", exc_info=True)
        raise


def _save_dataframe_to_csv(df: pd.DataFrame, output_filename: str):
    """
    Guarda un DataFrame como un archivo CSV en un directorio de salida.
    ...
    """
    logger.info(f"Intentando guardar DataFrame como respaldo CSV con el nombre: '{output_filename}'")
    try:
        output_dir = getattr(settings, 'OUTPUT_DIR', settings.BASE_DIR)
        os.makedirs(output_dir, exist_ok=True)
        
        safe_output_filename = os.path.basename(output_filename)
        base_name, _ = os.path.splitext(safe_output_filename)
        csv_filename = f"{base_name}.csv"
        
        output_path = os.path.join(output_dir, csv_filename)
        logger.debug(f"Ruta completa para el archivo CSV de respaldo: '{output_path}'")
        
        df.to_csv(output_path, index=False)
        logger.info(f"Copia de respaldo guardada exitosamente en: {output_path}")

    except IOError:
        logger.error(f"No se pudo guardar el archivo CSV de respaldo en '{output_path}'.", exc_info=True)