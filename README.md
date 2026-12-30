# Sistema de Gestión Educativa

## Preparación local

1. Inicia los servicios MySQL/MariaDB desde XAMPP y las dependencias de `requirements.txt`.
2. Crea y activa un entorno virtual con `python -m venv .venv` y `source .venv/bin/activate`.
3. Instala las dependencias con `python -m pip install -r requirements.txt`.
4. Configura `.env` con `SECRET_KEY`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` y `DB_NAME`. Usa una clave aleatoria larga para `SECRET_KEY`; no la publiques ni la agregues a Git.
5. Inicia MariaDB y ejecuta la aplicación con `python colegio_mvc/app.py`.

En despliegues HTTPS, configura `COOKIE_SECURE=true`; no lo actives en HTTP local porque el navegador no enviaría la cookie de sesión.

## Base de datos y migraciones

El archivo `colegio_mvc/database/sistema_gestion_educativa.sql` contiene la estructura exportada desde XAMPP, sin datos, y usa instrucciones `DROP TABLE`/`CREATE TABLE`. Úsalo solo para preparar una base vacía; no lo importes sobre una base con datos. La migración `2026_12_30_parentesco_estudiante.sql` añade el parentesco en instalaciones previas. Las migraciones solo modifican tablas ya existentes.

Haz una copia antes de cada migración y comprueba la restauración en una base de pruebas. Para generar una copia que solicita la contraseña de MariaDB de forma interactiva:

```bash
mariadb-dump -u USUARIO -p BASE_DE_DATOS > copia.sql
```

Para restaurarla en una base preparada:

```bash
mariadb -u USUARIO -p BASE_DE_DATOS < copia.sql
```

Guarda las copias fuera del repositorio y restringe su acceso: incluyen datos personales y académicos. No pongas la contraseña directamente en el comando.

## Pruebas

Desde la carpeta `colegio_mvc`, ejecuta `python -m unittest discover -s tests`. Estas pruebas usan SQLite en memoria para comprobar inicio de sesión y autorización; no reemplazan las pruebas de integración con MariaDB.

## Estado de acceso estudiantil

El alta estudiantil crea una cuenta interna inactiva porque el formulario no recopila credenciales de acceso del estudiante. No actives estas cuentas hasta definir un procedimiento seguro para asignar y entregar credenciales; el flujo de restablecimiento/invitación no está implementado todavía.
