from flask import Blueprint, render_template
from flask_login import current_user
from sqlalchemy import text

from controllers.decorators import role_required
from models import db


acudiente_bp = Blueprint("acudiente", __name__, url_prefix="/acudiente")


@acudiente_bp.get("/")
@role_required("Acudiente")
def dashboard():
	estudiantes = db.session.execute(
		text(
			"""
			SELECT e.id_estudiante, e.edad, e.id_grado, u.nombres, u.apellidos,
			       g.nombre_grado, g.grupo, g.anio_lectivo,
			       (SELECT COUNT(*) FROM asistencias a WHERE a.id_estudiante=e.id_estudiante) AS asistencias,
			       (SELECT COUNT(*) FROM observaciones_periodo o WHERE o.id_estudiante=e.id_estudiante) AS observaciones
			FROM estudiantes e JOIN usuarios u ON u.id_usuario=e.id_usuario
			LEFT JOIN grados g ON g.id_grado=e.id_grado
			WHERE e.id_acudiente=:acudiente ORDER BY u.apellidos,u.nombres
			"""
		),
		{"acudiente": current_user.id_usuario},
	).mappings().all()
	mensajes_pendientes = db.session.execute(
		text("SELECT COUNT(*) FROM mensajes_notificaciones WHERE id_receptor=:usuario AND leido=0"),
		{"usuario": current_user.id_usuario},
	).scalar_one()
	detalles = {}
	for estudiante in estudiantes:
		id_estudiante = estudiante["id_estudiante"]
		filas_materias = db.session.execute(
			text(
				"SELECT s.id_asignatura,s.nombre,u.nombres AS docente_nombres,u.apellidos AS docente_apellidos,p.numero, "
				"ROUND(SUM(CASE WHEN ec.nota IS NOT NULL THEN ec.nota*a.porcentaje END)/ "
				"NULLIF(SUM(CASE WHEN ec.nota IS NOT NULL THEN a.porcentaje END),0),2) AS promedio "
				"FROM asignaturas s JOIN docentes d ON d.id_docente=s.id_docente "
				"JOIN usuarios u ON u.id_usuario=d.id_usuario "
				"LEFT JOIN actividades a ON a.id_asignatura=s.id_asignatura "
				"LEFT JOIN periodos p ON p.id_periodo=a.id_periodo "
				"LEFT JOIN entregas_calificaciones ec ON ec.id_actividad=a.id_actividad AND ec.id_estudiante=:estudiante "
				"WHERE s.id_grado=:grado AND (p.id_periodo IS NULL OR YEAR(p.fecha_inicio)=:anio) "
				"GROUP BY s.id_asignatura,s.nombre,u.nombres,u.apellidos,p.numero ORDER BY s.nombre,p.numero"
			),
			{"estudiante": id_estudiante, "grado": estudiante["id_grado"], "anio": estudiante["anio_lectivo"]},
		).mappings().all()
		por_materia = {}
		for fila in filas_materias:
			materia = por_materia.setdefault(fila["id_asignatura"], {
				"id_asignatura": fila["id_asignatura"], "nombre": fila["nombre"],
				"docente": " ".join(filter(None, (fila["docente_nombres"], fila["docente_apellidos"]))),
				"periodos": {},
			})
			if fila["numero"] is not None:
				materia["periodos"][fila["numero"]] = fila["promedio"]
		asistencias = db.session.execute(
			text(
				"SELECT a.id_asignatura,s.nombre AS materia,SUM(a.tipo='Presente') AS presentes, "
				"SUM(a.tipo='Inasistencia') AS inasistencias,SUM(a.tipo='Retardo') AS retardos,SUM(a.tipo='Excusa') AS excusas "
				"FROM asistencias a JOIN asignaturas s ON s.id_asignatura=a.id_asignatura "
				"WHERE a.id_estudiante=:estudiante GROUP BY a.id_asignatura,s.nombre"
			),
			{"estudiante": id_estudiante},
		).mappings().all()
		tareas = db.session.execute(
			text(
				"SELECT a.titulo,a.fecha_limite,s.nombre AS asignatura FROM actividades a "
				"JOIN asignaturas s ON s.id_asignatura=a.id_asignatura "
				"LEFT JOIN entregas_calificaciones ec ON ec.id_actividad=a.id_actividad AND ec.id_estudiante=:estudiante "
				"WHERE s.id_grado=:grado AND (ec.id_entrega IS NULL OR ec.realizado=0) "
				"ORDER BY a.fecha_limite IS NULL,a.fecha_limite LIMIT 10"
			),
			{"estudiante": id_estudiante, "grado": estudiante["id_grado"]},
		).mappings().all()
		temas = db.session.execute(
			text(
				"SELECT t.titulo_tema,t.descripcion,s.nombre AS asignatura,p.nombre AS periodo "
				"FROM temas_periodo t JOIN asignaturas s ON s.id_asignatura=t.id_asignatura "
				"JOIN periodos p ON p.id_periodo=t.id_periodo WHERE s.id_grado=:grado AND YEAR(p.fecha_inicio)=:anio "
				"ORDER BY p.numero,t.id_tema DESC LIMIT 10"
			),
			{"grado": estudiante["id_grado"], "anio": estudiante["anio_lectivo"]},
		).mappings().all()
		observaciones = db.session.execute(
			text(
				"SELECT o.comentario_docente,o.pautas_mejora,p.nombre AS periodo,s.nombre AS asignatura "
				"FROM observaciones_periodo o JOIN asignaturas s ON s.id_asignatura=o.id_asignatura "
				"JOIN periodos p ON p.id_periodo=o.id_periodo WHERE o.id_estudiante=:estudiante "
				"ORDER BY p.fecha_inicio DESC,p.numero DESC"
			),
			{"estudiante": id_estudiante},
		).mappings().all()
		detalles[id_estudiante] = {
			"asignaturas": list(por_materia.values()), "asistencias": asistencias,
			"tareas": tareas, "temas": temas, "observaciones": observaciones,
		}
	return render_template(
		"acudiente/informe.html", estudiantes=estudiantes,
		mensajes_pendientes=mensajes_pendientes, detalles=detalles,
	)
