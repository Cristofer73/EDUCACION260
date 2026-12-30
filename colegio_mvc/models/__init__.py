from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()

# Import after creating db so model declarations can use the shared instance.
from .usuario import Rol, Usuario  # noqa: E402
