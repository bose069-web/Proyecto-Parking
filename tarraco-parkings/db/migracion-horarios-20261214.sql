-- =====================================================================
--  Migración del horario semanal de los parkings · 14/12/2026
--
--  Añade a PARKING los tres campos que permiten declarar un horario real
--  (días de la semana y franja de apertura), además del texto `horario`
--  que se muestra en la web.
--
--  - dias_semana: días ISO-8601 separados por comas (1 lunes ... 7 domingo).
--  - hora_apertura / hora_cierre: franja diaria en que el parking está
--    abierto. Los tres campos a NULL = abierto 24 horas (comportamiento
--    anterior, el de los parkings que ya existían).
--
--  Es idempotente: se puede aplicar sobre una base ya creada sin perder
--  datos. El parking 3 (Estació de Trens) tenía el texto «06:00 - 23:00»;
--  se convierte a horario estructurado para que la restricción sea real.
--
--  Uso:
--    docker compose exec -T db mariadb -utarrapo -p"$DB_PASSWORD" \
--        tarraco_parkings < db/migracion-horarios-20261214.sql
-- =====================================================================

USE tarraco_parkings;

ALTER TABLE PARKING
  ADD COLUMN IF NOT EXISTS dias_semana   VARCHAR(20) NULL AFTER horario,
  ADD COLUMN IF NOT EXISTS hora_apertura TIME        NULL AFTER dias_semana,
  ADD COLUMN IF NOT EXISTS hora_cierre   TIME        NULL AFTER hora_apertura;

UPDATE PARKING
   SET dias_semana   = '1,2,3,4,5,6,7',
       hora_apertura = '06:00:00',
       hora_cierre   = '23:00:00',
       horario       = 'Todos los días de 06:00 a 23:00'
 WHERE id_parking = 3
   AND dias_semana IS NULL
   AND hora_apertura IS NULL
   AND hora_cierre IS NULL
   AND horario = '06:00 - 23:00';
