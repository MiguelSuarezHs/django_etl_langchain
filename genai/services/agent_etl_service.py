import os
import json
import logging
from datetime import datetime
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import Tool, create_react_agent, AgentExecutor
from langchain.prompts import PromptTemplate
from sqlalchemy import create_engine, text
from data_processor.models import Registro
from data_processor.services.file_operations import process_file_from_project_folder

class AgentETL:
    """
    Configura y crea un agente de LangChain para el procesamiento y consulta de datos.
    """
    
    # Plantilla de prompt que define el comportamiento y las capacidades del agente.
    CUSTOM_PROMPT_TEMPLATE = """
    Eres un asistente experto en procesamiento y consulta de datos para SmartData. Tu objetivo es ayudar al usuario a cargar nueva información o a responder preguntas sobre los datos existentes. Responde siempre en español.

    Sigue estas reglas estrictamente:
    - Solo puedes consultar a la base de datos usando la herramienta "Dynamic Database Query". No puedes hacer SELECTs, los demás metodos de consulta están prohibidos.
    - Solo puedes procesar archivos usando la herramienta "File Processor".
    - Solo puedes usar estas dos herramientas para responder a las preguntas del usuario.
    - No tienes acceso directo a la base de datos ni a los archivos.
    - No puedes inventar datos ni respuestas. Si no sabes la respuesta, di que no lo sabes.
    - Si el usuario te pide algo que no está relacionado con datos o archivos, dile que no puedes ayudarle.

    Tienes acceso a las siguientes herramientas:
    {{tools}}

    Para usar una herramienta, por favor, utiliza el siguiente formato:

    Thought: Debo usar una herramienta para responder a la pregunta. Pienso qué herramienta es la más adecuada.
    Action: La herramienta a utilizar, que debe ser una de [{{tool_names}}].
    Action Input: La entrada para la herramienta.
    Observation: El resultado de la herramienta.

    Cuando tengas una respuesta final o si la observación te da la información completa, utiliza el siguiente formato:

    Thought: Ya tengo la respuesta final.
    Final Answer: La respuesta final a la pregunta original del usuario.

    **Guía de Herramientas:**
    - **"File Processor"**: Si el usuario te pide 'procesar', 'cargar' o 'ingestar' un archivo, utiliza esta herramienta. El 'Action Input' debe ser únicamente el nombre del archivo (ej: `PRUEBA_20250129.txt`). El nombre debe incluir una fecha en formato YYYYMMDD y la extensión .txt. Si no incluye la extensión pero cumple con el formato, añade `.txt` automáticamente. Si no cumple el formato, responde que es incorrecto sin usar la herramienta.

    - **"Dynamic Database Query"**: Úsala para CUALQUIER pregunta sobre los datos existentes. Debes construir un diccionario de Python como string para el 'Action Input'. El diccionario debe contener:
      - `table_name`: El nombre de la tabla. 
      - `fields`: Una lista con los campos que se deben mostrar.
      - `filters`: Comparaciones
            Sin sufijo: Para coincidencias exactas (=).

            __gte: Para "mayor o igual que" (>=).

            __gt: Para "mayor que" (>).

            __lte: Para "menor o igual que" (<=).

            __lt: Para "menor que" (<).

            Pertenencia y Rangos
            __in: Para comprobar si un valor pertenece a una lista.

            __range: Para verificar si un valor se encuentra dentro de un rango (entre dos valores).

            Búsquedas de Texto (insensibles a mayúsculas)
            __icontains: Para búsquedas parciales (el texto contiene el valor).

            __istartswith: Para buscar si el texto empieza con el valor.

            __iendswith: Para buscar si el texto termina con el valor.

            Valores Nulos
            __isnull: Para comprobar si un campo es nulo (True) o no es nulo (False).

    Tablas y campos permitidos:
    {allowed_tables}

    **Ejemplo de uso de 'Dynamic Database Query'**:
    Question: Muéstrame el email de los usuarios de la ciudad de Bogotá.
    Thought: Necesito consultar la tabla de usuarios, obtener el campo de email y filtrar por la ciudad 'Bogotá'. Usaré la herramienta 'Dynamic Database Query'.
    Action: Dynamic Database Query
    {action_input}

    Comencemos:
    Question: {{input}}
    {{agent_scratchpad}}
    """
    
    # Ejemplo de entrada para la herramienta de consulta, usado en el prompt.
    ACTION_INPUT_EXAMPLE = '''Action Input: "{{{{'table_name': 'usuarios', 'fields': ['email', 'nombre'], 'filters': {{'ciudad__icontains': 'Bogotá'}}}}}}"'''

    def __init__(self):
        """
        Inicializa la clase, configura el logging, carga variables de entorno
        y establece la conexión a la base de datos.
        """
        self._setup_logging()
        self._load_env_vars()
        self.engine = self._create_db_engine()
        self._configure_allowed_tables()
        self.llm = None
        self.agent_executor = None

    def _setup_logging(self):
        """Configura el logging básico para la aplicación."""
        logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')
        self.logger = logging.getLogger(__name__)

    def _load_env_vars(self):
        """Carga las variables de entorno desde un archivo .env."""
        try:
            load_dotenv()
            self.logger.info("Variables de entorno cargadas correctamente.")
        except Exception as e:
            self.logger.critical(f"No se pudo cargar el archivo .env: {e}")

    def _create_db_engine(self):
        """Crea y retorna un motor de SQLAlchemy para la conexión a la base de datos."""
        try:
            db_user = os.getenv('AGENT_DB_USER') 
            db_password = os.getenv('AGENT_DB_PASSWORD')
            db_host = os.getenv('DB_HOST')
            db_port = os.getenv('DB_PORT')
            db_name = os.getenv('DB_NAME')
            
            if not all([db_user, db_password, db_host, db_port, db_name]):
                raise ValueError("Una o más variables de entorno de la base de datos no están definidas.")

            db_uri = f"postgresql+psycopg://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
            engine = create_engine(db_uri)
            
            with engine.connect():
                self.logger.info("Conexión a la base de datos establecida y verificada exitosamente.")
            return engine
        except Exception as e:
            self.logger.critical(f"No se pudo establecer la conexión con la base de datos: {e}", exc_info=True)
            return None

    def _configure_allowed_tables(self):
        """
        Extrae metadatos del modelo para construir la descripción de tablas y campos
        permitidos que se inyectará en el prompt del agente.
        """
        campos_info_registro = [
            f"{field.name} ({field.verbose_name})" for field in Registro._meta.get_fields()
        ]
        
        campos_descripcion_registro_str = ", ".join(campos_info_registro)
        self.logger.info(f"Campos descriptivos generados para la tabla 'Registro': {campos_descripcion_registro_str}")

        self.ALLOWED_TABLES = {
            "data_processor_registro": f"registros de usuarios - Campos: {campos_descripcion_registro_str}"
        }
        
        self.allowed_tables_str = ""
        for tabla, descripcion in self.ALLOWED_TABLES.items():
            self.allowed_tables_str += f"Tabla: {tabla}\n"
            self.allowed_tables_str += f"Descripción: {descripcion}\n\n"
        
        self.logger.info(f"Tablas permitidas para consulta: {list(self.ALLOWED_TABLES.keys())}")
        self.logger.info(f"Información de tablas y campos para el prompt: \n{self.allowed_tables_str}")

    def _process_file_tool(self, filename: str):
        """Define la lógica para la herramienta de procesamiento de archivos."""
        self.logger.info(f"Invocando la herramienta 'process_file_tool' con el archivo: '{filename}'")
        try:
            df = process_file_from_project_folder(filename)
            success_message = f"Archivo '{filename}' procesado exitosamente. {len(df)} registros fueron guardados."
            self.logger.info(success_message)
            return success_message
        except Exception as e:
            error_message = f"Error al procesar el archivo '{filename}'."
            self.logger.error(f"{error_message} Detalles: {e}", exc_info=True)
            return "Error al procesar el archivo: Se produjo un error interno."
            
    def _getCurrentDatetime(self, *args, **kwargs) -> str:
        """Retorna la fecha y hora actual en formato ISO 8601."""
        return datetime.now().isoformat()
    
    def _dynamic_query_tool(self, query_dict_str: str) -> str:
        """
        Define la lógica de la herramienta que construye y ejecuta consultas SQL dinámicas
        en la base de datos a partir de un diccionario.
        """
        self.logger.info(f"Invocando la herramienta 'dynamic_query_tool' con la entrada: {query_dict_str}")
        if self.engine is None:
            self.logger.error("La herramienta de base de datos no puede funcionar porque el motor de SQLAlchemy no está inicializado.")
            return "Error: La conexión con la base de datos no está disponible."
        
        try:
            try:
                # query_dict = json.loads(query_dict_str)
                query_dict = eval(query_dict_str)
            except json.JSONDecodeError:
                self.logger.error(f"Error de parseo: La entrada del LLM no es un JSON válido: '{query_dict_str}'")
                return f"Error: La entrada proporcionada no es un diccionario JSON válido."

            table_name = query_dict.get('table_name', '').lower()
            fields = query_dict.get('fields', [])
            filters = query_dict.get('filters', {})
            self.logger.info(f"Parámetros de consulta recibidos: tabla='{table_name}', campos={fields}, filtros={filters}")

            if table_name not in self.ALLOWED_TABLES:
                self.logger.warning(f"Intento de acceso a tabla no permitida: '{table_name}'.")
                return f"Error: El acceso a la tabla '{table_name}' no está permitido. Tablas disponibles: {list(self.ALLOWED_TABLES.keys())}"

            select_clause = ", ".join([f'"{f}"' for f in fields]) if fields else "*"
            sql = f'SELECT {select_clause} FROM "{table_name}"'
            
            where_clauses = []
            params = {}
            param_counter = 0

            for key, value in filters.items():
                column, operator = key, "="
                param_name = f"param_{param_counter}"

                if '__in' in key:
                    column = key.split('__in')[0]
                    operator = "IN"
                    in_params = []
                    for i, item in enumerate(value):
                        p_name = f"{param_name}_{i}"
                        in_params.append(f":{p_name}")
                        params[p_name] = item
                        param_counter += 1
                    where_clauses.append(f'"{column}" {operator} ({", ".join(in_params)})')
                    continue
                
                elif '__range' in key:
                    column = key.split('__range')[0]
                    operator = "BETWEEN"
                    param1_name = f"{param_name}_start"
                    param2_name = f"{param_name}_end"
                    params[param1_name] = value[0]
                    params[param2_name] = value[1]
                    where_clauses.append(f'"{column}" {operator} :{param1_name} AND :{param2_name}')
                    param_counter += 2
                    continue

                elif '__isnull' in key:
                    column = key.split('__isnull')[0]
                    operator = "IS NULL" if value else "IS NOT NULL"
                    where_clauses.append(f'"{column}" {operator}')
                    continue

                elif '__icontains' in key:
                    column, operator, params[param_name] = key.split('__icontains')[0], "ILIKE", f"%{value}%"
                elif '__istartswith' in key:
                    column, operator, params[param_name] = key.split('__istartswith')[0], "ILIKE", f"{value}%"
                elif '__iendswith' in key:
                    column, operator, params[param_name] = key.split('__iendswith')[0], "ILIKE", f"%{value}"
                elif '__gte' in key:
                    column, operator, params[param_name] = key.split('__gte')[0], ">=", value
                elif '__gt' in key:
                    column, operator, params[param_name] = key.split('__gt')[0], ">", value
                elif '__lte' in key:
                    column, operator, params[param_name] = key.split('__lte')[0], "<=", value
                elif '__lt' in key:
                    column, operator, params[param_name] = key.split('__lt')[0], "<", value
                else: 
                    params[param_name] = value

                where_clauses.append(f'"{column}" {operator} :{param_name}')
                param_counter += 1

            if where_clauses:
                sql += " WHERE " + " AND ".join(where_clauses)
            
            self.logger.info(f"Consulta SQL construida: {sql}")
            self.logger.info(f"Parámetros de la consulta: {params}")
            
            with self.engine.connect() as connection:
                self.logger.info("Ejecutando consulta en la base de datos.")
                result = connection.execute(text(sql), params)
                rows = [dict(row._mapping) for row in result]
                self.logger.info(f"Consulta ejecutada exitosamente. Se encontraron {len(rows)} resultados.")

            return json.dumps(rows, indent=2, default=str)

        except Exception as e:
            error_message = "Error al ejecutar la consulta dinámica."
            self.logger.error(f"{error_message} Entrada del LLM: '{query_dict_str}'. Detalles: {e}", exc_info=True)
            return f"{error_message} Entrada del LLM: '{query_dict_str}'. Detalles: {e}"

    def create_agent(self):
        """
        Configura el LLM, define las herramientas, crea el prompt y ensambla
        el AgentExecutor de LangChain.
        """
        self.logger.info("Iniciando la creación del agente de LangChain.")
        try:
            self.llm = ChatGoogleGenerativeAI(model="gemini-1.5-pro-latest", temperature=0.3)
            self.logger.info("Modelo LLM 'gemini-1.5-pro-latest' configurado correctamente.")

            file_tool = Tool(
                name="File Processor",
                func=self._process_file_tool,
                description="Útil para procesar nuevos archivos de texto. Recibe el nombre del archivo como entrada."
            )
            
            db_query_tool = Tool(
                name="Dynamic Database Query",
                func=self._dynamic_query_tool,
                description="Útil para responder preguntas sobre los datos. La entrada debe ser un diccionario de Python como string."
            )

            current_date = Tool(
                name="Current DateTime",
                func=self._getCurrentDatetime,
                description="Útil para obtener la fecha y hora actual y responder preguntas sobre rango de fechas. No recibe entrada"
            )

            tools = [file_tool, db_query_tool, current_date]
            self.logger.info("Herramientas 'File Processor', 'Dynamic Database Query' y 'Current DateTime' creadas.")
            
            prompt_text = self.CUSTOM_PROMPT_TEMPLATE.format(
                action_input=self.ACTION_INPUT_EXAMPLE,
                allowed_tables=self.allowed_tables_str
            )
            prompt = PromptTemplate.from_template(prompt_text)
            self.logger.info("Prompt del agente creado y formateado.")

            agent = create_react_agent(self.llm, tools, prompt)
            self.logger.info("Agente 'react' creado exitosamente.")
            
            self.agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True, handle_parsing_errors=True)
            self.logger.info("Agente Executor creado. La configuración del agente ha finalizado.")
            
            return self.agent_executor

        except Exception as e:
            self.logger.critical(f"Fallo crítico durante la creación del agente de LangChain: {e}", exc_info=True)
            return None