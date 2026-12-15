<?php
declare(strict_types=1);

/**
 * Autenticación de clientes y de administradores.
 * Son dos áreas separadas: una sesión de cliente nunca da acceso al panel.
 */
final class Auth
{
    /** Roles de administración, de mayor a menor alcance. */
    public const ROLES = [
        'SUPERADMIN',
        'ADMIN',
        'ADMIN_PARKING',
        'AUXILIAR_PARKING',
        'OPERADOR',
    ];

    /** Roles que pueden gestionar parkings y reservas de todo el sistema. */
    private const GLOBALES = ['SUPERADMIN', 'ADMIN'];

    /**
     * Motivo por el que ahora mismo no se puede intentar entrar, o null si se
     * puede. Se mira antes de tocar la base de usuarios: si la cuenta está
     * bloqueada, ni siquiera se compara la contraseña.
     */
    public static function bloqueoPorIntentos(string $email): ?string
    {
        $intentos = Security::intentosFallidos($email, Security::ipCliente());
        if ($intentos < Security::INTENTOS_MAXIMOS) {
            return null;
        }

        Security::evento('cuenta_bloqueada', [
            'email'    => mb_strtolower(trim($email)),
            'ip'       => Security::ipCliente(),
            'intentos' => $intentos,
            'ventana'  => Security::VENTANA_MINUTOS,
        ], 6);

        return 'Demasiados intentos fallidos. Espera '
            . Security::VENTANA_MINUTOS . ' minutos o pide que te restablezcan la contraseña.';
    }

    public static function attemptCliente(string $email, string $password): bool
    {
        $stmt = Database::connection()->prepare(
            "SELECT id_cliente, nombre, apellidos, email, password_hash
               FROM CLIENTE
              WHERE email = :email AND estado = 'ACTIVO'
              LIMIT 1"
        );
        $stmt->execute(['email' => mb_strtolower(trim($email))]);
        $row = $stmt->fetch();

        if (!$row || !password_verify($password, $row['password_hash'])) {
            Security::registraIntento($email, Security::ipCliente(), false);
            Security::evento('login_fallido', [
                'origen' => 'cliente',
                'email'  => mb_strtolower(trim($email)),
                'ip'     => Security::ipCliente(),
                'ruta'   => $_SERVER['SCRIPT_NAME'] ?? '',
                'motivo' => $row ? 'contrasena' : 'cuenta_inexistente',
            ]);
            return false;
        }

        Security::registraIntento($email, Security::ipCliente(), true);
        Security::evento('login_correcto', [
            'origen' => 'cliente',
            'email'  => mb_strtolower(trim($email)),
            'ip'     => Security::ipCliente(),
        ], 3);
        self::rehashIfNeeded('CLIENTE', 'id_cliente', (int) $row['id_cliente'], $password, $row['password_hash']);

        self::regenerate();
        unset($_SESSION['admin']);
        $_SESSION['cliente'] = [
            'id'       => (int) $row['id_cliente'],
            'nombre'   => $row['nombre'] . ' ' . $row['apellidos'],
            'email'    => $row['email'],
        ];

        return true;
    }

    public static function attemptAdmin(string $email, string $password): bool
    {
        $stmt = Database::connection()->prepare(
            "SELECT id_admin, nombre, email, rol, password_hash
               FROM ADMINISTRADOR
              WHERE email = :email AND activo = 1
              LIMIT 1"
        );
        $stmt->execute(['email' => mb_strtolower(trim($email))]);
        $row = $stmt->fetch();

        if (!$row || !password_verify($password, $row['password_hash'])) {
            Security::registraIntento($email, Security::ipCliente(), false);
            Security::evento('login_fallido', [
                'origen' => 'admin',
                'email'  => mb_strtolower(trim($email)),
                'ip'     => Security::ipCliente(),
                'ruta'   => $_SERVER['SCRIPT_NAME'] ?? '',
                'motivo' => $row ? 'contrasena' : 'cuenta_inexistente',
            ], 3);
            return false;
        }

        Security::registraIntento($email, Security::ipCliente(), true);
        Security::evento('login_correcto', [
            'origen' => 'admin',
            'email'  => mb_strtolower(trim($email)),
            'ip'     => Security::ipCliente(),
        ], 3);
        self::rehashIfNeeded('ADMINISTRADOR', 'id_admin', (int) $row['id_admin'], $password, $row['password_hash']);

        self::regenerate();
        unset($_SESSION['cliente']);
        $_SESSION['admin'] = [
            'id'     => (int) $row['id_admin'],
            'nombre' => $row['nombre'],
            'email'  => $row['email'],
            'rol'    => $row['rol'],
        ];

        // La auditoría no debe impedir el acceso si la tabla falla.
        try {
            Audit::log((int) $row['id_admin'], 'ADMINISTRADOR', (int) $row['id_admin'], 'LOGIN', null, null);
        } catch (Throwable $e) {
            error_log('[tarraco] no se pudo auditar el login: ' . $e->getMessage());
        }

        return true;
    }

    public static function cliente(): ?array
    {
        return $_SESSION['cliente'] ?? null;
    }

    public static function admin(): ?array
    {
        return $_SESSION['admin'] ?? null;
    }

    public static function idCliente(): ?int
    {
        return isset($_SESSION['cliente']['id']) ? (int) $_SESSION['cliente']['id'] : null;
    }

    public static function idAdmin(): ?int
    {
        return isset($_SESSION['admin']['id']) ? (int) $_SESSION['admin']['id'] : null;
    }

    /** Rol de la sesión de administración, o cadena vacía si no hay sesión. */
    public static function rol(): string
    {
        return (string) (self::admin()['rol'] ?? '');
    }

    public static function esSuperadmin(): bool
    {
        return self::rol() === 'SUPERADMIN';
    }

    /** Roles con alcance sobre todos los parkings (SUPERADMIN y ADMIN). */
    public static function esGlobal(): bool
    {
        return in_array(self::rol(), self::GLOBALES, true);
    }

    /** Nombre legible de un rol para menús y avisos. */
    public static function etiquetaRol(?string $rol = null): string
    {
        $rol ??= self::rol();
        return [
            'SUPERADMIN'       => 'Superadministrador',
            'ADMIN'            => 'Administrador global',
            'ADMIN_PARKING'    => 'Administrador de parking',
            'AUXILIAR_PARKING' => 'Auxiliar de parking',
            'OPERADOR'         => 'Operador (solo consulta)',
        ][$rol] ?? $rol;
    }

    /**
     * Parkings a los que llega el administrador actual.
     *
     * Devuelve null cuando su ámbito es todo el sistema (SUPERADMIN, ADMIN y
     * OPERADOR, que es de solo consulta global). Para ADMIN_PARKING y
     * AUXILIAR_PARKING devuelve la lista de ids asignados; una lista vacía
     * significa que no tiene ninguno asignado y no ve nada.
     *
     * @return list<int>|null
     */
    public static function parkingsPermitidos(): ?array
    {
        if (self::admin() === null) {
            return [];
        }
        if (self::esGlobal() || self::rol() === 'OPERADOR') {
            return null;
        }

        $idAdmin = self::idAdmin();
        if ($idAdmin === null) {
            return [];
        }

        static $cache = [];
        if (!array_key_exists($idAdmin, $cache)) {
            $stmt = Database::connection()->prepare(
                'SELECT id_parking FROM ADMIN_PARKING WHERE id_admin = :id ORDER BY id_parking'
            );
            $stmt->execute(['id' => $idAdmin]);
            $cache[$idAdmin] = array_map('intval', $stmt->fetchAll(PDO::FETCH_COLUMN));
        }

        return $cache[$idAdmin];
    }

    public static function tieneParking(int $idParking): bool
    {
        $permitidos = self::parkingsPermitidos();

        return $permitidos === null || in_array($idParking, $permitidos, true);
    }

    /**
     * Puede modificar un parking (datos, plazas, tarifas): SUPERADMIN y ADMIN
     * en todos; ADMIN_PARKING solo en los que tiene asignados. AUXILIAR_PARKING
     * y OPERADOR no modifican.
     */
    public static function puedeGestionarParking(int $idParking): bool
    {
        if (in_array(self::rol(), self::GLOBALES, true)) {
            return true;
        }
        if (self::rol() === 'ADMIN_PARKING') {
            return self::tieneParking($idParking);
        }

        return false;
    }

    /** Indica si el rol actual puede moderar/editar reservas. */
    public static function puedeEditarReservas(): bool
    {
        return in_array(self::rol(), ['SUPERADMIN', 'ADMIN', 'ADMIN_PARKING'], true);
    }

    /**
     * Puede registrar entradas y salidas en el control de acceso del parking.
     * Los clientes usan el scope por cliente (solo sus vehículos); esto es para
     * cuentas de administración. OPERADOR es solo consulta.
     */
    public static function puedeRegistrarAcceso(int $idParking): bool
    {
        if (in_array(self::rol(), self::GLOBALES, true)) {
            return true;
        }
        if (in_array(self::rol(), ['ADMIN_PARKING', 'AUXILIAR_PARKING'], true)) {
            return self::tieneParking($idParking);
        }

        return false;
    }

    /**
     * Indica si el rol actual puede registrar accesos en al menos un parking.
     * Es lo que decide si el menú enseña «Cámara» a una cuenta de administración.
     */
    public static function puedeRegistrarAlgunAcceso(): bool
    {
        if (in_array(self::rol(), self::GLOBALES, true)) {
            return true;
        }
        if (in_array(self::rol(), ['ADMIN_PARKING', 'AUXILIAR_PARKING'], true)) {
            $permitidos = self::parkingsPermitidos();
            return $permitidos !== null && $permitidos !== [];
        }

        return false;
    }

    /** Busca a un administrador por identificador. */
    public static function findAdmin(int $id): ?array
    {
        $stmt = Database::connection()->prepare('SELECT * FROM ADMINISTRADOR WHERE id_admin = :id LIMIT 1');
        $stmt->execute(['id' => $id]);
        $row = $stmt->fetch();

        return $row ?: null;
    }

    public static function checkAuth(): void
    {
        $id = self::idCliente();
        if ($id === null) {
            flash('warning', 'Inicia sesión para continuar.');
            redirect('/login.php');
        }

        $stmt = Database::connection()->prepare(
            "SELECT estado FROM CLIENTE WHERE id_cliente = :id LIMIT 1"
        );
        $stmt->execute(['id' => $id]);

        if ($stmt->fetchColumn() !== 'ACTIVO') {
            unset($_SESSION['cliente']);
            flash('warning', 'Esta cuenta está desactivada. Habla con el administrador.');
            redirect('/login.php');
        }
    }

    public static function checkAdmin(): void
    {
        $id = self::idAdmin();
        if ($id === null) {
            flash('warning', 'Inicia sesión como administrador para continuar.');
            redirect('/admin/login.php');
        }

        $stmt = Database::connection()->prepare(
            'SELECT activo, rol, nombre FROM ADMINISTRADOR WHERE id_admin = :id LIMIT 1'
        );
        $stmt->execute(['id' => $id]);
        $fila = $stmt->fetch();

        if (!$fila || (int) $fila['activo'] !== 1) {
            unset($_SESSION['admin']);
            flash('warning', 'Esta cuenta de administración está desactivada.');
            redirect('/admin/login.php');
        }

        // Se refresca el rol en la sesión en cada petición: si un SUPERADMIN
        // lo cambia, el efecto es inmediato sin obligar a volver a entrar.
        $_SESSION['admin']['rol'] = (string) $fila['rol'];
        $_SESSION['admin']['nombre'] = (string) $fila['nombre'];
    }

    /** Deniega la acción con un aviso y vuelve al panel. */
    public static function denegarPermiso(string $mensaje = 'Tu cuenta no tiene permisos para esta acción.'): never
    {
        Security::evento('permiso_denegado', [
            'admin' => self::idAdmin(),
            'rol'   => self::rol(),
            'ruta'  => $_SERVER['SCRIPT_NAME'] ?? '',
            'ip'    => Security::ipCliente(),
        ], 6);
        flash('danger', $mensaje);
        redirect('/admin/index.php');
    }

    /**
     * Exige uno de los roles indicados. Un OPERADOR consulta, pero no
     * cancela reservas ni modifica parkings ni cuentas.
     */
    public static function requireRole(array $roles): void
    {
        self::checkAdmin();
        $rol = self::admin()['rol'] ?? '';

        if (!in_array($rol, $roles, true)) {
            Security::evento('permiso_denegado', [
                'admin' => self::idAdmin(),
                'rol'   => $rol,
                'ruta'  => $_SERVER['SCRIPT_NAME'] ?? '',
                'ip'    => Security::ipCliente(),
            ], 6);
            flash('danger', 'Tu cuenta no tiene permisos para esta acción.');
            redirect('/admin/index.php');
        }
    }

    public static function logout(): void
    {
        $adminId = self::idAdmin();
        if ($adminId !== null) {
            try {
                Audit::log($adminId, 'ADMINISTRADOR', $adminId, 'LOGOUT', null, null);
            } catch (Throwable $e) {
                error_log('[tarraco] no se pudo auditar el logout: ' . $e->getMessage());
            }
        }

        $_SESSION = [];
        if (ini_get('session.use_cookies')) {
            $params = session_get_cookie_params();
            setcookie(session_name(), '', [
                'expires'  => time() - 42000,
                'path'     => $params['path'],
                'domain'   => $params['domain'],
                'secure'   => $params['secure'],
                'httponly' => $params['httponly'],
                'samesite' => $params['samesite'] ?? 'Lax',
            ]);
        }
        session_destroy();
    }

    private static function regenerate(): void
    {
        if (session_status() === PHP_SESSION_ACTIVE) {
            session_regenerate_id(true);
        }
    }

    private static function rehashIfNeeded(
        string $table,
        string $idColumn,
        int $id,
        string $password,
        string $hash
    ): void {
        if (!password_needs_rehash($hash, PASSWORD_BCRYPT, ['cost' => 12])) {
            return;
        }

        $stmt = Database::connection()->prepare(
            "UPDATE {$table} SET password_hash = :hash WHERE {$idColumn} = :id"
        );
        $stmt->execute(['hash' => password_hash($password, PASSWORD_BCRYPT, ['cost' => 12]), 'id' => $id]);
    }
}
