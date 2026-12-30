-- Guarda el parentesco del acudiente asociado a cada estudiante.
-- Puede ejecutarse más de una vez; solo crea la columna si aún no existe.
SET @existe_parentesco_estudiante := (
	SELECT COUNT(*)
	FROM information_schema.columns
	WHERE table_schema = DATABASE()
		AND table_name = 'estudiantes'
		AND column_name = 'parentesco'
);
SET @sql_migracion := IF(
	@existe_parentesco_estudiante = 0,
	'ALTER TABLE estudiantes ADD COLUMN parentesco VARCHAR(20) NULL AFTER id_acudiente',
	'SELECT ''La columna parentesco ya existe'''
);
PREPARE migracion_parentesco_estudiante FROM @sql_migracion;
EXECUTE migracion_parentesco_estudiante;
DEALLOCATE PREPARE migracion_parentesco_estudiante;