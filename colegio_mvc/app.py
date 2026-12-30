import click
from flask import Flask, redirect, url_for
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import or_

from config import Config
from models import Rol, Usuario, db


login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def cargar_usuario(id_usuario):
	try:
		identificador = int(id_usuario)
	except (TypeError, ValueError):
		return None
	return db.session.get(Usuario, identificador)


def create_app(config_class=Config, test_config=None):
	app = Flask(__name__, template_folder="views", static_folder="static")
	app.config.from_object(config_class)
	if test_config:
		app.config.update(test_config)
	if not app.config.get("SECRET_KEY"):
		raise RuntimeError("Configura SECRET_KEY en el archivo .env antes de iniciar la aplicación.")

	db.init_app(app)
	login_manager.init_app(app)
	csrf.init_app(app)
	login_manager.login_view = "auth.login"
	login_manager.login_message = "Inicia sesión para continuar."
	login_manager.login_message_category = "warning"

	from controllers.acudiente_controller import acudiente_bp
	from controllers.auth_controller import auth_bp, panel_por_rol
	from controllers.docente_controller import docente_bp
	from controllers.estudiante_controller import estudiante_bp
	from controllers.gestor_controller import gestor_bp

	app.register_blueprint(auth_bp)
	app.register_blueprint(gestor_bp)
	app.register_blueprint(docente_bp)
	app.register_blueprint(estudiante_bp)
	app.register_blueprint(acudiente_bp)

	@app.route("/")
	def index():
		if current_user.is_authenticated:
			return panel_por_rol(current_user)
		return redirect(url_for("auth.login"))

	@app.cli.command("crear-usuario")
	@click.option(
		"--rol",
		prompt=True,
		type=click.Choice(("Gestor", "Docente", "Estudiante", "Acudiente"), case_sensitive=False),
	)
	@click.option("--documento", prompt="Documento")
	@click.option("--nombres", prompt="Nombres")
	@click.option("--apellidos", prompt="Apellidos")
	@click.option("--correo", prompt="Correo electrónico")
	def crear_usuario(rol, documento, nombres, apellidos, correo):
		"""Crea una cuenta y guarda su contraseña de forma segura."""
		contrasena = click.prompt(
			"Contraseña (mínimo 12 caracteres)",
			hide_input=True,
			confirmation_prompt=True,
		)
		if len(contrasena) < 12:
			raise click.ClickException("La contraseña debe tener al menos 12 caracteres.")

		correo = correo.strip().lower()
		documento = documento.strip()
		rol = Rol.query.filter(db.func.lower(Rol.nombre) == rol.lower()).first()
		if not rol:
			raise click.ClickException("El rol no existe en la tabla roles.")

		existente = Usuario.query.filter(
			or_(Usuario.correo == correo, Usuario.documento == documento)
		).first()
		if existente:
			raise click.ClickException("Ya existe una cuenta con ese correo o documento.")

		usuario = Usuario(
			documento=documento,
			nombres=nombres.strip(),
			apellidos=apellidos.strip(),
			correo=correo,
			id_rol=rol.id_rol,
			activo=True,
		)
		usuario.establecer_contrasena(contrasena)
		db.session.add(usuario)
		try:
			db.session.commit()
		except Exception as error:
			db.session.rollback()
			app.logger.exception("No se pudo crear el usuario")
			raise click.ClickException("No se pudo guardar la cuenta; revisa el registro de la aplicación.") from error

		click.echo(f"Cuenta creada para {usuario.correo} con rol {rol.nombre}.")

	return app


if __name__ == "__main__":
	create_app().run(host="127.0.0.1", port=5000)
