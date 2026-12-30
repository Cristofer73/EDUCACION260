import re
import secrets

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import bindparam, or_, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from datetime import date
from decimal import Decimal, InvalidOperation

from controllers.decorators import role_required
from models import Rol, Usuario, db


gestor_bp = Blueprint("gestor", __name__, url_prefix="/gestor")
GRADOS_DISPONIBLES = (
	"Primero", "Segundo", "Tercero", "Cuarto", "Quinto", "Sexto",
	"Séptimo", "Octavo", "Noveno", "Décimo", "Undécimo",
)


@gestor_bp.get("/")
@role_required("Gestor")
def dashboard():
	metricas = db.session.execute(
		text(
			"""
			SELECT
				(SELECT COUNT(*) FROM usuarios WHERE activo = 1) AS usuarios_activos,
				(SELECT COUNT(*) FROM estudiantes) AS estudiantes,
				(SELECT COUNT(*) FROM docentes) AS docentes,
				(SELECT COUNT(*) FROM asignaturas) AS asignaturas,
				(SELECT COUNT(*) FROM actividades) AS actividades
			"""
		)
	).mappings().one()

	eventos = db.session.execute(
		text(
			"""
			SELECT e.titulo, e.fecha_evento, e.lugar, g.nombre_grado, g.grupo
			FROM eventos_salidas AS e
			LEFT JOIN grados AS g ON g.id_grado = e.id_grado
			WHERE e.fecha_evento >= CURRENT_DATE()
			ORDER BY e.fecha_evento
			LIMIT 5
			"""
		)
	).mappings().all()

	return render_template("gestor/dashboard.html", metricas=metricas, eventos=eventos)


@gestor_bp.route("/usuarios", methods=["GET", "POST"])
@role_required("Gestor")
def usuarios():
	if request.method == "POST":
		id_rol = request.form.get("id_rol", type=int)
		rol = db.session.get(Rol, id_rol)
		if not rol:
			flash("Selecciona un rol válido.", "error")
			return redirect(url_for("gestor.usuarios"))

		rol_nombre = rol.nombre.strip().casefold()
		if rol_nombre == "estudiante":
			acudiente_data = {
				"documento": request.form.get("documento_acudiente", "").strip(),
				"nombres": request.form.get("nombres_acudiente", "").strip(),
				"apellidos": request.form.get("apellidos_acudiente", "").strip(),
				"parentesco": request.form.get("parentesco", "").strip().casefold(),
				"correo": request.form.get("correo_acudiente", "").strip().lower(),
				"telefono": request.form.get("telefono_acudiente", "").strip(),
				"contrasena": request.form.get("contrasena_acudiente", ""),
			}
			estudiante_data = {
				"nombres": request.form.get("nombres_estudiante", "").strip(),
				"apellidos": request.form.get("apellidos_estudiante", "").strip(),
				"edad": request.form.get("edad", type=int),
				"nombre_grado": request.form.get("nombre_grado", "").strip(),
				"grupo": request.form.get("grupo", "").strip().upper(),
				"anio_lectivo": request.form.get("anio_lectivo", type=int),
			}
			campos_acudiente = ("documento", "nombres", "apellidos", "parentesco", "correo", "telefono")
			if not all(acudiente_data[campo] for campo in campos_acudiente) or not all((estudiante_data["nombres"], estudiante_data["apellidos"], estudiante_data["edad"], estudiante_data["nombre_grado"], estudiante_data["grupo"], estudiante_data["anio_lectivo"])):
				flash("Completa todos los datos del acudiente y del estudiante.", "error")
				return redirect(url_for("gestor.usuarios"))
			if acudiente_data["parentesco"] not in {"papá", "papa", "mamá", "mama", "tía", "tia", "otro"}:
				flash("Selecciona un parentesco válido.", "error")
				return redirect(url_for("gestor.usuarios"))
			if estudiante_data["nombre_grado"] not in GRADOS_DISPONIBLES or not 3 <= estudiante_data["edad"] <= 100 or not re.fullmatch(r"[A-Z0-9-]{1,10}", estudiante_data["grupo"]) or not 2000 <= estudiante_data["anio_lectivo"] <= 2100:
				flash("Revisa edad, grado, grupo y año lectivo del estudiante.", "error")
				return redirect(url_for("gestor.usuarios"))
			acudiente_rol = next((r for r in Rol.query.all() if r.nombre.strip().casefold() == "acudiente"), None)
			if not acudiente_rol:
				flash("No se encontró el rol acudiente.", "error")
				return redirect(url_for("gestor.usuarios"))
			coincidencias_acudiente = Usuario.query.filter(
				or_(Usuario.documento == acudiente_data["documento"], db.func.lower(Usuario.correo) == acudiente_data["correo"])
			).all()
			acudiente_existente = None
			if coincidencias_acudiente:
				if (
					len(coincidencias_acudiente) != 1
					or coincidencias_acudiente[0].documento != acudiente_data["documento"]
					or coincidencias_acudiente[0].correo.casefold() != acudiente_data["correo"]
					or coincidencias_acudiente[0].rol.nombre.strip().casefold() != "acudiente"
					or not coincidencias_acudiente[0].activo
				):
					flash("El documento o correo ya pertenece a otra cuenta, o el acudiente está inactivo.", "error")
					return redirect(url_for("gestor.usuarios"))
				acudiente_existente = coincidencias_acudiente[0]
			if not acudiente_existente and len(acudiente_data["contrasena"]) < 12:
				flash("Para crear una cuenta de acudiente nueva, la contraseña debe tener al menos 12 caracteres.", "error")
				return redirect(url_for("gestor.usuarios"))
			cuentas_nuevas = [] if acudiente_existente else [{**acudiente_data, "rol": acudiente_rol, "activo": True}]
			cuentas_nuevas.append({
				"documento": f"INT-{secrets.token_hex(8)}",
				"nombres": estudiante_data["nombres"],
				"apellidos": estudiante_data["apellidos"],
				"correo": f"est-{secrets.token_hex(8)}@cuenta.interna",
				"telefono": None,
				"contrasena": secrets.token_urlsafe(24),
				"rol": rol,
				"activo": False,
			})
		else:
			cuenta_data = {
				"documento": request.form.get("documento", "").strip(),
				"nombres": request.form.get("nombres", "").strip(),
				"apellidos": request.form.get("apellidos", "").strip(),
				"correo": request.form.get("correo", "").strip().lower(),
				"telefono": request.form.get("telefono", "").strip(),
				"contrasena": request.form.get("contrasena", ""),
			}
			if not all((cuenta_data["documento"], cuenta_data["nombres"], cuenta_data["apellidos"], cuenta_data["correo"], cuenta_data["contrasena"])):
				flash("Completa los campos obligatorios.", "error")
				return redirect(url_for("gestor.usuarios"))
			if rol_nombre == "docente" and not cuenta_data["telefono"]:
				flash("El celular del docente es obligatorio.", "error")
				return redirect(url_for("gestor.usuarios"))
			if len(cuenta_data["contrasena"]) < 12:
				flash("La contraseña debe tener al menos 12 caracteres.", "error")
				return redirect(url_for("gestor.usuarios"))
			cuentas_nuevas = [{**cuenta_data, "rol": rol, "activo": True}]

		for datos in cuentas_nuevas:
			if Usuario.query.filter(or_(db.func.lower(Usuario.correo) == datos["correo"], Usuario.documento == datos["documento"])).first():
				flash("Ya existe una cuenta con ese correo o documento.", "error")
				return redirect(url_for("gestor.usuarios"))

		asignaciones_docente = []
		if rol_nombre == "docente":
			id_grados = list(dict.fromkeys(request.form.getlist("id_grados", type=int)))
			nombre_asignatura = request.form.get("materia", "").strip()
			if not id_grados or not nombre_asignatura:
				flash("Selecciona al menos un grado/curso y registra la materia del docente.", "error")
				return redirect(url_for("gestor.usuarios"))
			grados_validos = db.session.execute(
				text("SELECT id_grado FROM grados WHERE id_grado IN :ids").bindparams(bindparam("ids", expanding=True)),
				{"ids": id_grados},
			).scalars().all()
			if set(grados_validos) != set(id_grados):
				flash("Uno o más grados/cursos seleccionados no son válidos.", "error")
				return redirect(url_for("gestor.usuarios"))
			asignaciones_docente = [{"nombre": nombre_asignatura, "id_grado": grade_id} for grade_id in id_grados]

		try:
			usuario = None
			id_acudiente = acudiente_existente.id_usuario if rol_nombre == "estudiante" and acudiente_existente else None
			for datos in cuentas_nuevas:
				usuario_nuevo = Usuario(
					documento=datos["documento"], nombres=datos["nombres"], apellidos=datos["apellidos"],
					correo=datos["correo"], telefono=datos.get("telefono") or None,
					password_hash=generate_password_hash(datos["contrasena"]),
					id_rol=datos["rol"].id_rol, activo=datos["activo"],
				)
				db.session.add(usuario_nuevo)
				db.session.flush()
				if datos["rol"].nombre.strip().casefold() == "acudiente":
					id_acudiente = usuario_nuevo.id_usuario
				usuario = usuario_nuevo
			if rol_nombre == "docente":
				resultado_docente = db.session.execute(
					text("INSERT INTO docentes (id_usuario, area_especialidad) VALUES (:id, :area)"),
					{
						"id": usuario.id_usuario,
						"area": asignaciones_docente[0]["nombre"],
					},
				)
				for asignacion in asignaciones_docente:
					db.session.execute(
						text("INSERT INTO asignaturas (id_docente, nombre, id_grado) VALUES (:docente, :nombre, :grado)"),
						{"docente": resultado_docente.lastrowid, **asignacion},
					)
			elif rol_nombre == "estudiante":
				grado = db.session.execute(
					text("SELECT id_grado FROM grados WHERE nombre_grado=:nombre AND grupo=:grupo AND anio_lectivo=:anio LIMIT 1"),
					{"nombre": estudiante_data["nombre_grado"], "grupo": estudiante_data["grupo"], "anio": estudiante_data["anio_lectivo"]},
				).first()
				if grado:
					id_grado = grado.id_grado
				else:
					resultado_grado = db.session.execute(
						text("INSERT INTO grados (nombre_grado, grupo, anio_lectivo) VALUES (:nombre, :grupo, :anio)"),
						{"nombre": estudiante_data["nombre_grado"], "grupo": estudiante_data["grupo"], "anio": estudiante_data["anio_lectivo"]},
					)
					id_grado = resultado_grado.lastrowid
				db.session.execute(
					text(
						"INSERT INTO estudiantes "
						"(id_usuario, edad, id_grado, id_acudiente, parentesco) "
						"VALUES (:id, :edad, :grado, :acudiente, :parentesco)"
					),
					{
						"id": usuario.id_usuario,
						"edad": estudiante_data["edad"],
						"grado": id_grado,
						"acudiente": id_acudiente,
						"parentesco": acudiente_data["parentesco"],
					},
				)
			db.session.commit()
			mensaje = f"Cuenta de {usuario.nombre_completo} creada con el rol {rol.nombre}."
			if rol_nombre == "estudiante":
				mensaje = f"Acudiente {acudiente_data['nombres']} {acudiente_data['apellidos']} y estudiante {usuario.nombre_completo} registrados. El estudiante queda pendiente de activación."
			flash(mensaje, "success")
		except IntegrityError:
			db.session.rollback()
			flash("No se pudo crear la cuenta: revisa el correo, documento y perfil académico.", "error")
		return redirect(url_for("gestor.usuarios"))

	roles = Rol.query.order_by(Rol.id_rol).all()
	grados = db.session.execute(
		text(
			"SELECT id_grado, nombre_grado, grupo, anio_lectivo "
			"FROM grados ORDER BY anio_lectivo DESC, nombre_grado, grupo"
		)
	).mappings().all()
	cursos_docentes = db.session.execute(
		text(
			"SELECT a.id_docente, GROUP_CONCAT(DISTINCT CONCAT(a.nombre, ' — ', g.nombre_grado, ' ', g.grupo) SEPARATOR ', ') AS cursos "
			"FROM asignaturas a LEFT JOIN grados g ON g.id_grado=a.id_grado GROUP BY a.id_docente"
		)
	).mappings().all()
	cursos_por_docente = {fila["id_docente"]: fila["cursos"] for fila in cursos_docentes}
	rol_solicitado = request.args.get("rol", "").strip().casefold()
	rol_preseleccionado = next(
		(rol.nombre for rol in roles if rol.nombre.strip().casefold() == rol_solicitado),
		"",
	)
	cuentas = db.session.execute(
		text(
			"""
			SELECT
				u.id_usuario, u.documento, u.nombres, u.apellidos, u.correo,
				u.telefono, u.foto_url, u.activo, u.fecha_creacion,
				r.nombre AS rol_nombre, d.area_especialidad, e.edad, e.parentesco,
				g.nombre_grado, g.grupo, g.anio_lectivo,
				CONCAT_WS(' ', a.nombres, a.apellidos) AS acudiente_nombre,
				d.id_docente
			FROM usuarios AS u
			JOIN roles AS r ON r.id_rol = u.id_rol
			LEFT JOIN docentes AS d ON d.id_usuario = u.id_usuario
			LEFT JOIN estudiantes AS e ON e.id_usuario = u.id_usuario
			LEFT JOIN grados AS g ON g.id_grado = e.id_grado
			LEFT JOIN usuarios AS a ON a.id_usuario = e.id_acudiente
			ORDER BY u.fecha_creacion DESC, u.id_usuario DESC
			"""
		)
	).mappings().all()
	cuentas_por_rol = {rol.nombre: [] for rol in roles}
	for cuenta in cuentas:
		cuenta = dict(cuenta)
		cuenta["cursos_docente"] = cursos_por_docente.get(cuenta["id_docente"], "") if cuenta.get("id_docente") else ""
		cuentas_por_rol.setdefault(cuenta["rol_nombre"], []).append(cuenta)
	return render_template(
		"gestor/usuarios.html",
		roles=roles,
		grados=grados,
		grados_disponibles=GRADOS_DISPONIBLES,
		anio_actual=date.today().year,
		cuentas=cuentas,
		cuentas_por_rol=cuentas_por_rol,
		rol_preseleccionado=rol_preseleccionado,
	)


@gestor_bp.post("/usuarios/<int:id_usuario>/desactivar")
@role_required("Gestor")
def desactivar_usuario(id_usuario):
	if id_usuario == current_user.id_usuario:
		flash("No puedes desactivar tu propia cuenta.", "error")
		return redirect(url_for("gestor.usuarios"))

	usuario = db.session.get(Usuario, id_usuario)
	if not usuario:
		flash("La cuenta solicitada no existe.", "error")
		return redirect(url_for("gestor.usuarios"))

	usuario.activo = False
	db.session.commit()
	flash(f"Se retiró el acceso de {usuario.nombre_completo}; sus datos se conservaron.", "success")
	return redirect(url_for("gestor.usuarios"))


@gestor_bp.post("/usuarios/<int:id_usuario>/activar")
@role_required("Gestor")
def activar_usuario(id_usuario):
	usuario = db.session.get(Usuario, id_usuario)
	if not usuario:
		flash("La cuenta solicitada no existe.", "error")
		return redirect(url_for("gestor.usuarios"))

	if usuario.rol.nombre.strip().casefold() == "estudiante":
		flash("No se puede activar esta cuenta todavía: primero debe configurarse la entrega segura de credenciales para estudiantes.", "warning")
		return redirect(url_for("gestor.usuarios"))

	usuario.activo = True
	db.session.commit()
	flash(f"Se restauró el acceso de {usuario.nombre_completo}.", "success")
	return redirect(url_for("gestor.usuarios"))


@gestor_bp.post("/usuarios/<int:id_usuario>/eliminar")
@role_required("Gestor")
def eliminar_usuario(id_usuario):
	if id_usuario == current_user.id_usuario:
		flash("No puedes eliminar tu propia cuenta.", "error")
		return redirect(url_for("gestor.usuarios"))

	usuario = db.session.get(Usuario, id_usuario)
	if not usuario:
		flash("La cuenta solicitada no existe.", "error")
		return redirect(url_for("gestor.usuarios"))

	parametros = {"id_usuario": id_usuario}
	conserva_historial = db.session.execute(
		text(
			"SELECT EXISTS (SELECT 1 FROM mensajes_notificaciones "
			"WHERE id_emisor = :id_usuario OR id_receptor = :id_usuario)"
		),
		parametros,
	).scalar_one()
	rol_nombre = usuario.rol.nombre.strip().casefold()

	if rol_nombre == "docente":
		conserva_historial = conserva_historial or db.session.execute(
			text(
				"SELECT EXISTS (SELECT 1 FROM asignaturas a "
				"JOIN docentes d ON d.id_docente = a.id_docente "
				"WHERE d.id_usuario = :id_usuario)"
			),
			parametros,
		).scalar_one()
	elif rol_nombre == "estudiante":
		conserva_historial = conserva_historial or db.session.execute(
			text(
				"SELECT EXISTS (SELECT 1 FROM estudiantes e "
				"LEFT JOIN asistencias a ON a.id_estudiante = e.id_estudiante "
				"LEFT JOIN entregas_calificaciones ec ON ec.id_estudiante = e.id_estudiante "
				"LEFT JOIN observaciones_periodo op ON op.id_estudiante = e.id_estudiante "
				"WHERE e.id_usuario = :id_usuario "
				"AND (a.id_asistencia IS NOT NULL OR ec.id_entrega IS NOT NULL "
				"OR op.id_observacion IS NOT NULL))"
			),
			parametros,
		).scalar_one()
	elif rol_nombre == "acudiente":
		conserva_historial = conserva_historial or db.session.execute(
			text("SELECT EXISTS (SELECT 1 FROM estudiantes WHERE id_acudiente = :id_usuario)"),
			parametros,
		).scalar_one()

	if conserva_historial:
		flash("La cuenta tiene historial, asignaturas o vínculos. Desactívala para retirar el acceso sin perder esos datos.", "warning")
		return redirect(url_for("gestor.usuarios"))

	try:
		db.session.delete(usuario)
		db.session.commit()
		flash("La cuenta se eliminó permanentemente.", "success")
	except IntegrityError:
		db.session.rollback()
		flash("La cuenta conserva datos relacionados y no se puede eliminar. Desactívala para mantener el historial.", "warning")
	return redirect(url_for("gestor.usuarios"))


@gestor_bp.route("/periodos", methods=["GET", "POST"])
@role_required("Gestor")
def periodos():
	periodos_guardados = db.session.execute(
		text(
			"SELECT id_periodo, numero, nombre, porcentaje_anio, fecha_inicio, fecha_fin "
			"FROM periodos ORDER BY fecha_inicio DESC, numero"
		)
	).mappings().all()
	periodos_actuales = {}
	if periodos_guardados:
		for fila in periodos_guardados:
			periodos_actuales.setdefault(fila["numero"], fila)

	if request.method == "POST":
		configuracion = []
		try:
			for numero in range(1, 5):
				nombre = request.form.get(f"nombre_{numero}", "").strip() or f"Periodo {numero}"
				inicio = date.fromisoformat(request.form.get(f"inicio_{numero}", ""))
				fin = date.fromisoformat(request.form.get(f"fin_{numero}", ""))
				porcentaje = Decimal(request.form.get(f"porcentaje_{numero}", ""))
				if not nombre or len(nombre) > 50 or fin < inicio or not porcentaje.is_finite() or porcentaje <= 0 or porcentaje > 100:
					raise ValueError
				configuracion.append({"numero": numero, "nombre": nombre, "inicio": inicio, "fin": fin, "porcentaje": porcentaje})
		except (ValueError, InvalidOperation):
			flash("Completa las cuatro fechas y porcentajes válidos para cada periodo.", "error")
			return redirect(url_for("gestor.periodos"))

		if sum((fila["porcentaje"] for fila in configuracion), Decimal("0")) != Decimal("100"):
			flash("La suma del porcentaje de los cuatro periodos debe ser exactamente 100 %.", "error")
			return redirect(url_for("gestor.periodos"))
		for anterior, siguiente in zip(configuracion, configuracion[1:]):
			if siguiente["inicio"] <= anterior["fin"]:
				flash("Los periodos deben ir en orden y sus fechas no pueden cruzarse.", "error")
				return redirect(url_for("gestor.periodos"))

		try:
			for fila in configuracion:
				existente = db.session.execute(
					text(
						"SELECT id_periodo FROM periodos WHERE numero=:numero "
						"AND YEAR(fecha_inicio)=YEAR(:inicio) "
						"ORDER BY fecha_inicio DESC LIMIT 1"
					),
					{"numero": fila["numero"], "inicio": fila["inicio"]},
				).scalar()
				if existente:
					db.session.execute(
						text(
							"UPDATE periodos SET nombre=:nombre, porcentaje_anio=:porcentaje, "
							"fecha_inicio=:inicio, fecha_fin=:fin WHERE id_periodo=:id"
						),
						{**fila, "id": existente},
					)
				else:
					db.session.execute(
						text(
							"INSERT INTO periodos (numero,nombre,porcentaje_anio,fecha_inicio,fecha_fin) "
							"VALUES (:numero,:nombre,:porcentaje,:inicio,:fin)"
						),
						fila,
					)
			db.session.commit()
			flash("Los cuatro periodos académicos quedaron configurados.", "success")
		except IntegrityError:
			db.session.rollback()
			flash("No se pudieron guardar los periodos; revisa que sus fechas no dupliquen una configuración existente.", "error")
		return redirect(url_for("gestor.periodos"))

	return render_template(
		"gestor/periodos.html",
		periodos_actuales=periodos_actuales,
		periodos_guardados=periodos_guardados,
	)
