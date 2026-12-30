import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _database_uri():
	"""Build the SQLAlchemy URI from environment variables."""
	configured_uri = os.getenv("DATABASE_URL")
	if configured_uri:
		return configured_uri

	user = quote_plus(os.getenv("DB_USER", "root"))
	password = quote_plus(os.getenv("DB_PASSWORD", ""))
	host = os.getenv("DB_HOST", "127.0.0.1")
	port = os.getenv("DB_PORT", "3306")
	database = quote_plus(os.getenv("DB_NAME", "sistema_gestion_educativa"))
	credenciales = f"{user}:{password}" if password else user

	return f"mysql+pymysql://{credenciales}@{host}:{port}/{database}?charset=utf8mb4"


class Config:
	SECRET_KEY = os.getenv("SECRET_KEY")
	SQLALCHEMY_DATABASE_URI = _database_uri()
	SQLALCHEMY_TRACK_MODIFICATIONS = False
	SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
	SESSION_COOKIE_HTTPONLY = True
	SESSION_COOKIE_SAMESITE = "Lax"
	SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"}
	REMEMBER_COOKIE_HTTPONLY = True
	REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
