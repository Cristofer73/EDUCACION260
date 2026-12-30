from urllib.parse import urljoin, urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import (
	current_user,
	login_required,
	login_user,
	logout_user,
)

from models import Usuario


auth_bp = Blueprint("auth", __name__)


def panel_por_rol(usuario):
	nombre_rol = getattr(getattr(usuario, "rol", None), "nombre", "").strip().casefold()
	endpoint = {
		"gestor": "gestor.dashboard",
		"docente": "docente.dashboard",
		"estudiante": "estudiante.dashboard",
		"acudiente": "acudiente.dashboard",
	}.get(nombre_rol, "auth.inicio")
	return redirect(url_for(endpoint))


def _es_destino_local(destino):
	if not destino:
		return False

	url = urlparse(urljoin(request.host_url, destino))
	return url.scheme in {"http", "https"} and url.netloc == request.host


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
	if current_user.is_authenticated:
		return panel_por_rol(current_user)

	if request.method == "POST":
		correo = request.form.get("correo", "").strip().lower()
		contrasena = request.form.get("contrasena", "")
		recordarme = request.form.get("recordarme") == "on"

		usuario = Usuario.query.filter_by(correo=correo).first() if correo else None
		if (
			usuario
			and usuario.activo
			and usuario.verificar_contrasena(contrasena)
		):
			login_user(usuario, remember=recordarme)
			flash(f"Bienvenido, {usuario.nombre_completo}.", "success")

			destino = request.args.get("next", "")
			if _es_destino_local(destino):
				return redirect(destino)
			return panel_por_rol(usuario)

		flash("Correo o contraseña incorrectos, o cuenta inactiva.", "error")

	return render_template("auth/login.html")


@auth_bp.route("/inicio")
@login_required
def inicio():
	return render_template("auth/inicio.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
	logout_user()
	flash("Has cerrado sesión.", "success")
	return redirect(url_for("auth.login"))
