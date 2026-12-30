from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def role_required(*roles):
	roles_permitidos = {rol.strip().casefold() for rol in roles}

	def decorador(vista):
		@wraps(vista)
		@login_required
		def protegida(*args, **kwargs):
			rol_usuario = getattr(getattr(current_user, "rol", None), "nombre", "")
			if rol_usuario.strip().casefold() not in roles_permitidos:
				abort(403)
			return vista(*args, **kwargs)

		return protegida

	return decorador
