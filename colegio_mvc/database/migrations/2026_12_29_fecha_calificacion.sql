-- Agrega la fecha en que el docente registra o actualiza cada nota.
-- Puede ejecutarse más de una vez; solo crea la columna si aún no existe.
SET @existe_fecha_calificacion := (
	SELECT COUNT(*)
	FROM information_schema.columns
	WHERE table_schema = DATABASE()
		AND table_name = 'entregas_calificaciones'
		AND column_name = 'fecha_calificacion'
);
SET @sql_migracion := IF(
	@existe_fecha_calificacion = 0,
	'ALTER TABLE entregas_calificaciones ADD COLUMN fecha_calificacion DATE NULL AFTER fecha_entrega',
	'SELECT ''La columna fecha_calificacion ya existe'''
);
PREPARE migracion_fecha_calificacion FROM @sql_migracion;
EXECUTE migracion_fecha_calificacion;
DEALLOCATE PREPARE migracion_fecha_calificacion;
