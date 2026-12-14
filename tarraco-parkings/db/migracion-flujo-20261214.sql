-- =====================================================================
--  Migración del flujo de entrada y salida · 14/12/2026
--
--  Qué arregla
--  -----------
--  El seed antiguo dejaba una reserva EN_CURSO con fechas relativas al día
--  en que se creó la base. Al pasar los días, ese coche seguía «dentro» para
--  siempre: al reservar y pagar otra vez, el control de acceso respondía
--  «El vehículo ya consta dentro de un parking» y la barrera no recibía
--  ninguna orden. La misma trampa dejaban las pruebas de clase que entraban
--  y no registraban la salida.
--
--  Qué hace
--  --------
--  1. Cierra como FINALIZADA toda reserva EN_CURSO cuya salida prevista ya
--     ha pasado, con salida real igual a la prevista y sin exceso. No toca
--     una estancia que todavía esté en plazo.
--  2. Libera las plazas OCUPADA que no tengan ninguna reserva EN_CURSO.
--
--  Es idempotente: si no hay nada obsoleto, actualiza cero filas. Se puede
--  aplicar sobre una base con datos:
--
--    docker compose exec -T db mariadb -utarrapo -p"$DB_PASSWORD" \
--        tarraco_parkings < db/migracion-flujo-20261214.sql
-- =====================================================================

USE tarraco_parkings;

UPDATE RESERVA
   SET estado = 'FINALIZADA',
       fecha_hora_salida_real = fecha_hora_salida_prevista,
       importe_exceso = 0.00,
       observaciones = CONCAT_WS(
           ' ',
           NULLIF(observaciones, ''),
           '[cierre de una estancia obsoleta de laboratorio, 2026-12-14]'
       )
 WHERE estado = 'EN_CURSO'
   AND fecha_hora_salida_prevista < NOW();

UPDATE PLAZA pl
  LEFT JOIN RESERVA r
         ON r.id_plaza = pl.id_plaza
        AND r.estado = 'EN_CURSO'
   SET pl.estado = 'LIBRE'
 WHERE pl.estado = 'OCUPADA'
   AND r.id_reserva IS NULL;
