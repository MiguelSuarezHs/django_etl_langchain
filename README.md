# 🚀 Proyecto ETL con Agente de IA

Este proyecto es una solución completa para una prueba técnica que incluye:

*   **Procesamiento ETL**: Extracción, transformación y carga de datos desde archivos de texto plano.
*   **Base de Datos**: Almacenamiento de los datos procesados en PostgreSQL.
*   **API REST**: Exposición de endpoints para interactuar con los datos.
*   **Agente de IA**: Un agente conversacional construido con LangChain y Gemini para realizar consultas en lenguaje natural.

---

## 📋 Requisitos Previos

*   [Docker](https://www.docker.com/get-started)
*   [Docker Compose](https://docs.docker.com/compose/install/)
*   Python 3.11+ (solo para ejecución local)

## ⚙️ Configuración Inicial

Antes de iniciar, es crucial configurar las variables de entorno.

### 1. Crear el archivo `.env`
En la raíz del proyecto, crea una copia del archivo de ejemplo:
```bash
cp .env.example .env
```

### 2. Completar las Variables de Entorno
Abre el archivo `.env` y rellena las variables. Presta especial atención a `GOOGLE_API_KEY`.

| Variable              | Descripción                                                              |
| --------------------- | ------------------------------------------------------------------------ |
| `POSTGRES_DB`         | Nombre de la base de datos que creará Docker.                            |
| `POSTGRES_USER`       | Superusuario para la base de datos.                                      |
| `POSTGRES_PASSWORD`   | Contraseña para el superusuario.                                         |
| `DB_NAME`             | Nombre de la BD que usará Django (debe coincidir con `POSTGRES_DB`).     |
| `DB_USER`             | Usuario que usará Django (debe coincidir con `POSTGRES_USER`).           |
| `DB_PASSWORD`         | Contraseña que usará Django (debe coincidir con `POSTGRES_PASSWORD`).    |
| `DB_HOST`             | Host de la BD. **Importante:** Usa `db` si ejecutas con Docker.          |
| `DB_PORT`             | Puerto de la base de datos.                                              |
| `AGENT_DB_USER`       | Usuario de solo lectura para el agente de IA.                            |
| `AGENT_DB_PASSWORD`   | Contraseña para el usuario del agente.                                   |
| `GOOGLE_API_KEY`      | **(Requerido)** Tu clave de API de Google para el modelo Gemini.         |

---

## 🐳 Ejecución con Docker (Recomendado)
Docker simplifica el despliegue y la ejecución, gestionando la aplicación y la base de datos de forma aislada.

### 1. Levantar los Contenedores
Este comando construirá la imagen de Docker y iniciará los servicios `db` (PostgreSQL) y `backend` (Django).

```bash
docker-compose up --build
```

### 2. Ejecutar Migraciones
Abre una **nueva terminal** y ejecuta el siguiente comando para crear las tablas en la base de datos.

```bash
docker-compose exec backend python manage.py migrate
```

### 3. Crear un Superusuario
Para poder autenticarte en la API, necesitas un usuario.

```bash
docker-compose exec backend python manage.py createsuperuser
```

¡Listo! La aplicación estará disponible en http://localhost:8000.

---

## 💻 Ejecución Local (Alternativa)
Si prefieres no usar Docker, puedes ejecutar el proyecto directamente en tu máquina.

1.  **Configurar `.env`**: Asegúrate de que `DB_HOST` y `DB_PORT` apunten a tu instancia local de PostgreSQL (ej. `DB_HOST=localhost`).
2.  **Crear Entorno Virtual**:
    ```bash
    python -m venv venv
    source venv/bin/activate  # En Windows: venv\Scripts\activate
    ```
3.  **Instalar Dependencias**:
    ```bash
    pip install -r requirements.txt
    ```
4.  **Ejecutar Migraciones y Crear Superusuario**:
    ```bash
    python manage.py migrate
    python manage.py createsuperuser
    ```
5.  **Iniciar el Servidor**:
    ```bash
    python manage.py runserver
    ```

---

## ⚡️ Uso de la API
Todos los endpoints protegidos requieren un token de autenticación Bearer.

### 1. Obtener Token de Autenticación
Realiza una petición `POST` al endpoint `/auth/login/` con el email y la contraseña del superusuario.

*   **Endpoint**: `POST /auth/login/`
*   **Body**:
    ```json
    {
        "username": "tu-username",
        "password": "tu-contraseña"
    }
    ```
*   **Respuesta**:
    ```json
    {
        "refresh": "eyJhbGciOi...",
        "access": "eyJhbGciOi..."
    }
    ```
> Copia el valor de la clave `access`. Lo necesitarás para las siguientes peticiones.

### 2. Procesar un Archivo de Datos
Para procesar un archivo, este debe estar ubicado en la carpeta `input_files`.

*   **Endpoint**: `POST /api/process-file/`
*   **Headers**: `Authorization: Bearer <tu_access_token>`
*   **Body**:
    ```json
    {
        "filename": "PRUEBA_20250129.txt"
    }
    ```

### 3. Realizar Consultas al Agente de IA
Envía tus preguntas en lenguaje natural al agente para consultar los datos.

*   **Endpoint**: `POST /api/agent-etl-query/`
*   **Headers**: `Authorization: Bearer <tu_access_token>`
*   **Body**:
    ```json
    {
        "user_query": "Dime que usuarios debo contactar por mensaje de texto que sean menores de 18 años"
    }
    ```
*   **Ejemplo 2**:
    ```json
    {
        "user_query": "Muéstrame el email de los usuarios de la ciudad de Bogotá"
    }
    ```
*   **Ejemplo 3**:
    ```json
    {
        "user_query": "Procesa el siguiente archivo: PRUEBA_20250129"
    }
    ```