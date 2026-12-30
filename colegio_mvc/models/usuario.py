from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from . import db


class Rol(db.Model):
	__tablename__ = "roles"

	id_rol = db.Column(db.Integer, primary_key=True)
	nombre = db.Column(db.String(50), nullable=False)

	usuarios = db.relationship("Usuario", back_populates="rol")


class Usuario(UserMixin, db.Model):
	__tablename__ = "usuarios"

	id_usuario = db.Column(db.Integer, primary_key=True)
	documento = db.Column(db.String(20), nullable=False)
	nombres = db.Column(db.String(100), nullable=False)
	apellidos = db.Column(db.String(100), nullable=False)
	correo = db.Column(db.String(150), nullable=False)
	password_hash = db.Column(db.String(255), nullable=False)
	telefono = db.Column(db.String(20))
	foto_url = db.Column(db.String(255))
	id_rol = db.Column(
		db.Integer,
		db.ForeignKey("roles.id_rol", onupdate="CASCADE"),
		nullable=False,
	)
	activo = db.Column(db.Boolean, nullable=False, default=True, server_default="1")
	fecha_creacion = db.Column(
		db.DateTime,
		nullable=False,
		server_default=db.func.current_timestamp(),
	)

	rol = db.relationship("Rol", back_populates="usuarios")

	@property
	def is_active(self):
		return bool(self.activo)

	@property
	def nombre_completo(self):
		return f"{self.nombres} {self.apellidos}"

	def get_id(self):
		return str(self.id_usuario)

	def establecer_contrasena(self, contrasena):
		self.password_hash = generate_password_hash(contrasena)

	def verificar_contrasena(self, contrasena):
		return check_password_hash(self.password_hash, contrasena)
