
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# Carga las variables de configuración del archivo .env.
load_dotenv()

# Obtiene los datos de conexión desde las variables de entorno.
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Comprueba que estén configurados todos los datos necesarios.
if not all([DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD]):
    raise ValueError(
        "Faltan variables de conexión a PostgreSQL en el archivo .env."
    )

# Construye la URL de conexión utilizando PostgreSQL y psycopg.
# URL.create permite manejar correctamente caracteres especiales
# en el nombre de usuario y la contraseña.
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME,
)

# Crea el motor de SQLAlchemy y comprueba que las conexiones
# sigan activas antes de reutilizarlas.
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)
