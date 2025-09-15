-- ########## ROL DE CARGA DE DATOS (LECTURA Y ESCRITURA) ##########

-- 1. Crear el rol 'loader_user' con su contraseña.
CREATE ROLE loader_user WITH LOGIN PASSWORD '12345678';

-- 2. Conceder permiso para conectarse a la base de datos específica.
GRANT CONNECT ON DATABASE smartdata_db TO loader_user;

-- 3. Conceder permiso para usar el esquema 'public'.
GRANT USAGE ON SCHEMA public TO loader_user;

-- 4. Otorgar todos los permisos necesarios (SELECT, INSERT, UPDATE, DELETE) para las tablas existentes.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO loader_user;

-- 5. Asegurar que las futuras tablas creadas también tengan estos permisos.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO loader_user;

-- 6. Otorgar permisos sobre las secuencias (necesario para las claves primarias autoincrementales).
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO loader_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE ON SEQUENCES TO loader_user;


-- ########## ROL DEL AGENTE IA (SOLO LECTURA) ##########

-- 1. Crear el rol 'agent_user' con su contraseña.
CREATE ROLE agent_user WITH LOGIN PASSWORD '12345678';

-- 2. Conceder permiso para conectarse a la base de datos.
GRANT CONNECT ON DATABASE smartdata_db TO agent_user;

-- 3. Conceder permiso para usar el esquema 'public'.
GRANT USAGE ON SCHEMA public TO agent_user;

-- 4. Otorgar permiso de solo lectura (SELECT) para todas las tablas existentes.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_user;

-- 5. Asegurar que las futuras tablas también sean de solo lectura para este rol.
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO agent_user;