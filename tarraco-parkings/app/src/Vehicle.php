<?php
declare(strict_types=1);

/**
 * Vehículos del cliente. La matrícula es única en todo el sistema.
 */
final class Vehicle
{
    private const TIPOS = ['COCHE', 'MOTO', 'ADAPTADO', 'CARGA'];

    /** Quita espacios y guiones y pasa a mayúsculas. */
    public static function normalizarMatricula(string $matricula): string
    {
        $clean = preg_replace('/[^A-Za-z0-9]/', '', $matricula) ?? '';
        return strtoupper($clean);
    }

    public static function listByCliente(int $idCliente): array
    {
        $stmt = Database::connection()->prepare(
            'SELECT * FROM VEHICULO
              WHERE id_cliente = :id AND activo = 1
              ORDER BY id_vehiculo'
        );
        $stmt->execute(['id' => $idCliente]);

        return $stmt->fetchAll();
    }

    public static function find(int $id, int $idCliente): ?array
    {
        $stmt = Database::connection()->prepare(
            'SELECT * FROM VEHICULO
              WHERE id_vehiculo = :id AND id_cliente = :cliente AND activo = 1
              LIMIT 1'
        );
        $stmt->execute(['id' => $id, 'cliente' => $idCliente]);
        $row = $stmt->fetch();

        return $row ?: null;
    }

    public static function findByMatricula(string $matricula): ?array
    {
        $stmt = Database::connection()->prepare(
            'SELECT * FROM VEHICULO WHERE matricula = :matricula AND activo = 1 LIMIT 1'
        );
        $stmt->execute(['matricula' => self::normalizarMatricula($matricula)]);
        $row = $stmt->fetch();

        return $row ?: null;
    }

    /** @return list<string> */
    public static function validar(array $data): array
    {
        $errors = [];

        $matricula = self::normalizarMatricula($data['matricula'] ?? '');
        if (!preg_match('/^[A-Z0-9]{4,10}$/', $matricula)) {
            $errors['matricula'] = 'La matrícula debe tener entre 4 y 10 letras o números.';
        }

        foreach (['marca' => 50, 'modelo' => 50, 'color' => 30] as $field => $max) {
            if (mb_strlen(trim($data[$field] ?? '')) > $max) {
                $errors[$field] = 'El campo no puede superar los ' . $max . ' caracteres.';
            } elseif (preg_match('/[\x00-\x1F\x7F]/', (string) ($data[$field] ?? ''))) {
                $errors[$field] = 'El campo no puede contener caracteres de control.';
            }
        }

        if (!in_array($data['tipo_vehiculo'] ?? 'COCHE', self::TIPOS, true)) {
            $errors['tipo_vehiculo'] = 'El tipo de vehículo no es válido.';
        }

        return $errors;
    }

    public static function create(int $idCliente, array $data): int
    {
        $errors = self::validar($data);
        if ($errors !== []) {
            throw new DomainException(implode(' ', $errors));
        }

        $matricula = self::normalizarMatricula($data['matricula']);
        $stmt = Database::connection()->prepare('SELECT id_vehiculo, activo FROM VEHICULO WHERE matricula = :m LIMIT 1');
        $stmt->execute(['m' => $matricula]);
        $existente = $stmt->fetch();
        if ($existente && (int) $existente['activo'] === 1) {
            throw new DomainException('La matrícula ' . $matricula . ' ya está registrada.');
        }

        // La matrícula es UNIQUE y la baja es lógica: el coche dado de baja
        // sigue ocupando la matrícula. Sin esto, quien da de baja un coche (o
        // el que lo compra después) no puede volver a registrarlo nunca. Se
        // reactiva la fila con los datos nuevos; las reservas antiguas llevan
        // su propio id_cliente, así que el histórico no cambia de dueño.
        if ($existente) {
            $stmt = Database::connection()->prepare(
                'UPDATE VEHICULO
                    SET id_cliente = :cliente, marca = :marca, modelo = :modelo, color = :color,
                        tipo_vehiculo = :tipo, activo = 1
                  WHERE id_vehiculo = :id AND activo = 0'
            );
            $stmt->execute([
                'cliente' => $idCliente,
                'marca'   => trim($data['marca'] ?? '') ?: null,
                'modelo'  => trim($data['modelo'] ?? '') ?: null,
                'color'   => trim($data['color'] ?? '') ?: null,
                'tipo'    => $data['tipo_vehiculo'] ?? 'COCHE',
                'id'      => (int) $existente['id_vehiculo'],
            ]);

            return (int) $existente['id_vehiculo'];
        }

        $stmt = Database::connection()->prepare(
            'INSERT INTO VEHICULO (id_cliente, matricula, marca, modelo, color, tipo_vehiculo, activo)
             VALUES (:cliente, :matricula, :marca, :modelo, :color, :tipo, 1)'
        );
        $stmt->execute([
            'cliente'   => $idCliente,
            'matricula' => $matricula,
            'marca'     => trim($data['marca'] ?? '') ?: null,
            'modelo'    => trim($data['modelo'] ?? '') ?: null,
            'color'     => trim($data['color'] ?? '') ?: null,
            'tipo'      => $data['tipo_vehiculo'] ?? 'COCHE',
        ]);

        return (int) Database::connection()->lastInsertId();
    }

    public static function update(int $id, int $idCliente, array $data): void
    {
        $actual = self::find($id, $idCliente);
        if ($actual === null) {
            throw new DomainException('El vehículo no existe o no es tuyo.');
        }

        $errors = self::validar($data);
        if ($errors !== []) {
            throw new DomainException(implode(' ', $errors));
        }

        $matricula = self::normalizarMatricula($data['matricula']);

        // Con una reserva viva no se cambia ni la matrícula ni el tipo: el
        // control de acceso busca por matrícula (un coche dentro no podría
        // salir con la suya) y la plaza se asignó según el tipo.
        $cambiaMatricula = $matricula !== (string) $actual['matricula'];
        $cambiaTipo = ($data['tipo_vehiculo'] ?? 'COCHE') !== (string) $actual['tipo_vehiculo'];
        if (($cambiaMatricula || $cambiaTipo) && self::tieneReservasVivas($id)) {
            throw new DomainException(
                'Este vehículo tiene reservas pendientes o en curso: no se puede cambiar su matrícula '
                . 'ni su tipo hasta que terminen o se cancelen.'
            );
        }
        $stmt = Database::connection()->prepare(
            'SELECT 1 FROM VEHICULO WHERE matricula = :m AND id_vehiculo <> :id LIMIT 1'
        );
        $stmt->execute(['m' => $matricula, 'id' => $id]);
        if ($stmt->fetchColumn()) {
            throw new DomainException('La matrícula ' . $matricula . ' ya está registrada.');
        }

        $stmt = Database::connection()->prepare(
            'UPDATE VEHICULO
                SET matricula = :matricula, marca = :marca, modelo = :modelo, color = :color, tipo_vehiculo = :tipo
              WHERE id_vehiculo = :id AND id_cliente = :cliente'
        );
        $stmt->execute([
            'matricula' => $matricula,
            'marca'     => trim($data['marca'] ?? '') ?: null,
            'modelo'    => trim($data['modelo'] ?? '') ?: null,
            'color'     => trim($data['color'] ?? '') ?: null,
            'tipo'      => $data['tipo_vehiculo'] ?? 'COCHE',
            'id'        => $id,
            'cliente'   => $idCliente,
        ]);
    }

    /** Baja lógica: no se borra la fila porque las reservas la referencian. */
    public static function deactivate(int $id, int $idCliente): void
    {
        if (self::find($id, $idCliente) === null) {
            throw new DomainException('El vehículo no existe o no es tuyo.');
        }

        if (self::tieneReservasVivas($id)) {
            throw new DomainException(
                'No se puede dar de baja un vehículo con reservas pendientes o en curso.'
            );
        }

        $stmt = Database::connection()->prepare(
            'UPDATE VEHICULO SET activo = 0 WHERE id_vehiculo = :id AND id_cliente = :cliente'
        );
        $stmt->execute(['id' => $id, 'cliente' => $idCliente]);
    }

    private static function tieneReservasVivas(int $idVehiculo): bool
    {
        $stmt = Database::connection()->prepare(
            "SELECT COUNT(*) FROM RESERVA
              WHERE id_vehiculo = :id AND estado IN ('PENDIENTE_PAGO','ACTIVA','EN_CURSO')"
        );
        $stmt->execute(['id' => $idVehiculo]);

        return (int) $stmt->fetchColumn() > 0;
    }
}
