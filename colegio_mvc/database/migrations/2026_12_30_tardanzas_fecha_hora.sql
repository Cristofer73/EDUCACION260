-- Añade el estado Retardo y permite guardar hora además de fecha en las notas.
-- La base de datos debe tener una copia de seguridad antes de ejecutar.
SET @tipo_asistencia := (
	SELECT column_type FROM information_schema.columns
	WHERE table_schema = DATABASE() AND table_name = 'asistencias' AND column_name = 'tipo' LIMIT 1
);
SET @sql_migracion := IF(
	@tipo_asistencia IS NOT NULL AND @tipo_asistencia NOT LIKE '%Retardo%',
	"ALTER TABLE asistencias MODIFY tipo ENUM('Presente','Inasistencia','Excusa','Retardo') NOT NULL",
	'SELECT ''El estado Retardo ya existe o la tabla no está disponible'''
);
PREPARE migracion_asistencia FROM @sql_migracion;
EXECUTE migracion_asistencia;
DEALLOCATE PREPARE migracion_asistencia;

SET @tipo_fecha_calificacion := (
	SELECT data_type FROM information_schema.columns
	WHERE table_schema = DATABASE() AND table_name = 'entregas_calificaciones' AND column_name = 'fecha_calificacion' LIMIT 1
);
SET @sql_migracion := IF(
	@tipo_fecha_calificacion = 'date',
	'ALTER TABLE entregas_calificaciones MODIFY fecha_calificacion DATETIME NULL',
	'SELECT ''fecha_calificacion ya es fecha/hora o la columna no está disponible'''
);
PREPARE migracion_fecha_calificacion FROM @sql_migracion;
EXECUTE migracion_fecha_calificacion;
DEALLOCATE PREPARE migracion_fecha_calificacion;
