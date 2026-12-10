-- =====================================================================
--  Migración de seguridad · Sprint 3
--
--  Se puede aplicar sobre una base ya creada sin perder datos. Es
--  idempotente: si la tabla ya existe, no hace nada.
--
--  Uso:
--    docker compose exec -T db mariadb -utarrapo -p"$DB_PASSWORD" \
--        tarraco_parkings < db/migracion-seguridad.sql
-- =====================================================================

USE tarraco_parkings;

CREATE TABLE IF NOT EXISTS INTENTO_LOGIN (
  id_intento  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  email       VARCHAR(120)    NOT NULL,
  ip          VARCHAR(45)         NULL,
  exito       TINYINT(1)      NOT NULL DEFAULT 0,
  fecha       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id_intento),
  KEY idx_intento_email_fecha (email, fecha),
  KEY idx_intento_fecha (fecha)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Intentos de acceso para frenar la fuerza bruta. Se limpian solos.';
