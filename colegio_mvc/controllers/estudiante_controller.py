from flask import Blueprint, render_template
from flask_login import current_user
from sqlalchemy import text

from controllers.decorators import role_required
from models import db


estudiante_bp = Blueprint("estudiante", __name__, url_prefix="/estudiante")


@estudiante_bp.get("/")
@role_required("Estudiante")
def dashboard():
	estudiante = db.session.execute(
		text(
			"""
			SELECT e.id_estudiante, e.edad, e.id_grado,
			       g.nombre_grado, g.grupo, g.anio_lectivo
			FROM estudiantes AS e
			LEFT JOIN grados AS g ON g.id_grado = e.id_grado
			WHERE e.id_usuario = :id_usuario
			"""
		),
		{"id_usuario": current_user.id_usuario},
	).mappings().first()

	asignaturas = []
	actividades = []
	resumen = {"asignaturas": 0, "pendientes": 0, "asistencias": 0}
	if estudiante:
		parametros = {
			"id_grado": estudiante["id_grado"],
			"id_estudiante": estudiante["id_estudiante"],
		}
		resumen = db.session.execute(
			text(
				"""
				SELECT
					(SELECT COUNT(*) FROM asignaturas WHERE id_grado = :id_grado) AS asignaturas,
					(SELECT COUNT(*) FROM actividades a
					 JOIN asignaturas s ON s.id_asignatura = a.id_asignatura
					 LEFT JOIN entregas_calificaciones ec
					   ON ec.id_actividad = a.id_actividad
					  AND ec.id_estudiante = :id_estudiante
				 WHERE s.id_grado = :id_grado
				   AND a.fecha_limite >= CURRENT_DATE()
				   AND (ec.id_entrega IS NULL OR ec.realizado = 0)) AS pendientes,
					(SELECT COUNT(*) FROM asistencias WHERE id_estudiante = :id_estudiante) AS asistencias
				"""
			),
			parametros,
		).mappings().one()

		asignaturas = db.session.execute(
			text(
				"""
				SELECT a.id_asignatura, a.nombre, a.color_tarjeta, a.icono,
				       u.nombres AS docente_nombres, u.apellidos AS docente_apellidos,
				       COUNT(DISTINCT ac.id_actividad) AS total_actividades,
				       COUNT(DISTINCT CASE WHEN ec.realizado = 1 THEN ac.id_actividad END) AS actividades_realizadas,
				       COUNT(DISTINCT CASE WHEN ac.fecha_limite >= CURRENT_DATE()
				         AND (ec.id_entrega IS NULL OR ec.realizado = 0)
				         THEN ac.id_actividad END) AS pendientes,
				       AVG(ec.nota) AS promedio_actual
				FROM asignaturas AS a
				LEFT JOIN docentes AS d ON d.id_docente = a.id_docente
				LEFT JOIN usuarios AS u ON u.id_usuario = d.id_usuario
				LEFT JOIN actividades AS ac ON ac.id_asignatura = a.id_asignatura
				LEFT JOIN entregas_calificaciones AS ec
				  ON ec.id_actividad = ac.id_actividad
				 AND ec.id_estudiante = :id_estudiante
				WHERE a.id_grado = :id_grado
				GROUP BY a.id_asignatura, a.nombre, a.color_tarjeta, a.icono,
				         u.nombres, u.apellidos
				ORDER BY a.nombre
				"""
			),
			{
				"id_grado": estudiante["id_grado"],
				"id_estudiante": estudiante["id_estudiante"],
			},
		).mappings().all()

		actividades = db.session.execute(
			text(
				"""
				SELECT a.titulo, a.fecha_limite, s.nombre AS asignatura,
				       ec.realizado, ec.nota
				FROM actividades AS a
				JOIN asignaturas AS s ON s.id_asignatura = a.id_asignatura
				LEFT JOIN entregas_calificaciones AS ec
				  ON ec.id_actividad = a.id_actividad
				 AND ec.id_estudiante = :id_estudiante
				WHERE s.id_grado = :id_grado
				  AND a.fecha_limite >= CURRENT_DATE()
				ORDER BY a.fecha_limite
				LIMIT 6
				"""
			),
			parametros,
		).mappings().all()

	return render_template(
		"estudiante/dashboard.html",
		estudiante=estudiante,
		resumen=resumen,
		asignaturas=asignaturas,
		actividades=actividades,
	)
