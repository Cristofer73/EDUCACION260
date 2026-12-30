from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from controllers.decorators import role_required
from models import db


docente_bp = Blueprint("docente", __name__, url_prefix="/docente")


@docente_bp.get("/")
@role_required("Docente")
def dashboard():
	asignaturas = db.session.execute(
		text(
			"""
			SELECT
				a.id_asignatura,
				a.nombre,
				a.icono,
				g.nombre_grado,
				g.grupo,
				g.anio_lectivo,
				COUNT(DISTINCT e.id_estudiante) AS estudiantes,
				COUNT(DISTINCT ac.id_actividad) AS actividades
			FROM docentes AS d
			JOIN asignaturas AS a ON a.id_docente = d.id_docente
			LEFT JOIN grados AS g ON g.id_grado = a.id_grado
			LEFT JOIN estudiantes AS e ON e.id_grado = g.id_grado
			LEFT JOIN actividades AS ac ON ac.id_asignatura = a.id_asignatura
			WHERE d.id_usuario = :id_usuario
			GROUP BY a.id_asignatura, a.nombre, a.icono, g.nombre_grado, g.grupo, g.anio_lectivo
			ORDER BY a.nombre
			"""
		),
		{"id_usuario": current_user.id_usuario},
	).mappings().all()
	resumen = db.session.execute(
		text(
			"SELECT COUNT(DISTINCT a.id_asignatura) AS asignaturas, "
			"COUNT(DISTINCT e.id_estudiante) AS estudiantes, "
			"COUNT(DISTINCT ac.id_actividad) AS actividades "
			"FROM docentes d JOIN asignaturas a ON a.id_docente=d.id_docente "
			"LEFT JOIN estudiantes e ON e.id_grado=a.id_grado "
			"LEFT JOIN actividades ac ON ac.id_asignatura=a.id_asignatura "
			"WHERE d.id_usuario=:id_usuario"
		),
		{"id_usuario": current_user.id_usuario},
	).mappings().one()

	return render_template("docente/dashboard.html", asignaturas=asignaturas, resumen=resumen)


def _asignatura_del_docente(id_asignatura):
	return db.session.execute(
		text(
			"""
			SELECT a.id_asignatura, a.nombre, a.id_grado, a.color_tarjeta, a.icono,
			       g.nombre_grado, g.grupo, g.anio_lectivo
			FROM asignaturas a
			JOIN docentes d ON d.id_docente = a.id_docente
			LEFT JOIN grados g ON g.id_grado = a.id_grado
			WHERE a.id_asignatura = :id_asignatura AND d.id_usuario = :id_usuario
			"""
		),
		{"id_asignatura": id_asignatura, "id_usuario": current_user.id_usuario},
	).mappings().first()


@docente_bp.route("/asignaturas/<int:id_asignatura>", methods=["GET", "POST"])
@role_required("Docente")
def asignatura(id_asignatura):
	curso = _asignatura_del_docente(id_asignatura)
	if not curso:
		return "Asignatura no encontrada.", 404

	periodos = db.session.execute(
		text(
			"SELECT id_periodo, numero, nombre, porcentaje_anio, fecha_inicio, fecha_fin "
			"FROM periodos WHERE YEAR(fecha_inicio)=:anio ORDER BY fecha_inicio, numero"
		),
		{"anio": curso["anio_lectivo"]},
	).mappings().all()
	periodo_id = request.values.get("periodo", type=int)
	periodo = next((p for p in periodos if p["id_periodo"] == periodo_id), None)
	if not periodo and periodos:
		periodo = periodos[0]

	estudiantes = db.session.execute(
		text(
			"""
			SELECT e.id_estudiante, u.documento, u.nombres, u.apellidos,
			       CONCAT_WS(' ', a.nombres, a.apellidos) AS acudiente_nombre,
			       a.correo AS acudiente_correo, a.telefono AS acudiente_telefono
			FROM estudiantes e JOIN usuarios u ON u.id_usuario = e.id_usuario
			LEFT JOIN usuarios a ON a.id_usuario = e.id_acudiente
			WHERE e.id_grado = :id_grado AND u.activo = 1
			ORDER BY u.apellidos, u.nombres
			"""
		),
		{"id_grado": curso["id_grado"]},
	).mappings().all()
	promedios_periodo = {alumno["id_estudiante"]: {} for alumno in estudiantes}
	if periodos and estudiantes:
		filas_promedios = db.session.execute(
			text(
				"SELECT e.id_estudiante, p.numero, "
				"ROUND(SUM(CASE WHEN ec.nota IS NOT NULL THEN ec.nota * a.porcentaje END) / "
				"NULLIF(SUM(CASE WHEN ec.nota IS NOT NULL THEN a.porcentaje END), 0), 2) AS promedio "
				"FROM estudiantes e JOIN usuarios u ON u.id_usuario=e.id_usuario "
				"CROSS JOIN periodos p "
				"LEFT JOIN actividades a ON a.id_asignatura=:asignatura AND a.id_periodo=p.id_periodo "
				"LEFT JOIN entregas_calificaciones ec ON ec.id_actividad=a.id_actividad AND ec.id_estudiante=e.id_estudiante "
				"WHERE e.id_grado=:grado AND u.activo=1 AND YEAR(p.fecha_inicio)=:anio "
				"GROUP BY e.id_estudiante, p.numero"
			),
			{"asignatura": id_asignatura, "grado": curso["id_grado"], "anio": curso["anio_lectivo"]},
		).mappings().all()
		for fila in filas_promedios:
			promedios_periodo[fila["id_estudiante"]][fila["numero"]] = fila["promedio"]

	if request.method == "POST":
		accion = request.form.get("accion")
		periodo_id = request.form.get("id_periodo", type=int)
		periodo = next((p for p in periodos if p["id_periodo"] == periodo_id), None)
		if not periodo:
			flash("Configura y selecciona un periodo académico válido antes de registrar datos.", "error")
			return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura))

		if accion == "asistencia":
			try:
				fecha = date.fromisoformat(request.form.get("fecha", ""))
			except ValueError:
				flash("La fecha de asistencia no es válida.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			if fecha < periodo["fecha_inicio"] or fecha > periodo["fecha_fin"] or fecha > date.today():
				flash("La fecha debe pertenecer al periodo seleccionado y no ser futura.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			try:
				for estudiante in estudiantes:
					tipo = request.form.get(f"asistencia_{estudiante['id_estudiante']}")
					if tipo not in {"Presente", "Inasistencia", "Excusa"}:
						continue
					db.session.execute(
						text(
							"INSERT INTO asistencias (id_asignatura,id_estudiante,id_periodo,fecha,tipo) "
							"VALUES (:asignatura,:estudiante,:periodo,:fecha,:tipo) "
							"ON DUPLICATE KEY UPDATE id_periodo=VALUES(id_periodo), tipo=VALUES(tipo)"
						),
						{
							"asignatura": id_asignatura,
							"estudiante": estudiante["id_estudiante"],
							"periodo": periodo_id,
							"fecha": fecha,
							"tipo": tipo,
						},
					)
				db.session.commit()
				flash("La asistencia se guardó correctamente.", "success")
			except IntegrityError:
				db.session.rollback()
				flash("No se pudo guardar la asistencia. Verifica los datos del curso y periodo.", "error")
		elif accion == "actividad":
			titulo = request.form.get("titulo", "").strip()
			descripcion = request.form.get("descripcion", "").strip()
			tipo = request.form.get("tipo", "Actividad")
			try:
				porcentaje = Decimal(request.form.get("porcentaje", ""))
				fecha_texto = request.form.get("fecha_limite", "").strip()
				fecha_limite = datetime.combine(date.fromisoformat(fecha_texto), time(23, 59)) if fecha_texto else None
			except (InvalidOperation, ValueError):
				flash("Revisa el porcentaje y la fecha límite.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			peso_usado = db.session.execute(
				text("SELECT COALESCE(SUM(porcentaje),0) FROM actividades WHERE id_asignatura=:asignatura AND id_periodo=:periodo"),
				{"asignatura": id_asignatura, "periodo": periodo_id},
			).scalar_one()
			if not titulo or tipo not in {"Taller", "Actividad", "Evaluación"} or not porcentaje.is_finite() or porcentaje <= 0 or porcentaje > 100 or Decimal(str(peso_usado)) + porcentaje > 100:
				flash("Completa el título y el tipo. El peso de las actividades del periodo no puede superar 100 %.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			db.session.execute(
				text(
					"INSERT INTO actividades (id_asignatura,id_periodo,titulo,descripcion,porcentaje,fecha_limite,requiere_archivo) "
					"VALUES (:asignatura,:periodo,:titulo,:descripcion,:porcentaje,:fecha,:archivo)"
				),
				{
					"asignatura": id_asignatura,
					"periodo": periodo_id,
					"titulo": f"[{tipo}] {titulo}"[:150],
					"descripcion": descripcion or None,
					"porcentaje": porcentaje,
					"fecha": fecha_limite,
					"archivo": request.form.get("requiere_archivo") == "on",
				},
			)
			db.session.commit()
			flash("La actividad se creó y quedó asociada al periodo seleccionado.", "success")
		elif accion == "calificaciones":
			try:
				fecha_calificacion = date.fromisoformat(request.form.get("fecha_calificacion", ""))
			except ValueError:
				flash("Selecciona una fecha válida para registrar las calificaciones.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			if fecha_calificacion < periodo["fecha_inicio"] or fecha_calificacion > periodo["fecha_fin"] or fecha_calificacion > date.today():
				flash("La fecha de calificación debe pertenecer al periodo y no puede ser futura.", "error")
				return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))
			actividades_ids = {
				row[0]
				for row in db.session.execute(
					text("SELECT id_actividad FROM actividades WHERE id_asignatura=:asignatura AND id_periodo=:periodo"),
					{"asignatura": id_asignatura, "periodo": periodo_id},
				).all()
			}
			try:
				for actividad_id in actividades_ids:
					for estudiante in estudiantes:
						clave = f"nota_{actividad_id}_{estudiante['id_estudiante']}"
						valor = request.form.get(clave, "").strip()
						if not valor:
							continue
						nota = Decimal(valor)
						if not nota.is_finite() or nota < 0 or nota > 5:
							raise ValueError("La nota debe estar entre 0 y 5")
						db.session.execute(
							text(
								"INSERT INTO entregas_calificaciones "
								"(id_actividad,id_estudiante,realizado,nota,fecha_calificacion) "
								"VALUES (:actividad,:estudiante,1,:nota,:fecha) "
								"ON DUPLICATE KEY UPDATE realizado=1, nota=VALUES(nota), "
								"fecha_calificacion=VALUES(fecha_calificacion)"
							),
							{
								"actividad": actividad_id,
								"estudiante": estudiante["id_estudiante"],
								"nota": nota,
								"fecha": fecha_calificacion,
							},
						)
				db.session.commit()
				flash("Las calificaciones del periodo se guardaron correctamente.", "success")
			except (InvalidOperation, ValueError):
				db.session.rollback()
				flash("Hay una nota inválida. Usa un valor entre 0 y 5.", "error")
		else:
			flash("Acción no reconocida.", "error")
		return redirect(url_for("docente.asignatura", id_asignatura=id_asignatura, periodo=periodo_id))

	periodo_id = periodo["id_periodo"] if periodo else None
	actividades = []
	calificaciones = {}
	calificaciones_fechas = {}
	if periodo:
		actividades = db.session.execute(
			text(
				"SELECT a.id_actividad,a.titulo,a.descripcion,a.porcentaje,a.fecha_limite,a.requiere_archivo, "
				"COUNT(ec.id_entrega) AS evaluados, AVG(ec.nota) AS promedio "
				"FROM actividades a LEFT JOIN entregas_calificaciones ec ON ec.id_actividad=a.id_actividad "
				"WHERE a.id_asignatura=:asignatura AND a.id_periodo=:periodo "
				"GROUP BY a.id_actividad ORDER BY a.fecha_limite,a.id_actividad"
			),
			{"asignatura": id_asignatura, "periodo": periodo_id},
		).mappings().all()
		for fila in db.session.execute(
			text(
				"SELECT ec.id_actividad,ec.id_estudiante,ec.nota,ec.fecha_calificacion "
				"FROM entregas_calificaciones ec "
				"JOIN actividades a ON a.id_actividad=ec.id_actividad "
				"WHERE a.id_asignatura=:asignatura AND a.id_periodo=:periodo"
			),
			{"asignatura": id_asignatura, "periodo": periodo_id},
		).mappings():
			calificaciones[(fila["id_actividad"], fila["id_estudiante"])] = fila["nota"]
			calificaciones_fechas[(fila["id_actividad"], fila["id_estudiante"])] = fila["fecha_calificacion"]

	fecha_seleccionada = request.args.get("fecha", date.today().isoformat())
	try:
		fecha_seleccionada_obj = date.fromisoformat(fecha_seleccionada)
	except ValueError:
		fecha_seleccionada_obj = date.today()
		fecha_seleccionada = fecha_seleccionada_obj.isoformat()
	asistencias = {}
	if periodo:
		if not (periodo["fecha_inicio"] <= fecha_seleccionada_obj <= periodo["fecha_fin"]):
			fecha_seleccionada_obj = min(max(fecha_seleccionada_obj, periodo["fecha_inicio"]), periodo["fecha_fin"])
			fecha_seleccionada = fecha_seleccionada_obj.isoformat()
		for fila in db.session.execute(
			text("SELECT id_estudiante,tipo FROM asistencias WHERE id_asignatura=:asignatura AND id_periodo=:periodo AND fecha=:fecha"),
			{"asignatura": id_asignatura, "periodo": periodo_id, "fecha": fecha_seleccionada},
		).mappings():
			asistencias[fila["id_estudiante"]] = fila["tipo"]
	fecha_calificacion_inicial = date.today()
	if periodo:
		fecha_calificacion_inicial = min(
			max(fecha_calificacion_inicial, periodo["fecha_inicio"]),
			periodo["fecha_fin"],
		)

	return render_template(
		"docente/asignatura.html",
		curso=curso,
		periodos=periodos,
		periodo=periodo,
		estudiantes=estudiantes,
		promedios_periodo=promedios_periodo,
		actividades=actividades,
		calificaciones=calificaciones,
		calificaciones_fechas=calificaciones_fechas,
		asistencias=asistencias,
		fecha_seleccionada=fecha_seleccionada,
		fecha_calificacion_inicial=fecha_calificacion_inicial.isoformat(),
	)
