import os
import re
from datetime import datetime
import pandas as pd
import locale

# Configura el locale a español para el manejo correcto de nombres de meses y fechas.
try:
    locale.setlocale(locale.LC_TIME, 'es_ES.UTF-8')
except locale.Error:
    locale.setlocale(locale.LC_TIME, 'Spanish_Spain.1252')

class FileProcessor:
    """
    Procesa archivos de texto que combinan una estructura de ancho fijo con una
    sección final de longitud variable.
    """
    # Define los intervalos de caracteres para las columnas de ancho fijo.
    FIXED_INTERVALS = [
        (0, 10), (10, 13), (13, 28), (28, 128), (128, 143), (143, 165),
        (165, 187), (187, 201), (201, 221), (221, 226), (226, 241),
        (241, 256), (256, 271), (271, 321), (321, 371), (371, 494),
        (494, 548), (548, 568), (568, 575), (575, 615) 
    ]

    def __init__(self, file_path):
        """
        Inicializa el procesador, verificando la existencia del archivo.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"El archivo no se encontró en la ruta: {file_path}")
        self.file_path = file_path
        self.file_name = os.path.basename(file_path)

    def _clean_date_field(self, date_string):
        """
        Convierte un string de fecha a formato YYYY-MM-DD o retorna None si está vacío.
        """
        if date_string and date_string.strip():
            try:
                # Intenta parsear la fecha si viene en un formato conocido, por si acaso
                return datetime.strptime(date_string, '%Y-%m-%d').strftime('%Y-%m-%d')
            except ValueError:
                # Si no es un formato válido o ya está bien, lo dejamos, pero es mejor validar
                return date_string
        return None # Retorna None si el string está vacío o solo contiene espacios


    def _parse_flexible_part(self, segment):
        """
        Analiza el segmento de texto de longitud variable al final de cada línea
        utilizando expresiones regulares para identificar datos clave.
        """
        data = {
            'estado_debito': '', 'causal_rechazo': '', 'codigo_canal': '', 
            'descripcion_canal': '', 'codigo_estrategia': '', 'tipo_estrategia': '',
            'correo_electronico': '', 'communication_types': set()
        }
        
        # Patrón para extraer el estado y la posible causal de rechazo.
        estado_pattern = re.compile(
            r'\b(RECHAZADO|APROBADO|PENDIENTE|CANCELADO)\b\s*(.*?)(?=\s{2,}\d+\s|[\w\.\-]+@|$)'
        )
        
        # Patrón para encontrar pares de (código numérico, descripción textual).
        number_text_pattern = re.compile(
            r'\b(\d+)\b\s+(.*?)(?=\s{2,}\d+\s|\s{2,}[\w\.\-]+@|$)'
        )
        
        # Patrones para extraer el email y los tipos de comunicación.
        patterns = {
            'email': re.compile(r'([\w\.\-]+@[\w\.\-]+\.\w+)'),
            'comunicacion': re.compile(r'(Sin Informaci.n|Linea telefonica.*|WhatsApp.*|Correo electronico.*)'),
        }

        match_estado = estado_pattern.search(segment)
        if match_estado:
            status = match_estado.group(1).strip()
            data['estado_debito'] = status
            if status == 'RECHAZADO':
                data['causal_rechazo'] = match_estado.group(2).strip()

        number_text_matches = number_text_pattern.findall(segment)
        
        if len(number_text_matches) > 0:
            codigo, descripcion = number_text_matches[0]
            data['codigo_canal'] = codigo.strip()
            data['descripcion_canal'] = descripcion.strip()
        
        if len(number_text_matches) > 1:
            codigo, descripcion = number_text_matches[1]
            data['codigo_estrategia'] = codigo.strip()
            data['tipo_estrategia'] = descripcion.strip()
            
        match_email = patterns['email'].search(segment)
        if match_email:
            data['correo_electronico'] = match_email.group(1).strip()
        
        start_search_pos = match_email.end() if match_email else 0
        match_comunicacion = patterns['comunicacion'].search(segment[start_search_pos:])
        if match_comunicacion:
            comm_text = match_comunicacion.group(1).strip()
            comm_types = re.split(r'-', comm_text)
            data['communication_types'] = {ctype.strip().lower() for ctype in comm_types if ctype.strip()}
            
        return data

    def _extract_data_from_line(self, line):
        """
        Separa una línea en su parte fija y flexible, y procesa ambas.
        """
        fixed_columns = [line[start:end].strip() for start, end in self.FIXED_INTERVALS]
        flexible_part_start_index = self.FIXED_INTERVALS[-1][1]
        last_segment_content = line[flexible_part_start_index:]
        flexible_data = self._parse_flexible_part(last_segment_content)
        return fixed_columns, flexible_data

    def _get_date_from_filename(self):
        """
        Extrae la fecha del nombre del archivo usando expresiones regulares.
        """
        try:
            date_match = re.search(r'(\d{8}|\d{4}-\d{2}-\d{2})', self.file_name)
            if date_match:
                date_str = date_match.group(1).replace('-', '')
                return datetime.strptime(date_str, '%Y%m%d')
            return None
        except (IndexError, ValueError):
            return None
            
    def _determine_best_contact_channel(self, record):
        """
        Determina el mejor canal y el dato de contacto según reglas de negocio.
        """
        canales_prioridad = ['texto', 'email', 'telefono', 'whatsapp', 'fisica']
        
        mejor_canal = ''
        for canal in canales_prioridad:
            if record.get(canal) == '1':
                mejor_canal = canal
                break
        
        if not mejor_canal:
            mejor_canal = 'texto'
            
        contactar_al = ''
        
        if mejor_canal in ['texto', 'telefono', 'whatsapp']:
            if record.get('telefono_1'):
                contactar_al = record['telefono_1']
            elif record.get('telefono_2'):
                contactar_al = record['telefono_2']
            elif record.get('telefono_3'):
                contactar_al = record['telefono_3']
            elif record.get('correo_electronico'):
                mejor_canal = 'email'
                contactar_al = record['correo_electronico']

        elif mejor_canal == 'email':
            if record.get('correo_electronico'):
                contactar_al = record['correo_electronico']
            else:
                canales_fallback = ['texto', 'telefono', 'whatsapp']
                for canal in canales_fallback:
                    if record.get(canal) == '1':
                        mejor_canal = canal

                if record.get('telefono_1'):
                    contactar_al = record['telefono_1']
                elif record.get('telefono_2'):
                    contactar_al = record['telefono_2']
                elif record.get('telefono_3'):
                    contactar_al = record['telefono_3']
        
        if not contactar_al:
            mejor_canal = ''

        return mejor_canal, contactar_al
    
    def _map_raw_to_record(self, fixed_columns, flexible_data, file_date):
        """
        Mapea los datos extraídos (fijos y flexibles) a un diccionario estructurado
        con nombres de campo definidos.
        """
        get_col = lambda index, default='': fixed_columns[index] if len(fixed_columns) > index else default
        
        comm_types = flexible_data['communication_types']

        record = {
            'tipo_documento': get_col(1), 
            'documento': get_col(2), 
            'nombre': get_col(3),
            'producto': get_col(4)[:5], 
            'poliza': get_col(4)[5:], 
            'periodo': get_col(5)[:1],
            'valor_asegurado': get_col(5)[1:], 
            'valor_prima': get_col(6), 
            'doc_cobro': get_col(7),
            'fecha_ini': self._clean_date_field(get_col(8)), 
            'fecha_fin': None, 
            'dias': get_col(9) or None,
            'telefono_1': get_col(10) if len(get_col(10)) >= 7 else '', 
            'telefono_2': get_col(11) if len(get_col(11)) >= 7 else '',
            'telefono_3': get_col(12) if len(get_col(12)) >= 7 else '',
            'ciudad': get_col(13), 
            'departamento': get_col(14), 
            'fecha_venta': self._clean_date_field(get_col(15)[:10]),
            'fecha_nacimiento': self._clean_date_field(get_col(15)[10:20]), 
            'tipo_trans': get_col(15)[20:23],
            'beneficiarios': get_col(15)[23:], 
            'genero': get_col(16)[:1], 
            'sucursal': get_col(16)[1:],
            'tipo_cuenta': None, 
            'ultimos_digitos_cuenta': get_col(17),
            'entidad_bancaria': get_col(18), 'nombre_banco': get_col(19),
            # Campos extraídos de la parte flexible de la línea:
            'estado_debito': flexible_data['estado_debito'],
            'causal_rechazo': flexible_data['causal_rechazo'],
            'codigo_canal': flexible_data['codigo_canal'],
            'descripcion_canal': flexible_data['descripcion_canal'],
            'codigo_estrategia': flexible_data['codigo_estrategia'],
            'tipo_estrategia': flexible_data['tipo_estrategia'],
            'correo_electronico': flexible_data['correo_electronico'],
            'fecha_entrega_colmena': file_date.strftime('%Y-%m-%d') if file_date else None,
            'mes_a_trabajar': file_date.strftime('%B').capitalize() if file_date else None,
            'id': None,
            'nombre_db': self.file_name,
            'telefono': '1' if 'linea telefonica' in comm_types else '',
            'whatsapp': '1' if 'whatsapp' in comm_types else '',
            'texto': '1' if 'mensaje de texto' in comm_types else '',
            'email': '1' if 'correo electronico' in comm_types else '',
            'fisica': '1' if 'correspondencia fisica' in comm_types else '',
        }

        mejor_canal, contactar_al = self._determine_best_contact_channel(record)
        record['mejor_canal'] = mejor_canal
        record['contactar_al'] = contactar_al

        return record

    def process(self):
        """
        Orquesta el proceso completo: lee el archivo línea por línea,
        procesa los datos y devuelve un DataFrame de pandas.
        """
        processed_data = []
        file_date = self._get_date_from_filename()
        with open(self.file_path, 'r', encoding='utf-8') as f:
            for line in f:
                if not line.strip():
                    continue
                fixed_columns, flexible_data = self._extract_data_from_line(line)
                record = self._map_raw_to_record(fixed_columns, flexible_data, file_date)
                processed_data.append(record)
        return pd.DataFrame(processed_data)