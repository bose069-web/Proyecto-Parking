<?php
declare(strict_types=1);

/**
 * Control de acceso: decide si una matrícula puede entrar o salir.
 *
 * La matrícula llega tecleada (access-control.php) o leída por la cámara
 * (camara.php, ocr.php y api/acceso.php). Si el paso se autoriza, se avisa al
 * puente MQTT para que abra la barrera (Sprint 3). Cada intento, autorizado o
 * no, queda registrado en REGISTRO_ACCESO.
 */
final class AccessControl
{
    private const MARGEN_ENTRADA = 30; // minutos antes de la hora prevista
    private const MARGEN_SALIDA  = 15; // minutos de gracia al salir

    /**
     * Los dos márgenes están en config.php (`business.margen_entrada` y
     * `business.margen_salida`) y las constantes son el valor por defecto.
     * Se acotan para que un valor absurdo no deje el simulador inservible.
     */
    private static function margenEntrada(): int
    {
        return max(0, min(240, (int) app_config('business.margen_entrada', self::MARGEN_ENTRADA)));
    }

    private static function margenSalida(): int
    {
        return max(0, min(240, (int) app_config('business.margen_salida', self::MARGEN_SALIDA)));
    }

    /**
     * @return array{ok:bool, mensaje:string, reserva:?array, exceso:?array, id:int, barrera?:array}
     */
    public static function entrada(int $idParking, string $matricula, ?int $soloCliente = null): array
    {
        $placa    = Vehicle::normalizarMatricula($matricula);
        $parking  = Parking::find($idParking);
        $vehiculo = Vehicle::findByMatricula($placa);

        // Si la petición viene de un cliente, solo puede mover sus vehículos.
        if ($soloCliente !== null && $vehiculo !== null && (int) $vehiculo['id_cliente'] !== $soloCliente) {
            throw new DomainException('Ese vehículo no está en tu cuenta.');
        }

        if ($parking === null || (int) $parking['activo'] !== 1) {
            throw new DomainException('El parking no existe o está fuera de servicio.');
        }
        if ($placa === '') {
            throw new DomainException('Escribe una matrícula.');
        }

        $resultado = Database::transaction(function (PDO $pdo) use ($idParking, $parking, $placa, $vehiculo): array {
            // La entrada solo se permite con el parking abierto según su horario
            // semanal. Si no tiene horario estructurado, está abierto 24 h.
            // La salida (abajo) no mira el horario: un coche dentro tiene que
            // poder salir a cualquier hora, aunque el parking esté cerrado.
            $ahoraParking = (string) $pdo->query('SELECT NOW()')->fetchColumn();
            if (!Parking::abiertoEn($parking, $ahoraParking)) {
                $motivo = 'El parking está cerrado ahora. Horario: ' . Parking::horarioDe($parking) . '.';
                $id = self::registrar($pdo, $idParking,
                    $vehiculo !== null ? (int) $vehiculo['id_vehiculo'] : null, null,
                    $placa, 'ENTRADA', false, $motivo);

                return [
                    'ok'      => false,
                    'mensaje' => $motivo,
                    'reserva' => null,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }

            if ($vehiculo === null) {
                $id = self::registrar($pdo, $idParking, null, null, $placa, 'ENTRADA', false,
                    'La matrícula no corresponde a ningún vehículo registrado.');

                return [
                    'ok'      => false,
                    'mensaje' => 'La matrícula no está registrada.',
                    'reserva' => null,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }

            // Un coche solo puede estar dentro de un parking a la vez. Si ya
            // está dentro, el mensaje dice en cuál: así se entiende que primero
            // hay que registrar la salida y no parece que la entrada esté rota.
            $dentro = $pdo->prepare(
                "SELECT r.id_parking, p.nombre
                   FROM RESERVA r
                   JOIN PARKING p ON p.id_parking = r.id_parking
                  WHERE r.id_vehiculo = :vehiculo AND r.estado = 'EN_CURSO'
                  ORDER BY r.fecha_hora_entrada_real DESC
                  LIMIT 1"
            );
            $dentro->execute(['vehiculo' => (int) $vehiculo['id_vehiculo']]);
            $estancia = $dentro->fetch(PDO::FETCH_ASSOC);

            if ($estancia !== false) {
                $motivo = sprintf(
                    'El vehículo ya consta dentro de %s. Registra la salida antes de volver a entrar.',
                    $estancia['nombre']
                );
                $id = self::registrar($pdo, $idParking, (int) $vehiculo['id_vehiculo'], null,
                    $placa, 'ENTRADA', false, $motivo);

                return [
                    'ok'      => false,
                    'mensaje' => $motivo,
                    'reserva' => null,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }

            $reserva = self::reservaParaEntrada($pdo, (int) $vehiculo['id_vehiculo'], $idParking);

            if ($reserva === null) {
                $pendiente = self::reservaPendiente($pdo, (int) $vehiculo['id_vehiculo'], $idParking);
                $futura    = self::reservaFutura($pdo, (int) $vehiculo['id_vehiculo'], $idParking);

                // El motivo tiene que decir la verdad: una reserva que existe
                // pero empieza más tarde no es «no hay reserva», y un cliente
                // con plaza confirmada merece saber desde cuándo puede entrar.
                if ($pendiente !== null) {
                    $motivo = 'La reserva existe pero el pago no está confirmado.';
                } elseif ($futura !== null) {
                    $desde = date('H:i', strtotime($futura['fecha_hora_entrada_prevista'])
                        - self::margenEntrada() * 60);
                    $motivo = sprintf(
                        'Tu reserva empieza a las %s; podrás entrar a partir de las %s.',
                        date('H:i', strtotime($futura['fecha_hora_entrada_prevista'])),
                        $desde
                    );
                } else {
                    $motivo = 'No hay ninguna reserva activa para este vehículo en este parking.';
                }

                $id = self::registrar($pdo, $idParking, (int) $vehiculo['id_vehiculo'],
                    $pendiente['id_reserva'] ?? $futura['id_reserva'] ?? null, $placa, 'ENTRADA', false, $motivo);

                return [
                    'ok'      => false,
                    // El motivo ya es una frase completa: no se le añade punto.
                    'mensaje' => ucfirst($motivo),
                    'reserva' => $pendiente ?? $futura,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }

            $pdo->prepare(
                "UPDATE RESERVA
                    SET estado = 'EN_CURSO', fecha_hora_entrada_real = NOW()
                  WHERE id_reserva = :id"
            )->execute(['id' => $reserva['id_reserva']]);

            if ($reserva['id_plaza'] !== null) {
                $pdo->prepare("UPDATE PLAZA SET estado = 'OCUPADA' WHERE id_plaza = :id")
                    ->execute(['id' => $reserva['id_plaza']]);
            }

            $id = self::registrar($pdo, $idParking, (int) $vehiculo['id_vehiculo'],
                (int) $reserva['id_reserva'], $placa, 'ENTRADA', true, null);

            // Se relee la reserva: si se devolviera la fila leída antes del
            // UPDATE, la pantalla diría ACTIVA justo después de autorizar la
            // entrada, y la hora real no sería la que ha grabado la base.
            $stmt = $pdo->prepare(
                'SELECT r.*, pl.codigo_plaza
                   FROM RESERVA r
                   LEFT JOIN PLAZA pl ON pl.id_plaza = r.id_plaza
                  WHERE r.id_reserva = :id'
            );
            $stmt->execute(['id' => (int) $reserva['id_reserva']]);
            $reservaActualizada = $stmt->fetch(PDO::FETCH_ASSOC);
            if ($reservaActualizada) {
                $reserva = $reservaActualizada;
            }

            return [
                'ok'      => true,
                'mensaje' => 'Plaza ' . ($reserva['codigo_plaza'] ?? 'sin asignar') . ' asignada.',
                'reserva' => $reserva,
                'exceso'  => null,
                'id'      => $id,
            ];
        });

        // La orden sale después del commit: publicar dentro de la transacción
        // alargaría el bloqueo de las filas y, si el puente no responde, la
        // reserva se quedaría a medias. El resultado del aviso se devuelve
        // para que la pantalla pueda decir si la barrera lo ha recibido.
        if ($resultado['ok'] === true) {
            $resultado['barrera'] = self::avisarBarrera($idParking, $placa);
        }

        return $resultado;
    }

    /**
     * Registra la salida de un vehículo. No mira el horario del parking ni la
     * hora prevista: si el coche está dentro, se puede sacar a cualquier hora
     * (antes de lo previsto no cobra exceso; pasados 15 minutos, sí).
     *
     * @return array{ok:bool, mensaje:string, reserva:?array, exceso:?array, id:int, barrera?:array}
     */
    public static function salida(int $idParking, string $matricula, ?int $soloCliente = null): array
    {
        $placa    = Vehicle::normalizarMatricula($matricula);
        $parking  = Parking::find($idParking);
        $vehiculo = Vehicle::findByMatricula($placa);

        if ($soloCliente !== null && $vehiculo !== null && (int) $vehiculo['id_cliente'] !== $soloCliente) {
            throw new DomainException('Ese vehículo no está en tu cuenta.');
        }

        if ($parking === null || (int) $parking['activo'] !== 1) {
            throw new DomainException('El parking no existe o está fuera de servicio.');
        }
        if ($placa === '') {
            throw new DomainException('Escribe una matrícula.');
        }
        $resultado = Database::transaction(function (PDO $pdo) use ($idParking, $parking, $placa, $vehiculo): array {
            if ($vehiculo === null) {
                $id = self::registrar($pdo, $idParking, null, null, $placa, 'SALIDA', false,
                    'La matrícula no corresponde a ningún vehículo registrado.');

                return [
                    'ok'      => false,
                    'mensaje' => 'La matrícula no está registrada.',
                    'reserva' => null,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }
            $stmt = $pdo->prepare(
                "SELECT r.*, t.precio_hora, t.porcentaje_gestion, pl.codigo_plaza
                   FROM RESERVA r
                   JOIN TARIFA t      ON t.id_tarifa = r.id_tarifa
                   LEFT JOIN PLAZA pl ON pl.id_plaza = r.id_plaza
                  WHERE r.id_vehiculo = :vehiculo
                    AND r.id_parking = :parking
                    AND r.estado = 'EN_CURSO'
                  ORDER BY r.fecha_hora_entrada_real DESC
                  LIMIT 1
                  FOR UPDATE"
            );
            $stmt->execute([
                'vehiculo' => (int) $vehiculo['id_vehiculo'],
                'parking'  => $idParking,
            ]);
            $reserva = $stmt->fetch(PDO::FETCH_ASSOC);

            if (!$reserva) {
                // Si está dentro de otro parking, se dice cuál: con el mensaje
                // genérico el cliente puede pensar que la salida está prohibida.
                $otro = $pdo->prepare(
                    "SELECT p.nombre
                       FROM RESERVA r
                       JOIN PARKING p ON p.id_parking = r.id_parking
                      WHERE r.id_vehiculo = :vehiculo AND r.estado = 'EN_CURSO'
                      ORDER BY r.fecha_hora_entrada_real DESC
                      LIMIT 1"
                );
                $otro->execute(['vehiculo' => (int) $vehiculo['id_vehiculo']]);
                $nombreOtro = $otro->fetchColumn();

                $motivo = $nombreOtro !== false
                    ? sprintf(
                        'El vehículo está dentro de %s, no de %s. Selecciona %s para registrar la salida.',
                        $nombreOtro,
                        $parking['nombre'],
                        $nombreOtro
                    )
                    : 'No consta una entrada en curso para este vehículo.';

                $id = self::registrar($pdo, $idParking, (int) $vehiculo['id_vehiculo'], null,
                    $placa, 'SALIDA', false, $motivo);

                return [
                    'ok'      => false,
                    'mensaje' => $motivo,
                    'reserva' => null,
                    'exceso'  => null,
                    'id'      => $id,
                ];
            }

            $ahora  = (string) $pdo->query('SELECT NOW()')->fetchColumn();
            $exceso = Payment::exceso(
                (float) $reserva['precio_hora'],
                (string) $reserva['fecha_hora_salida_prevista'],
                $ahora,
                self::margenSalida()
            );

            $estado = $exceso['importe'] > 0 ? 'CON_EXCESO' : 'FINALIZADA';

            $pdo->prepare(
                'UPDATE RESERVA
                    SET estado = :estado,
                        fecha_hora_salida_real = :ahora,
                        importe_exceso = :exceso
                  WHERE id_reserva = :id'
            )->execute([
                'estado' => $estado,
                'ahora'  => $ahora,
                'exceso' => $exceso['importe'],
                'id'     => $reserva['id_reserva'],
            ]);

            if ($exceso['importe'] > 0) {
                $metodo = self::metodoDeReserva($pdo, (int) $reserva['id_reserva'], (int) $reserva['id_cliente']);

                Payment::registrar(
                    (int) $reserva['id_reserva'],
                    $metodo,
                    'EXCESO',
                    $exceso['importe'],
                    'CONFIRMADO'
                );
            }

            if ($reserva['id_plaza'] !== null) {
                $pdo->prepare("UPDATE PLAZA SET estado = 'LIBRE' WHERE id_plaza = :id")
                    ->execute(['id' => $reserva['id_plaza']]);
            }

            $observacion = $exceso['importe'] > 0
                ? sprintf('Exceso de %d min (%d h): %s', $exceso['minutos'], $exceso['horas'], money($exceso['importe']))
                : null;

            $id = self::registrar($pdo, $idParking, (int) $vehiculo['id_vehiculo'],
                (int) $reserva['id_reserva'], $placa, 'SALIDA', true, null, $observacion);

            // Igual que en la entrada: se relee la reserva para que la pantalla
            // muestre el estado en que ha quedado de verdad.
            $stmt = $pdo->prepare(
                'SELECT r.*, pl.codigo_plaza
                   FROM RESERVA r
                   LEFT JOIN PLAZA pl ON pl.id_plaza = r.id_plaza
                  WHERE r.id_reserva = :id'
            );
            $stmt->execute(['id' => (int) $reserva['id_reserva']]);
            $reservaActualizada = $stmt->fetch(PDO::FETCH_ASSOC);
            if ($reservaActualizada) {
                $reserva = $reservaActualizada;
            }

            return [
                'ok'      => true,
                'mensaje' => $exceso['importe'] > 0
                    ? sprintf('Exceso de %d h: %s.', $exceso['horas'], money($exceso['importe']))
                    : 'Dentro del tiempo previsto.',
                'reserva' => $reserva,
                'exceso'  => $exceso,
                'id'      => $id,
            ];
        });

        // La barrera tiene que abrirse también al salir. Mismo criterio que en
        // la entrada: solo si la operación ha ido bien y ya está confirmada.
        if ($resultado['ok'] === true) {
            $resultado['barrera'] = self::avisarBarrera($idParking, $placa);
        }

        return $resultado;
    }

    /**
     * Historial de accesos. Con `$idParkings` distinto de null se limita a
     * esos parkings (ámbito de un administrador de parking).
     *
     * @param list<int>|null $idParkings
     */
    public static function historial(?int $idParking = null, int $limit = 100, ?array $idParkings = null): array
    {
        $sql = 'SELECT a.*, p.nombre AS parking_nombre, v.marca, v.modelo
                  FROM REGISTRO_ACCESO a
                  JOIN PARKING p  ON p.id_parking = a.id_parking
                  LEFT JOIN VEHICULO v ON v.id_vehiculo = a.id_vehiculo
                 WHERE 1 = 1';
        $params = [];

        if ($idParking !== null) {
            $sql .= ' AND a.id_parking = :parking';
            $params['parking'] = $idParking;
        }

        if ($idParkings !== null) {
            $ids = array_values(array_unique(array_map('intval', $idParkings)));
            if ($ids === []) {
                $sql .= ' AND 1 = 0';
            } else {
                $ph = [];
                foreach ($ids as $i => $id) {
                    $ph[] = ':pk' . $i;
                    $params['pk' . $i] = $id;
                }
                $sql .= ' AND a.id_parking IN (' . implode(', ', $ph) . ')';
            }
        }

        $sql .= ' ORDER BY a.fecha_hora DESC LIMIT ' . max(1, min(500, $limit));

        $stmt = Database::connection()->prepare($sql);
        $stmt->execute($params);

        return $stmt->fetchAll();
    }

    private static function reservaParaEntrada(PDO $pdo, int $idVehiculo, int $idParking): ?array
    {
        $margen = self::margenEntrada();

        $sql = "SELECT r.*, pl.codigo_plaza, t.precio_hora
                  FROM RESERVA r
                  LEFT JOIN PLAZA pl ON pl.id_plaza = r.id_plaza
                  JOIN TARIFA t     ON t.id_tarifa = r.id_tarifa
                 WHERE r.id_vehiculo = :vehiculo
                   AND r.id_parking = :parking
                   AND r.estado = 'ACTIVA'
                   AND r.fecha_hora_entrada_prevista <= DATE_ADD(NOW(), INTERVAL {$margen} MINUTE)
                   AND r.fecha_hora_salida_prevista >= NOW()
                 ORDER BY r.fecha_hora_entrada_prevista
                 LIMIT 1
                 FOR UPDATE";

        $stmt = $pdo->prepare($sql);
        $stmt->execute(['vehiculo' => $idVehiculo, 'parking' => $idParking]);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return $row ?: null;
    }

    private static function reservaPendiente(PDO $pdo, int $idVehiculo, int $idParking): ?array
    {
        $stmt = $pdo->prepare(
            "SELECT * FROM RESERVA
              WHERE id_vehiculo = :vehiculo AND id_parking = :parking
                AND estado = 'PENDIENTE_PAGO'
                AND fecha_hora_salida_prevista >= NOW()
              ORDER BY fecha_hora_entrada_prevista
              LIMIT 1"
        );
        $stmt->execute(['vehiculo' => $idVehiculo, 'parking' => $idParking]);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return $row ?: null;
    }

    /**
     * Reserva pagada cuya franja todavía no ha empezado. Sirve para explicar
     * al cliente que su plaza existe y cuándo podrá entrar, en lugar de
     * contestar «no tienes reserva», que sería mentira.
     */
    private static function reservaFutura(PDO $pdo, int $idVehiculo, int $idParking): ?array
    {
        // El margen es un entero acotado de la configuración, no un dato del
        // usuario: se interpola como en reservaParaEntrada() para que la consulta
        // no lleve un marcador que no aporta nada.
        $margen = self::margenEntrada();

        $stmt = $pdo->prepare(
            "SELECT * FROM RESERVA
              WHERE id_vehiculo = :vehiculo AND id_parking = :parking
                AND estado = 'ACTIVA'
                AND fecha_hora_entrada_prevista > DATE_ADD(NOW(), INTERVAL {$margen} MINUTE)
                AND fecha_hora_salida_prevista >= NOW()
              ORDER BY fecha_hora_entrada_prevista
              LIMIT 1"
        );
        $stmt->execute(['vehiculo' => $idVehiculo, 'parking' => $idParking]);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return $row ?: null;
    }

    private static function metodoDeReserva(PDO $pdo, int $idReserva, int $idCliente): int
    {
        $stmt = $pdo->prepare(
            "SELECT id_metodo_pago FROM PAGO
              WHERE id_reserva = :id AND tipo_pago = 'RESERVA'
              ORDER BY id_pago DESC LIMIT 1"
        );
        $stmt->execute(['id' => $idReserva]);
        $metodo = $stmt->fetchColumn();
        if ($metodo !== false) {
            return (int) $metodo;
        }

        $defecto = Payment::metodoPorDefecto($idCliente);
        if ($defecto === null) {
            throw new DomainException('El cliente no tiene ningún método de pago activo.');
        }

        return (int) $defecto['id_metodo_pago'];
    }

    /**
     * Avisa al puente de que la barrera del parking tiene que abrirse.
     *
     * La barrera es una comodidad, no un requisito: si el puente no responde,
     * la entrada ya está registrada y confirmada, así que se anota el fallo y
     * se sigue. Nunca lanza una excepción ni deja la operación a medias.
     *
     * Se desactiva dejando `mqtt.puente_url` vacío (es el valor por defecto en
     * el Sprint 2, donde no hay broker). En la VM se enciende desde el `.env`.
     *
     * @return array{enviada:bool, configurada:bool, estado:string, aviso?:string}
     */
    /**
     * Parkings con una barrera anunciada, según el puente (GET /salud).
     *
     * Devuelve null si no hay puente o no contesta en medio segundo: entonces
     * la pantalla funciona como siempre. Sirve para proponer por defecto el
     * parking donde está la placa y no el primero por orden alfabético.
     *
     * @return list<int>|null
     */
    public static function parkingsConBarrera(): ?array
    {
        $url = trim((string) app_config('mqtt.puente_url', ''));
        if ($url === '' || !function_exists('curl_init')) {
            return null;
        }
        $salud = preg_replace('#/obre/?$#', '', $url) . '/salud';

        try {
            $ch = curl_init($salud);
            curl_setopt_array($ch, [
                CURLOPT_RETURNTRANSFER    => true,
                CURLOPT_CONNECTTIMEOUT_MS => 300,
                CURLOPT_TIMEOUT_MS        => 500,
                CURLOPT_PROXY             => '',
                CURLOPT_FOLLOWLOCATION    => false,
            ]);
            $respuesta = curl_exec($ch);
            $codigo = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
            curl_close($ch);
        } catch (Throwable) {
            return null;
        }
        if ($respuesta === false || $codigo !== 200) {
            return null;
        }
        $datos = json_decode((string) $respuesta, true);
        if (!is_array($datos) || !is_array($datos['barreras'] ?? null)) {
            return null;   // puente antiguo, sin la lista
        }

        return array_values(array_map('intval', array_keys($datos['barreras'])));
    }

    private static function avisarBarrera(int $idParking, string $matricula): array
    {
        $url = trim((string) app_config('mqtt.puente_url', ''));
        if ($url === '') {
            return ['enviada' => false, 'configurada' => false, 'estado' => 'sin_configurar'];
        }
        if (!function_exists('curl_init')) {
            error_log('Barrera: la extensión curl de PHP no está disponible; no se avisa al puente.');
            return ['enviada' => false, 'configurada' => true, 'estado' => 'sin_curl'];
        }

        $token  = (string) app_config('mqtt.puente_token', '');
        $cuerpo = json_encode(
            ['parking' => $idParking, 'matricula' => $matricula],
            JSON_UNESCAPED_UNICODE
        );

        try {
            $ch = curl_init($url);
            $opciones = [
                CURLOPT_POST              => true,
                CURLOPT_POSTFIELDS        => (string) $cuerpo,
                CURLOPT_HTTPHEADER        => ['Content-Type: application/json'],
                CURLOPT_RETURNTRANSFER    => true,
                CURLOPT_CONNECTTIMEOUT_MS => 500,
                CURLOPT_TIMEOUT_MS        => 2000,
                // El puente es un servicio interno: no debe pasar por un proxy
                // de salida ni seguir redirecciones.
                CURLOPT_PROXY             => '',
                CURLOPT_FOLLOWLOCATION    => false,
            ];
            if ($token !== '') {
                $opciones[CURLOPT_HTTPHEADER][] = 'X-Tarraco-Token: ' . $token;
            }
            curl_setopt_array($ch, $opciones);

            $respuesta = curl_exec($ch);
            $codigo    = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
            $fallo     = curl_error($ch);
            curl_close($ch);
        } catch (Throwable $e) {
            error_log(sprintf(
                'Barrera parking=%d matricula=%s: error al llamar al puente: %s',
                $idParking,
                $matricula,
                $e->getMessage()
            ));
            return ['enviada' => false, 'configurada' => true, 'estado' => 'error'];
        }

        if ($respuesta === false || $codigo !== 200) {
            error_log(sprintf(
                'Barrera parking=%d matricula=%s: el puente no ha abierto (HTTP %d%s)',
                $idParking,
                $matricula,
                $codigo,
                $fallo !== '' ? ', ' . $fallo : ''
            ));
            return ['enviada' => false, 'configurada' => true, 'estado' => 'error'];
        }

        $nombre = static function (int $id): string {
            $p = Parking::find($id);
            return $p !== null ? (string) $p['nombre'] : 'parking ' . $id;
        };

        // El puente dice si en ese parking hay alguna barrera anunciada. Si no
        // la hay, la orden llega al broker pero no la recibe nadie: pasaba al
        // probar a mano en otro parking que el de la placa (la prueba
        // automática siempre usa el 1). Un puente antiguo no manda el campo y
        // se da por buena la orden, como antes.
        $datos = json_decode((string) $respuesta, true);
        $publicado = is_array($datos) && is_array($datos['publicado'] ?? null) ? $datos['publicado'] : [];
        if (($publicado['barrera_en_parking'] ?? true) === false) {
            $conBarrera = array_map(
                static fn ($id): string => $nombre((int) $id),
                is_array($publicado['parkings_con_barrera'] ?? null) ? $publicado['parkings_con_barrera'] : []
            );
            error_log(sprintf(
                'Barrera parking=%d matricula=%s: no hay ninguna barrera en ese parking (las hay en: %s)',
                $idParking,
                $matricula,
                $conBarrera === [] ? 'ninguno' : implode(', ', $conBarrera)
            ));

            return [
                'enviada'     => false,
                'configurada' => true,
                'estado'      => 'sin_barrera',
                'aviso'       => sprintf(
                    'El movimiento se ha registrado, pero en %s no hay ninguna barrera conectada: la orden no la recibe nadie. %s',
                    $nombre($idParking),
                    $conBarrera === []
                        ? 'Ahora mismo no hay ninguna barrera anunciada en ningún parking.'
                        : 'La barrera está en ' . implode(', ', $conBarrera) . '.'
                ),
            ];
        }

        return [
            'enviada'     => true,
            'configurada' => true,
            'estado'      => 'enviada',
            'aviso'       => 'Orden de apertura enviada a la barrera de ' . $nombre($idParking) . '.',
        ];
    }

    private static function registrar(
        PDO $pdo,
        int $idParking,
        ?int $idVehiculo,
        ?int $idReserva,
        string $matricula,
        string $movimiento,
        bool $autorizado,
        ?string $motivo,
        ?string $observaciones = null
    ): int {
        $stmt = $pdo->prepare(
            'INSERT INTO REGISTRO_ACCESO
                (id_parking, id_vehiculo, id_reserva, matricula_leida, tipo_movimiento,
                 fecha_hora, autorizado, motivo_denegacion, observaciones)
             VALUES
                (:parking, :vehiculo, :reserva, :matricula, :movimiento,
                 NOW(), :autorizado, :motivo, :observaciones)'
        );
        $stmt->execute([
            'parking'       => $idParking,
            'vehiculo'      => $idVehiculo,
            'reserva'       => $idReserva,
            'matricula'     => $matricula,
            'movimiento'    => $movimiento,
            'autorizado'    => $autorizado ? 1 : 0,
            'motivo'        => $motivo,
            'observaciones' => $observaciones,
        ]);

        return (int) $pdo->lastInsertId();
    }
}
