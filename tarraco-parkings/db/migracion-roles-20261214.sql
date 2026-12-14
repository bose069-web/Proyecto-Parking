-- =====================================================================
--  Migración de roles intermedios · 14/12/2026
--
--  Añade a ADMINISTRADOR dos roles de ámbito limitado:
--    ADMIN_PARKING     administra uno o varios parkings asignados
--    AUXILIAR_PARKING  consulta y registra accesos en sus parkings
--  y la tabla ADMIN_PARKING que relaciona un administrador con los parkings
--  que tiene asignados. Los roles globales (SUPERADMIN, ADMIN, OPERADOR) no
--  necesitan filas: su ámbito es todo el sistema.
--
--  También crea cuatro cuentas de laboratorio para poder probar los roles:
--    admin.parc@tarraco.local  / AdminParc1234   ADMIN_PARKING    parking 1
--    aux.parc@tarraco.local    / AuxParc1234     AUXILIAR_PARKING parking 1
--    admin.port@tarraco.local  / AdminPort1234   ADMIN_PARKING    parking 2
--    gestor@tarraco.local      / Gestor1234      ADMIN (global)
--
--  Es idempotente: se puede aplicar sobre una base ya creada sin perder
--  datos. Uso:
--    docker compose exec -T db mariadb -utarrapo -p"$DB_PASSWORD" \
--        tarraco_parkings < db/migracion-roles-20261214.sql
-- =====================================================================

USE tarraco_parkings;

ALTER TABLE ADMINISTRADOR
  MODIFY COLUMN rol ENUM('SUPERADMIN','ADMIN','ADMIN_PARKING','AUXILIAR_PARKING','OPERADOR')
  NOT NULL DEFAULT 'ADMIN';

CREATE TABLE IF NOT EXISTS ADMIN_PARKING (
  id_admin    INT UNSIGNED NOT NULL,
  id_parking  INT UNSIGNED NOT NULL,
  fecha_alta  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id_admin, id_parking),
  KEY idx_admin_parking_parking (id_parking),
  CONSTRAINT fk_admin_parking_admin
    FOREIGN KEY (id_admin) REFERENCES ADMINISTRADOR (id_admin)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_admin_parking_parking
    FOREIGN KEY (id_parking) REFERENCES PARKING (id_parking)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Asignación de parkings a administradores de ámbito limitado.';

INSERT IGNORE INTO ADMINISTRADOR (nombre, email, password_hash, rol, activo, fecha_alta) VALUES
  ('Administrador Parc Central', 'admin.parc@tarraco.local',
   '$2y$12$0E/NJboNgSgZPp500Z37De7xX6AmdIMHnrr1zT27txcFPg1QhMkKG', 'ADMIN_PARKING', 1, '2026-12-14 09:00:00'),
  ('Auxiliar Parc Central', 'aux.parc@tarraco.local',
   '$2y$12$fEDW0ht5ZFNcHAa/gYZRU.jB4Ls38SgyPlJBwIuavpYh6GFn4zq7S', 'AUXILIAR_PARKING', 1, '2026-12-14 09:05:00'),
  ('Administrador Port Esportiu', 'admin.port@tarraco.local',
   '$2y$12$wEHMdUuVNylCfofE2EfxauMLueHle2xGCWQc9R.T4c7/pI7R31jnG', 'ADMIN_PARKING', 1, '2026-12-14 09:10:00'),
  ('Gestor global', 'gestor@tarraco.local',
   '$2y$12$okpRgVlGa/v67BPtluOm/eldNZ942Dm3fv.MYuqvXjXouC74vNK9C', 'ADMIN', 1, '2026-12-14 09:15:00');

INSERT IGNORE INTO ADMIN_PARKING (id_admin, id_parking)
SELECT id_admin, 1 FROM ADMINISTRADOR WHERE email = 'admin.parc@tarraco.local';

INSERT IGNORE INTO ADMIN_PARKING (id_admin, id_parking)
SELECT id_admin, 1 FROM ADMINISTRADOR WHERE email = 'aux.parc@tarraco.local';

INSERT IGNORE INTO ADMIN_PARKING (id_admin, id_parking)
SELECT id_admin, 2 FROM ADMINISTRADOR WHERE email = 'admin.port@tarraco.local';
