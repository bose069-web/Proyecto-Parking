<?php
declare(strict_types=1);

/**
 * Cuentas de administración: alta, edición y parkings asignados.
 *
 * Roles:
 *   SUPERADMIN        todo, incluida la gestión de cuentas de administración
 *   ADMIN             gestión global de parkings, reservas y clientes
 *   ADMIN_PARKING     gestiona solo los parkings que tiene asignados
 *   AUXILIAR_PARKING  consulta sus parkings y registra entradas y salidas
 *   OPERADOR          solo consulta, en todo el sistema
 *
 * La asignación de parkings vive en ADMIN_PARKING y solo se aplica a los dos
 * roles de ámbito limitado; para los globales se guarda vacía.
 */
final class Administrator
{
    public const ROLES = [
        'SUPERADMIN',
        'ADMIN',
        'ADMIN_PARKING',
        'AUXILIAR_PARKING',
        'OPERADOR',
    ];

    /** Roles que necesitan al menos un parking asignado. */
    public const ROLES_CON_PARKINGS = ['ADMIN_PARKING', 'AUXILIAR_PARKING'];

    /** Todas las cuentas de administración, con sus parkings asignados. */
    public static function all(): array
    {
        $admins = Database::connection()
            ->query('SELECT id_admin, nombre, email, rol, activo, fecha_alta FROM ADMINISTRADOR ORDER BY id_admin')
            ->fetchAll();

        $asignaciones = Database::connection()
            ->query(
                'SELECT ap.id_admin, p.id_parking, p.nombre
                   FROM ADMIN_PARKING ap
                   JOIN PARKING p ON p.id_parking = ap.id_parking
                  ORDER BY p.id_parking'
            )
            ->fetchAll();

        $porAdmin = [];
        foreach ($asignaciones as $fila) {
            $porAdmin[(int) $fila['id_admin']][] = [
                'id_parking' => (int) $fila['id_parking'],
                'nombre'     => (string) $fila['nombre'],
            ];
        }

        foreach ($admins as &$a) {
            $a['parkings'] = $porAdmin[(int) $a['id_admin']] ?? [];
        }
        unset($a);

        return $admins;
    }

    public static function find(int $id): ?array
    {
        $stmt = Database::connection()->prepare(
            'SELECT id_admin, nombre, email, rol, activo, fecha_alta FROM ADMINISTRADOR WHERE id_admin = :id LIMIT 1'
        );
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();

        if (!$row) {
            return null;
        }
        $row['parkings'] = self::parkingsConNombre($id);

        return $row;
    }

    /** @return list<array{id_parking:int, nombre:string}> */
    public static function parkingsConNombre(int $idAdmin): array
    {
        $stmt = Database::connection()->prepare(
            'SELECT p.id_parking, p.nombre
               FROM ADMIN_PARKING ap
               JOIN PARKING p ON p.id_parking = ap.id_parking
              WHERE ap.id_admin = :id
              ORDER BY p.id_parking'
        );
        $stmt->execute(['id' => $idAdmin]);

        return array_map(
            static fn (array $p): array => [
                'id_parking' => (int) $p['id_parking'],
                'nombre'     => (string) $p['nombre'],
            ],
            $stmt->fetchAll()
        );
    }

    /** @return list<int> */
    public static function parkingsDe(int $idAdmin): array
    {
        $stmt = Database::connection()->prepare(
            'SELECT id_parking FROM ADMIN_PARKING WHERE id_admin = :id ORDER BY id_parking'
        );
        $stmt->execute(['id' => $idAdmin]);

        return array_map('intval', $stmt->fetchAll(PDO::FETCH_COLUMN));
    }

    /**
     * Limpia la lista de parkings recibida del formulario y descarta los que
     * no existen.
     *
     * @return list<int>
     */
    private static function normalizaParkings(mixed $raw): array
    {
        if (!is_array($raw)) {
            return [];
        }

        $ids = [];
        foreach ($raw as $valor) {
            $n = (int) $valor;
            if ($n > 0) {
                $ids[$n] = $n;
            }
        }
        if ($ids === []) {
            return [];
        }
        sort($ids);

        $ph = [];
        $params = [];
        foreach ($ids as $i => $id) {
            $ph[] = ':p' . $i;
            $params['p' . $i] = $id;
        }
        $stmt = Database::connection()->prepare(
            'SELECT id_parking FROM PARKING WHERE id_parking IN (' . implode(', ', $ph) . ')'
        );
        $stmt->execute($params);

        return array_map('intval', $stmt->fetchAll(PDO::FETCH_COLUMN));
    }

    /**
     * @return array{ok:bool, errors:list<string>, datos:array}
     */
    public static function validar(array $data, ?int $idActual = null): array
    {
        $errors = [];

        $nombre = trim((string) ($data['nombre'] ?? ''));
        if (mb_strlen($nombre) < 2) {
            $errors[] = 'El nombre es obligatorio.';
        } elseif (mb_strlen($nombre) > 80) {
            $errors[] = 'El nombre no puede superar los 80 caracteres.';
        } elseif (preg_match('/[\x00-\x1F\x7F]/', $nombre)) {
            $errors[] = 'El nombre no puede contener caracteres de control.';
        }

        $email = mb_strtolower(trim((string) ($data['email'] ?? '')));
        if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
            $errors[] = 'El correo electrónico no es válido.';
        } else {
            $stmt = Database::connection()->prepare(
                'SELECT id_admin FROM ADMINISTRADOR WHERE email = :email LIMIT 1'
            );
            $stmt->execute(['email' => $email]);
            $existe = $stmt->fetchColumn();
            if ($existe !== false && (int) $existe !== $idActual) {
                $errors[] = 'Ya hay una cuenta de administración con ese correo.';
            }
        }

        $rol = (string) ($data['rol'] ?? '');
        if (!in_array($rol, self::ROLES, true)) {
            $errors[] = 'El rol no es válido.';
        }

        $parkings = self::normalizaParkings($data['parkings'] ?? []);
        if (in_array($rol, self::ROLES_CON_PARKINGS, true) && $parkings === []) {
            $errors[] = 'Un administrador o auxiliar de parking necesita al menos un parking asignado.';
        }

        $password = (string) ($data['password'] ?? '');
        if ($idActual === null) {
            if ($password === '') {
                $errors[] = 'Escribe una contraseña para la cuenta.';
            } else {
                $motivo = Security::motivoContrasenaInvalida($password, $email);
                if ($motivo !== null) {
                    $errors[] = $motivo;
                }
            }
        } elseif ($password !== '') {
            $motivo = Security::motivoContrasenaInvalida($password, $email);
            if ($motivo !== null) {
                $errors[] = $motivo;
            }
        }

        return [
            'ok' => $errors === [],
            'errors' => $errors,
            'datos' => [
                'nombre'   => $nombre,
                'email'    => $email,
                'rol'      => $rol,
                'parkings' => $parkings,
            ],
        ];
    }

    public static function crear(array $data): int
    {
        $validado = self::validar($data, null);
        if (!$validado['ok']) {
            throw new DomainException(implode(' ', $validado['errors']));
        }
        if (empty($data['password'])) {
            throw new DomainException('Escribe una contraseña para la cuenta.');
        }

        $datos = $validado['datos'];

        return Database::transaction(function (PDO $pdo) use ($datos, $data): int {
            $stmt = $pdo->prepare(
                'INSERT INTO ADMINISTRADOR (nombre, email, password_hash, rol, activo, fecha_alta)
                 VALUES (:nombre, :email, :hash, :rol, :activo, NOW())'
            );
            $stmt->execute([
                'nombre' => $datos['nombre'],
                'email'  => $datos['email'],
                'hash'   => password_hash((string) $data['password'], PASSWORD_BCRYPT, ['cost' => 12]),
                'rol'    => $datos['rol'],
                'activo' => isset($data['activo']) ? 1 : 0,
            ]);

            $id = (int) $pdo->lastInsertId();
            self::guardarParkings($pdo, $id, $datos['rol'], $datos['parkings']);

            return $id;
        });
    }

    public static function actualizar(int $id, array $data, int $idActor): void
    {
        $actual = self::find($id);
        if ($actual === null) {
            throw new DomainException('La cuenta de administración no existe.');
        }

        $validado = self::validar($data, $id);
        if (!$validado['ok']) {
            throw new DomainException(implode(' ', $validado['errors']));
        }
        $datos = $validado['datos'];
        $activo = isset($data['activo']);

        // Auto-protección: nadie se cambia el rol ni se desactiva a sí mismo.
        if ($id === $idActor) {
            if ($datos['rol'] !== $actual['rol']) {
                throw new DomainException('No puedes cambiar tu propio rol.');
            }
            if (!$activo) {
                throw new DomainException('No puedes desactivar tu propia cuenta.');
            }
        }

        // La última cuenta SUPERADMIN activa no puede desaparecer.
        $eraSuper = $actual['rol'] === 'SUPERADMIN' && (int) $actual['activo'] === 1;
        $sigueSuper = $datos['rol'] === 'SUPERADMIN' && $activo;
        if ($eraSuper && !$sigueSuper) {
            $cuantos = (int) Database::connection()
                ->query("SELECT COUNT(*) FROM ADMINISTRADOR WHERE rol = 'SUPERADMIN' AND activo = 1")
                ->fetchColumn();
            if ($cuantos <= 1) {
                throw new DomainException('Tiene que quedar al menos un superadministrador activo.');
            }
        }

        Database::transaction(function (PDO $pdo) use ($id, $datos, $data, $activo): void {
            $stmt = $pdo->prepare(
                'UPDATE ADMINISTRADOR
                    SET nombre = :nombre, email = :email, rol = :rol, activo = :activo
                  WHERE id_admin = :id'
            );
            $stmt->execute([
                'nombre' => $datos['nombre'],
                'email'  => $datos['email'],
                'rol'    => $datos['rol'],
                'activo' => $activo ? 1 : 0,
                'id'     => $id,
            ]);

            $password = (string) ($data['password'] ?? '');
            if ($password !== '') {
                $pdo->prepare('UPDATE ADMINISTRADOR SET password_hash = :hash WHERE id_admin = :id')
                    ->execute([
                        'hash' => password_hash($password, PASSWORD_BCRYPT, ['cost' => 12]),
                        'id'   => $id,
                    ]);
            }

            self::guardarParkings($pdo, $id, $datos['rol'], $datos['parkings']);
        });
    }

    /** Reemplaza las asignaciones de un administrador. */
    private static function guardarParkings(PDO $pdo, int $idAdmin, string $rol, array $parkings): void
    {
        $pdo->prepare('DELETE FROM ADMIN_PARKING WHERE id_admin = :id')
            ->execute(['id' => $idAdmin]);

        if (!in_array($rol, self::ROLES_CON_PARKINGS, true)) {
            return;
        }

        $stmt = $pdo->prepare(
            'INSERT INTO ADMIN_PARKING (id_admin, id_parking, fecha_alta) VALUES (:admin, :parking, NOW())'
        );
        foreach ($parkings as $idParking) {
            $stmt->execute(['admin' => $idAdmin, 'parking' => (int) $idParking]);
        }
    }
}
