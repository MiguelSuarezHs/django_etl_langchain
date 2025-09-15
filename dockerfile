FROM python:3.11-slim

# 2. Establecer variables de entorno para Python.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Instala los paquetes de locales y genera el de español.
RUN apt-get update && apt-get install -y locales && \
    sed -i -e 's/# es_ES.UTF-8 UTF-8/es_ES.UTF-8 UTF-8/' /etc/locale.gen && \
    locale-gen

# Configura las variables de entorno para el idioma.
ENV LANG=es_ES.UTF-8
ENV LANGUAGE=es_ES:es
ENV LC_ALL=es_ES.UTF-8

# 3. Establecer el directorio de trabajo dentro del contenedor.
WORKDIR /app

# 4. Copiar e instalar las dependencias.
COPY requirements.txt .
RUN pip install -r requirements.txt

# 5. Copiar todo el código del proyecto al contenedor.
COPY . .

# 6. El puerto que la aplicación escuchará (informativo).
EXPOSE 8000
