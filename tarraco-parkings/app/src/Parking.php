<?php
declare(strict_types=1);

/**
 * Parkings, plazas y tarifas.
 *
 * La disponibilidad no se guarda como estado de la plaza: se calcula
 * comparando la franja pedida con las reservas que ya la ocupan. Así no
 * hay dos verdades que puedan contradecirse.
 */
final class Parking
{
    /** Días de la semana en ISO-8601: 1 lunes ... 7 domingo. */
    public const DIAS_SEMANA = [
        1 => 'Lunes',
        2 => 'Martes',
        3 => 'Miércoles',
        4 => 'Jueves',
        5 => 'Viernes',
        6 => 'Sábado',
        7 => 'Domingo',
    ];

    public static function allActive(): array
    {
        $stmt = Database::connection()->query(
            'SELECT * FROM PARKING WHERE activo = 1 ORDER BY nombre'
        );

        return $stmt->fetchAll();
    }

    public static function all(): array
    {
        return Database::connection()
            ->query('SELECT * FROM PARKING ORDER BY nombre')
            ->fetchAll();
    }

    public static function find(int $id): ?array
    {
        $stmt = Database::connection()->prepare('SELECT * FROM PARKING WHERE id_parking = :id LIMIT 1');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();

        return $row ?: null;
    }

    /**
     * Horario semanal estructurado del parking, o null si abre 24 horas.
     *
     * @return array{dias:list<int>, apertura:string, cierre:string}|null
     */
    public static function horarioSemanal(array $parking): ?array
    {
        $apertura = trim((string) ($parking['hora_apertura'] ?? ''));
        $cierre   = trim((string) ($parking['hora_cierre'] ?? ''));
        $diasTxt  = trim((string) ($parking['dias_semana'] ?? ''));
        if ($apertura === '' || $cierre === '' || $diasTxt === '') {
            return null;
        }

        $dias = [];
        foreach (explode(',', $diasTxt) as $d) {
            $n = (int) trim($d);
            if ($n >= 1 && $n <= 7) {
                $dias[$n] = $n;
            }
        }
        if ($dias === []) {
            return null;
        }
        sort($dias);

        return [
            'dias'     => array_values($dias),
            'apertura' => substr($apertura, 0, 5),
            'cierre'   => substr($cierre, 0, 5),
        ];
    }

    /**
     * Texto legible de un horario semanal. Null = abierto 24 horas.
     *
     * @param array{dias:list<int>, apertura:string, cierre:string}|null $horario
     */
    public static function textoHorario(?array $horario): string
    {
        if ($horario === null) {
            return '24 h';
        }

        $dias = $horario['dias'];
        $nombres = self::DIAS_SEMANA;
        $cuantos = count($dias);
        $contiguos = $cuantos >= 3 && ($dias[$cuantos - 1] - $dias[0] === $cuantos - 1);

        if ($cuantos === 7) {
            $etiqueta = 'Todos los días';
        } elseif ($contiguos) {
            $etiqueta = $nombres[$dias[0]] . ' a ' . mb_strtolower($nombres[$dias[$cuantos - 1]], 'UTF-8');
        } elseif ($cuantos === 2) {
            $etiqueta = $nombres[$dias[0]] . ' y ' . mb_strtolower($nombres[$dias[1]], 'UTF-8');
        } elseif ($cuantos === 1) {
            $etiqueta = $nombres[$dias[0]];
        } else {
            $ultimo = array_pop($dias);
            $partes = array_map(static fn (int $d): string => $nombres[$d], $dias);
            $etiqueta = implode(', ', $partes) . ' y ' . mb_strtolower($nombres[$ultimo], 'UTF-8');
        }

        return $etiqueta . ' de ' . $horario['apertura'] . ' a ' . $horario['cierre'];
    }

    /** Texto del horario de un parking tal como lo devuelve la base. */
    public static function horarioDe(array $parking): string
    {
        return self::textoHorario(self::horarioSemanal($parking));
    }

    /**
     * Lee el horario del formulario. Acepta los campos nuevos (modo_horario,
     * dias_semana[], hora_apertura, hora_cierre) y, por compatibilidad, que
     * solo venga el antiguo campo de texto `horario`: entonces es 24 horas.
     *
     * @return array{ok:bool, error:?string, horario:?array}
     */
    public static function leerHorario(array $data): array
    {
        $modo = (string) ($data['modo_horario'] ?? '');
        $hayEstructura = !empty($data['dias_semana'])
            || trim((string) ($data['hora_apertura'] ?? '')) !== ''
            || trim((string) ($data['hora_cierre'] ?? '')) !== '';
        $semanal = $modo === 'semanal' || ($modo === '' && $hayEstructura);

        if (!$semanal) {
            return ['ok' => true, 'error' => null, 'horario' => null];
        }

        $diasRaw = $data['dias_semana'] ?? [];
        if (is_string($diasRaw)) {
            $diasRaw = explode(',', $diasRaw);
        }
        if (!is_array($diasRaw)) {
            $diasRaw = [];
        }

        $dias = [];
        foreach ($diasRaw as $d) {
            $n = (int) $d;
            if ($n >= 1 && $n <= 7) {
                $dias[$n] = $n;
            }
        }
        if ($dias === []) {
            return [
                'ok' => false,
                'error' => 'Marca al menos un día de apertura del parking.',
                'horario' => null,
            ];
        }
        sort($dias);

        $apertura = self::normalizaHora((string) ($data['hora_apertura'] ?? ''));
        $cierre   = self::normalizaHora((string) ($data['hora_cierre'] ?? ''));
        if ($apertura === null || $cierre === null) {
            return [
                'ok' => false,
                'error' => 'Indica la hora de apertura y la de cierre en formato HH:MM.',
                'horario' => null,
            ];
        }
        if ($apertura >= $cierre) {
            return [
                'ok' => false,
                'error' => 'La hora de cierre tiene que ser posterior a la hora de apertura.',
                'horario' => null,
            ];
        }

        return [
            'ok' => true,
            'error' => null,
            'horario' => [
                'dias'     => array_values($dias),
                'apertura' => $apertura,
                'cierre'   => $cierre,
            ],
        ];
    }

    private static function normalizaHora(string $valor): ?string
    {
        $valor = trim($valor);
        if (!preg_match('/^([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?$/', $valor, $m)) {
            return null;
        }

        return sprintf('%02d:%02d', (int) $m[1], (int) $m[2]);
    }

    /**
     * Columnas de PARKING derivadas del horario semanal. `horario` guarda el
     * texto legible; los otros tres campos, la restricción real.
     *
     * @return array{horario:string, dias_semana:?string, hora_apertura:?string, hora_cierre:?string}
     */
    private static function columnasHorario(?array $horario): array
    {
        if ($horario === null) {
            return [
                'horario'      => '24 h',
                'dias_semana'  => null,
                'hora_apertura' => null,
                'hora_cierre'  => null,
            ];
        }

        return [
            'horario'      => mb_substr(self::textoHorario($horario), 0, 80),
            'dias_semana'  => implode(',', $horario['dias']),
            'hora_apertura' => $horario['apertura'] . ':00',
            'hora_cierre'  => $horario['cierre'] . ':00',
        ];
    }

    /** Devuelve un error si la franja de la reserva cae fuera del horario, o null. */
    public static function errorHorarioReserva(array $parking, string $entrada, string $salida): ?string
    {
        $horario = self::horarioSemanal($parking);
        if ($horario === null) {
            return null;
        }

        $texto = self::textoHorario($horario);
        $in    = new DateTimeImmutable($entrada);
        $out   = new DateTimeImmutable($salida);

        $diaIn  = (int) $in->format('N');
        $diaOut = (int) $out->format('N');
        if (!in_array($diaIn, $horario['dias'], true) || !in_array($diaOut, $horario['dias'], true)) {
            return 'El parking está cerrado ese día. Horario: ' . $texto . '.';
        }
        if ($in->format('Y-m-d') !== $out->format('Y-m-d')) {
            return 'Con este horario la reserva tiene que empezar y terminar el mismo día. Horario: ' . $texto . '.';
        }

        $horaIn  = $in->format('H:i');
        $horaOut = $out->format('H:i');
        if ($horaIn < $horario['apertura'] || $horaOut > $horario['cierre']) {
            return 'La reserva está fuera del horario del parking (' . $texto . ').';
        }

        return null;
    }

    /** Indica si el parking está abierto en un instante dado. */
    public static function abiertoEn(array $parking, string $fechaHora): bool
    {
        $horario = self::horarioSemanal($parking);
        if ($horario === null) {
            return true;
        }

        $dt = new DateTimeImmutable($fechaHora);
        if (!in_array((int) $dt->format('N'), $horario['dias'], true)) {
            return false;
        }

        $hora = $dt->format('H:i');

        return $hora >= $horario['apertura'] && $hora < $horario['cierre'];
    }

    /**
     * Tipos de plaza que puede usar cada tipo de vehículo, en orden de
     * preferencia: plazaDisponible() agota el primero antes de pasar al
     * siguiente.
     *
     * Un coche normal no ocupa plazas adaptadas: están reservadas a vehículos
     * adaptados. Antes la lista del coche las incluía y, como se repartía por
     * id de plaza, un coche podía quedarse la adaptada y dejar sin sitio al
     * vehículo que la necesitaba.
     */
    public static function tiposCompatibles(string $tipoVehiculo): array
    {
        return match ($tipoVehiculo) {
            'MOTO'     => ['MOTO'],
            'ADAPTADO' => ['ADAPTADA', 'ESTANDAR'],
            'CARGA'    => ['CARGA', 'ESTANDAR'],
            default    => ['ESTANDAR', 'ELECTRICA'],
        };
    }

    /** Plazas libres ahora mismo, sin mirar reservas futuras. */
    public static function plazasLibres(int $idParking): int
    {
        $stmt = Database::connection()->prepare(
            "SELECT COUNT(*) FROM PLAZA
              WHERE id_parking = :id AND estado = 'LIBRE'"
        );
        $stmt->execute(['id' => $idParking]);

        return (int) $stmt->fetchColumn();
    }

    public static function plazasDeParking(int $idParking): array
    {
        $stmt = Database::connection()->prepare(
            'SELECT * FROM PLAZA WHERE id_parking = :id ORDER BY planta, codigo_plaza'
        );
        $stmt->execute(['id' => $idParking]);

        return $stmt->fetchAll();
    }

    /**
     * Tarifa aplicable para un tipo de plaza en una fecha.
     * Si no hay tarifa específica, se usa la estándar del parking.
     *
     * Las dos columnas de vigencia son DATE: se comparan contra DATE(:fecha)
     * para que el último día de vigencia siga contando a cualquier hora.
     */
    public static function tarifaVigente(int $idParking, string $tipoPlaza, string $fecha): ?array
    {
        $sql = "SELECT * FROM TARIFA
                 WHERE id_parking = :parking
                   AND tipo_plaza = :tipo
                   AND activa = 1
                   AND fecha_inicio_vigencia <= DATE(:fecha)
                   AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= DATE(:fecha2))
                 ORDER BY fecha_inicio_vigencia DESC
                 LIMIT 1";

        $stmt = Database::connection()->prepare($sql);
        $stmt->execute([
            'parking' => $idParking,
            'tipo'    => $tipoPlaza,
            'fecha'   => $fecha,
            'fecha2'  => $fecha,
        ]);
        $row = $stmt->fetch();
        if ($row) {
            return $row;
        }

        if ($tipoPlaza === 'ESTANDAR') {
            return null;
        }

        $stmt->execute([
            'parking' => $idParking,
            'tipo'    => 'ESTANDAR',
            'fecha'   => $fecha,
            'fecha2'  => $fecha,
        ]);
        $row = $stmt->fetch();

        return $row ?: null;
    }

    /**
     * Primera plaza libre en una franja, bloqueando la fila para que dos
     * peticiones simultáneas no reciban la misma. Debe llamarse dentro de
     * una transacción.
     */
    public static function plazaDisponible(
        int $idParking,
        array $tipos,
        string $desde,
        string $hasta,
        ?PDO $pdo = null
    ): ?array {
        $pdo ??= Database::connection();

        $tipos = array_values(array_unique($tipos));
        if ($tipos === []) {
            return null;
        }

        // Marcadores con nombre: el orden de los parámetros ya no puede
        // descolocarse respecto del orden del SQL.
        // Con preparadas nativas un marcador no se puede repetir: el IN y el
        // ORDER BY FIELD llevan cada uno los suyos.
        $marcadores = [];
        $orden = [];
        $params = ['parking' => $idParking, 'desde' => $desde, 'hasta' => $hasta];

        foreach ($tipos as $i => $tipo) {
            $marcadores[] = ':tipo' . $i;
            $params['tipo' . $i] = $tipo;
            $orden[] = ':orden' . $i;
            $params['orden' . $i] = $tipo;
        }

        $in = implode(', ', $marcadores);
        $preferencia = implode(', ', $orden);

        // Minutos que una reserva abandonada en el pago sigue ocupando su plaza.
        // Sale de config.php y se acota a un entero, porque se interpola.
        $bloqueo = max(1, min(1440, (int) app_config('business.bloqueo_pendiente', 15)));

        $sql = "SELECT p.*
                  FROM PLAZA p
                 WHERE p.id_parking = :parking
                   AND p.tipo_plaza IN ($in)
                   AND p.estado <> 'FUERA_SERVICIO'
                   AND NOT EXISTS (
                       SELECT 1
                         FROM RESERVA r
                        WHERE r.id_plaza = p.id_plaza
                          AND r.estado IN ('PENDIENTE_PAGO','ACTIVA','EN_CURSO')
                          AND r.fecha_hora_entrada_prevista < :hasta
                          AND r.fecha_hora_salida_prevista > :desde
                          AND (
                              r.estado <> 'PENDIENTE_PAGO'
                              OR r.fecha_creacion > NOW() - INTERVAL {$bloqueo} MINUTE
                          )
                   )
                 ORDER BY FIELD(p.tipo_plaza, $preferencia), p.id_plaza
                 LIMIT 1
                 FOR UPDATE";

        $stmt = $pdo->prepare($sql);
        $stmt->execute($params);
        $row = $stmt->fetch(PDO::FETCH_ASSOC);

        return $row ?: null;
    }

    /** @return list<string> */
    public static function validar(array $data): array
    {
        $errors = [];

        if (mb_strlen(trim($data['nombre'] ?? '')) < 3) {
            $errors['nombre'] = 'El nombre del parking es obligatorio.';
        } elseif (mb_strlen(trim($data['nombre'])) > 80) {
            $errors['nombre'] = 'El nombre no puede superar los 80 caracteres.';
        } elseif (preg_match('/[\x00-\x1F\x7F]/', (string) $data['nombre'])) {
            $errors['nombre'] = 'El nombre no puede contener caracteres de control.';
        }
        if (mb_strlen(trim($data['direccion'] ?? '')) < 5) {
            $errors['direccion'] = 'La dirección es obligatoria.';
        } elseif (mb_strlen(trim($data['direccion'])) > 150) {
            $errors['direccion'] = 'La dirección no puede superar los 150 caracteres.';
        } elseif (preg_match('/[\x00-\x1F\x7F]/', (string) $data['direccion'])) {
            $errors['direccion'] = 'La dirección no puede contener caracteres de control.';
        }
        if (mb_strlen(trim($data['ciudad'] ?? '')) < 2) {
            $errors['ciudad'] = 'La ciudad es obligatoria.';
        } elseif (mb_strlen(trim($data['ciudad'])) > 50) {
            $errors['ciudad'] = 'La ciudad no puede superar los 50 caracteres.';
        } elseif (preg_match('/[\x00-\x1F\x7F]/', (string) $data['ciudad'])) {
            $errors['ciudad'] = 'La ciudad no puede contener caracteres de control.';
        }
        if (mb_strlen(trim($data['descripcion'] ?? '')) > 255) {
            $errors['descripcion'] = 'La descripción no puede superar los 255 caracteres.';
        } elseif (preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', (string) ($data['descripcion'] ?? ''))) {
            // El textarea sí admite saltos de línea y tabuladores; el resto de
            // caracteres de control no pintan nada y solo sirven para romper
            // formatos (logs, métricas, PDF).
            $errors['descripcion'] = 'La descripción no puede contener caracteres de control.';
        }
        $horario = self::leerHorario($data);
        if (!$horario['ok']) {
            $errors['horario'] = (string) $horario['error'];
        }
        if (!is_numeric($data['capacidad_total'] ?? '') || (int) $data['capacidad_total'] < 1) {
            $errors['capacidad_total'] = 'La capacidad debe ser un número mayor que cero.';
        } elseif ((int) $data['capacidad_total'] > 500) {
            $errors['capacidad_total'] = 'La capacidad no puede superar las 500 plazas.';
        }

        // El precio solo se valida al crear: al editar los datos descriptivos
        // de un parking no se toca la tarifa, que tiene su propia vigencia.
        if (array_key_exists('precio_hora', $data)) {
            if (!is_numeric($data['precio_hora']) || (float) $data['precio_hora'] < 0) {
                $errors['precio_hora'] = 'El precio por hora debe ser un número igual o mayor que cero.';
            } elseif ((float) $data['precio_hora'] > 100) {
                $errors['precio_hora'] = 'El precio por hora parece fuera de rango (máximo 100 €).';
            }
        }

        foreach (['latitud' => 90, 'longitud' => 180] as $field => $limit) {
            $value = $data[$field] ?? '';
            if ($value !== '' && (!is_numeric($value) || abs((float) $value) > $limit)) {
                $errors[$field] = 'La coordenada no es válida.';
            }
        }

        return $errors;
    }

    public static function create(array $data): int
    {
        $errors = self::validar($data);
        if ($errors !== []) {
            throw new DomainException(implode(' ', $errors));
        }

        // El parking, sus plazas y su tarifa se crean en la misma transacción.
        // Sin plazas no se puede reservar y sin tarifa no hay precio, así que
        // un parking a medias es un parking que no sirve: mejor no crearlo.
        return Database::transaction(function (PDO $pdo) use ($data): int {
            $columnas = self::columnasHorario(self::leerHorario($data)['horario']);
            $stmt = $pdo->prepare(
                'INSERT INTO PARKING
                    (nombre, direccion, ciudad, descripcion, capacidad_total, horario,
                     dias_semana, hora_apertura, hora_cierre, latitud, longitud, activo)
                 VALUES
                    (:nombre, :direccion, :ciudad, :descripcion, :capacidad, :horario,
                     :dias_semana, :hora_apertura, :hora_cierre, :lat, :lon, :activo)'
            );
            $stmt->execute([
                'nombre'      => trim($data['nombre']),
                'direccion'   => trim($data['direccion']),
                'ciudad'      => trim($data['ciudad']),
                'descripcion' => trim($data['descripcion'] ?? '') ?: null,
                'capacidad'   => (int) $data['capacidad_total'],
                'horario'     => $columnas['horario'],
                'dias_semana' => $columnas['dias_semana'],
                'hora_apertura' => $columnas['hora_apertura'],
                'hora_cierre' => $columnas['hora_cierre'],
                'lat'         => ($data['latitud'] ?? '') !== '' ? (float) $data['latitud'] : null,
                'lon'         => ($data['longitud'] ?? '') !== '' ? (float) $data['longitud'] : null,
                'activo'      => isset($data['activo']) ? 1 : 0,
            ]);

            $idParking = (int) $pdo->lastInsertId();

            self::crearPlazas($pdo, $idParking, 0, (int) $data['capacidad_total']);

            $stmt = $pdo->prepare(
                'INSERT INTO TARIFA
                    (id_parking, tipo_plaza, descripcion, precio_hora, porcentaje_gestion,
                     fecha_inicio_vigencia, fecha_fin_vigencia, activa)
                 VALUES
                    (:parking, \'ESTANDAR\', :descripcion, :precio, :gestion, CURDATE(), NULL, 1)'
            );
            $stmt->execute([
                'parking'     => $idParking,
                'descripcion' => 'Tarifa general',
                'precio'      => (float) ($data['precio_hora'] ?? 1.50),
                'gestion'     => (float) ($data['porcentaje_gestion'] ?? 0.10),
            ]);

            return $idParking;
        });
    }

    /**
     * Añade `cantidad` plazas estándar al parking, numeradas a partir de las
     * que ya existan. Debe llamarse dentro de una transacción.
     */
    private static function crearPlazas(PDO $pdo, int $idParking, int $planta, int $cantidad): void
    {
        if ($cantidad < 1) {
            return;
        }

        // Se numera desde la plaza más alta que haya, para no chocar con
        // uq_plaza_codigo si el parking ya tenía plazas.
        $stmt = $pdo->prepare(
            "SELECT COALESCE(MAX(CAST(SUBSTRING_INDEX(codigo_plaza, '-', -1) AS UNSIGNED)), 0)
               FROM PLAZA WHERE id_parking = :id"
        );
        $stmt->execute(['id' => $idParking]);
        $ultimo = (int) $stmt->fetchColumn();

        $stmt = $pdo->prepare(
            "INSERT INTO PLAZA (id_parking, codigo_plaza, planta, tipo_plaza, estado)
             VALUES (:parking, :codigo, :planta, 'ESTANDAR', 'LIBRE')"
        );
        for ($i = 1; $i <= $cantidad; $i++) {
            $stmt->execute([
                'parking' => $idParking,
                'codigo'  => sprintf('A-%02d', $ultimo + $i),
                'planta'  => $planta,
            ]);
        }
    }

    public static function update(int $id, array $data): void
    {
        $actual = self::find($id);
        if ($actual === null) {
            throw new DomainException('El parking no existe.');
        }

        $errors = self::validar($data);
        if ($errors !== []) {
            throw new DomainException(implode(' ', $errors));
        }

        // La capacidad no puede bajar por debajo de las plazas que ya existen:
        // borrar plazas con reservas asociadas rompería el histórico.
        $capacidad = (int) $data['capacidad_total'];
        $existentes = count(self::plazasDeParking($id));
        if ($capacidad < $existentes) {
            throw new DomainException(
                "Este parking ya tiene {$existentes} plazas creadas; la capacidad no puede ser menor. "
                . 'Para retirar una plaza, ponla fuera de servicio.'
            );
        }

        Database::transaction(function (PDO $pdo) use ($id, $data, $capacidad, $existentes): void {
            $columnas = self::columnasHorario(self::leerHorario($data)['horario']);
            $stmt = $pdo->prepare(
                'UPDATE PARKING
                    SET nombre = :nombre, direccion = :direccion, ciudad = :ciudad,
                        descripcion = :descripcion, capacidad_total = :capacidad,
                        horario = :horario, dias_semana = :dias_semana,
                        hora_apertura = :hora_apertura, hora_cierre = :hora_cierre,
                        latitud = :lat, longitud = :lon, activo = :activo
                  WHERE id_parking = :id'
            );
            $stmt->execute([
                'nombre'      => trim($data['nombre']),
                'direccion'   => trim($data['direccion']),
                'ciudad'      => trim($data['ciudad']),
                'descripcion' => trim($data['descripcion'] ?? '') ?: null,
                'capacidad'   => $capacidad,
                'horario'     => $columnas['horario'],
                'dias_semana' => $columnas['dias_semana'],
                'hora_apertura' => $columnas['hora_apertura'],
                'hora_cierre' => $columnas['hora_cierre'],
                'lat'         => ($data['latitud'] ?? '') !== '' ? (float) $data['latitud'] : null,
                'lon'         => ($data['longitud'] ?? '') !== '' ? (float) $data['longitud'] : null,
                'activo'      => isset($data['activo']) ? 1 : 0,
                'id'          => $id,
            ]);

            // Ampliar la capacidad amplía el inventario: si no, el número de
            // plazas y la capacidad dirían cosas distintas.
            if ($capacidad > $existentes) {
                self::crearPlazas($pdo, $id, 0, $capacidad - $existentes);
            }
        });
    }

    /** Ocupación actual: plazas ocupadas sobre plazas utilizables. */
    public static function ocupacion(int $idParking): array
    {
        $stmt = Database::connection()->prepare(
            "SELECT
                 COUNT(*) AS total,
                 SUM(estado = 'OCUPADA') AS ocupadas,
                 SUM(estado = 'FUERA_SERVICIO') AS fuera_servicio
               FROM PLAZA
              WHERE id_parking = :id"
        );
        $stmt->execute(['id' => $idParking]);
        $row = $stmt->fetch() ?: ['total' => 0, 'ocupadas' => 0, 'fuera_servicio' => 0];

        $total = max(1, (int) $row['total'] - (int) $row['fuera_servicio']);
        $ocupadas = (int) $row['ocupadas'];

        return [
            'total'       => (int) $row['total'],
            'ocupadas'    => $ocupadas,
            'porcentaje'  => (int) round($ocupadas * 100 / $total),
        ];
    }

    /**
     * Cambia el estado de una plaza. Solo se admite LIBRE o FUERA_SERVICIO:
     * OCUPADA lo pone la aplicación al autorizar una entrada, no una persona.
     */
    public static function cambiarEstadoPlaza(int $idPlaza, string $estado): void
    {
        if (!in_array($estado, ['LIBRE', 'FUERA_SERVICIO'], true)) {
            throw new DomainException('Ese estado de plaza no se puede fijar a mano.');
        }

        $stmt = Database::connection()->prepare('SELECT * FROM PLAZA WHERE id_plaza = :id LIMIT 1');
        $stmt->execute(['id' => $idPlaza]);
        $plaza = $stmt->fetch(PDO::FETCH_ASSOC);
        if (!$plaza) {
            throw new DomainException('La plaza no existe.');
        }

        // Una plaza con una reserva viva no se puede retirar: el cliente se
        // quedaría sin sitio al llegar aunque su reserva diga que sí.
        if ($estado === 'FUERA_SERVICIO') {
            $stmt = Database::connection()->prepare(
                "SELECT COUNT(*) FROM RESERVA
                  WHERE id_plaza = :plaza
                    AND estado IN ('PENDIENTE_PAGO','ACTIVA','EN_CURSO')"
            );
            $stmt->execute(['plaza' => $idPlaza]);
            $vivas = (int) $stmt->fetchColumn();
            if ($vivas > 0) {
                throw new DomainException(
                    "La plaza {$plaza['codigo_plaza']} tiene {$vivas} reserva(s) activa(s): "
                    . 'cancélalas o espera a que terminen antes de retirarla.'
                );
            }
        }

        $stmt = Database::connection()->prepare(
            'UPDATE PLAZA SET estado = :estado WHERE id_plaza = :id'
        );
        $stmt->execute(['estado' => $estado, 'id' => $idPlaza]);
    }

    /** Tarifas del parking, la más reciente primero. */
    public static function tarifas(int $idParking): array
    {
        $stmt = Database::connection()->prepare(
            'SELECT * FROM TARIFA WHERE id_parking = :id
              ORDER BY tipo_plaza, fecha_inicio_vigencia DESC, id_tarifa DESC'
        );
        $stmt->execute(['id' => $idParking]);

        return $stmt->fetchAll();
    }

    /**
     * Añade una tarifa. No se edita la existente: se crea otra con una fecha
     * de inicio posterior, y `tarifaVigente()` se queda con la más reciente.
     * Así el precio que ya se cobró nunca cambia hacia atrás.
     */
    public static function crearTarifa(array $data): int
    {
        $idParking = (int) ($data['id_parking'] ?? 0);
        if (self::find($idParking) === null) {
            throw new DomainException('El parking no existe.');
        }

        $tipos = ['ESTANDAR', 'ADAPTADA', 'ELECTRICA', 'CARGA', 'MOTO'];
        $tipo = (string) ($data['tipo_plaza'] ?? 'ESTANDAR');
        if (!in_array($tipo, $tipos, true)) {
            throw new DomainException('El tipo de plaza no es válido.');
        }

        if (!is_numeric($data['precio_hora'] ?? '') || (float) $data['precio_hora'] < 0
            || (float) $data['precio_hora'] > 100) {
            throw new DomainException('El precio por hora debe estar entre 0 y 100 €.');
        }

        $fecha = trim((string) ($data['fecha_inicio_vigencia'] ?? ''));
        if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $fecha) || strtotime($fecha) === false) {
            throw new DomainException('La fecha de inicio de vigencia no es válida.');
        }

        $stmt = Database::connection()->prepare(
            'INSERT INTO TARIFA
                (id_parking, tipo_plaza, descripcion, precio_hora, porcentaje_gestion,
                 fecha_inicio_vigencia, fecha_fin_vigencia, activa)
             VALUES
                (:parking, :tipo, :descripcion, :precio, :gestion, :inicio, NULL, 1)'
        );
        $stmt->execute([
            'parking'     => $idParking,
            'tipo'        => $tipo,
            'descripcion' => mb_substr(trim((string) ($data['descripcion'] ?? '')) ?: 'Tarifa general', 0, 80),
            'precio'      => (float) $data['precio_hora'],
            'gestion'     => 0.10,
            'inicio'      => $fecha,
        ]);

        return (int) Database::connection()->lastInsertId();
    }
}
