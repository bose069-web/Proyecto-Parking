<?php
declare(strict_types=1);

/**
 * Medidas de seguridad transversales: cabeceras, política de contraseñas y
 * límite de intentos de acceso.
 *
 * Está aparte de Auth para que las páginas puedan usar la política de
 * contraseñas sin arrastrar la sesión, y para que las cabeceras se puedan
 * probar solas.
 */
final class Security
{
    /** Intentos fallidos permitidos por cuenta antes de bloquear. */
    public const INTENTOS_MAXIMOS = 5;

    /** Ventana del bloqueo, en minutos. */
    public const VENTANA_MINUTOS = 15;

    /**
     * Cabeceras de seguridad. Se envían desde PHP además de desde Apache:
     * así valen también cuando la aplicación corre detrás de otro servidor
     * (el proxy de la demo) o con `php -S` en las pruebas.
     */
    public static function headers(): void
    {
        if (headers_sent()) {
            return;
        }

        header('X-Content-Type-Options: nosniff');
        header('X-Frame-Options: SAMEORIGIN');
        header('Referrer-Policy: strict-origin-when-cross-origin');
        header('Cross-Origin-Opener-Policy: same-origin');
        // La cámara se permite solo a la propia página (camera=(self)): es la
        // que usa el lector de matrículas (camara.php). Micrófono, geolocalización
        // y pago siguen cerrados.
        header('Permissions-Policy: geolocation=(), camera=(self), microphone=(), payment=()');

        // Todo el JavaScript vive en /js/app.js y todo el CSS en /css/, así
        // que los scripts no necesitan 'unsafe-inline'. Los estilos sí: hay
        // atributos style="" sueltos en las plantillas, y un style inline no
        // permite ejecutar código. Nada de object/embed y nada de enmarcar la
        // aplicación desde otro sitio.
        header(
            "Content-Security-Policy: default-src 'self'; "
            . "script-src 'self'; "
            . "style-src 'self' 'unsafe-inline'; "
            . "img-src 'self' data:; "
            . "font-src 'self'; "
            . "connect-src 'self'; "
            . "form-action 'self'; "
            . "base-uri 'none'; "
            . "frame-ancestors 'self'; "
            . "object-src 'none'"
        );

        if (self::esHttps()) {
            header('Strict-Transport-Security: max-age=31536000; includeSubDomains');
        }
    }

    public static function esHttps(): bool
    {
        if (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') {
            return true;
        }
        // Detrás del proxy de la demo, el TLS termina antes de llegar a PHP.
        return ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https';
    }

    /**
     * Devuelve el motivo por el que la contraseña no vale, o null si vale.
     * Se aplica al alta y al cambio de contraseña.
     */
    public static function motivoContrasenaInvalida(string $password, string $email = ''): ?string
    {
        if (mb_strlen($password) < 10) {
            return 'La contraseña debe tener al menos 10 caracteres.';
        }
        if (strlen($password) > 72) {
            return 'La contraseña no puede superar los 72 caracteres.';
        }
        if (!preg_match('/[A-Za-z]/', $password) || !preg_match('/[0-9]/', $password)) {
            return 'La contraseña debe incluir letras y números.';
        }
        // Se compara con el correo entero y con su parte de antes de la
        // arroba: la gente usa «pepe2026», no «pepe@example.com2026».
        $correo = mb_strtolower(trim($email));
        if ($correo !== '') {
            $partes = [$correo];
            $arroba = mb_strpos($correo, '@');
            if ($arroba !== false) {
                $local = mb_substr($correo, 0, $arroba);
                if (mb_strlen($local) >= 4) {
                    $partes[] = $local;
                }
            }
            foreach ($partes as $trozo) {
                if (stripos($password, $trozo) !== false) {
                    return 'La contraseña no puede contener el correo de la cuenta.';
                }
            }
        }

        // Lista corta de las contraseñas que más se usan. No es un diccionario
        // completo: es el filtro que atrapa lo que la gente teclea con prisa.
        $comunes = [
            '1234567890', '12345678910', 'contrasena', 'contraseña1', 'password12',
            'qwertyuiop', 'administrador', 'tarracoparkings', '123456789a',
            'abcdefghij', 'abc1234567', 'password123', 'admin12345',
        ];
        $minusculas = mb_strtolower($password);
        foreach ($comunes as $comun) {
            if ($minusculas === $comun || str_contains($minusculas, $comun)) {
                return 'Esa contraseña es demasiado común. Elige otra.';
            }
        }

        return null;
    }

    /**
     * Cuántos intentos fallidos ha habido para esta cuenta dentro de la
     * ventana. Si la tabla de auditoría no existe (una instalación a la que
     * le falta la migración), devuelve 0 y no bloquea a nadie: es preferible
     * a dejar la aplicación sin poder entrar.
     */
    public static function intentosFallidos(string $email, string $ip): int
    {
        try {
            // La fecha de corte se calcula en PHP: un marcador dentro de
            // `INTERVAL :x MINUTE` no lo acepta MariaDB en todos los casos.
            $desde = (new DateTimeImmutable('-' . self::VENTANA_MINUTOS . ' minutes'))
                ->format('Y-m-d H:i:s');

            $stmt = Database::connection()->prepare(
                'SELECT COUNT(*) FROM INTENTO_LOGIN
                  WHERE email = :email
                    AND exito = 0
                    AND fecha > :desde'
            );
            $stmt->execute(['email' => mb_strtolower(trim($email)), 'desde' => $desde]);

            return (int) $stmt->fetchColumn();
        } catch (Throwable $e) {
            error_log('[tarraco] sin tabla INTENTO_LOGIN: ' . $e->getMessage());
            return 0;
        }
    }

    /** Apunta un intento, con éxito o sin él. Nunca rompe la petición. */
    public static function registraIntento(string $email, string $ip, bool $exito): void
    {
        try {
            $stmt = Database::connection()->prepare(
                'INSERT INTO INTENTO_LOGIN (email, ip, exito, fecha)
                 VALUES (:email, :ip, :exito, NOW())'
            );
            $stmt->execute([
                'email' => mb_substr(mb_strtolower(trim($email)), 0, 120),
                'ip'    => mb_substr($ip, 0, 45),
                'exito' => $exito ? 1 : 0,
            ]);

            if ($exito) {
                // Al entrar bien se borran los fallos de esa cuenta: el
                // usuario legítimo recupera su margen.
                $limpia = Database::connection()->prepare(
                    'DELETE FROM INTENTO_LOGIN WHERE email = :email AND exito = 0'
                );
                $limpia->execute(['email' => mb_substr(mb_strtolower(trim($email)), 0, 120)]);
            } else {
                // Limpieza barata: de vez en cuando se tiran los intentos
                // viejos para que la tabla no crezca sin fin.
                if (random_int(1, 50) === 1) {
                    Database::connection()->exec(
                        'DELETE FROM INTENTO_LOGIN WHERE fecha < (NOW() - INTERVAL 7 DAY)'
                    );
                }
            }
        } catch (Throwable $e) {
            error_log('[tarraco] no se pudo registrar el intento: ' . $e->getMessage());
        }
    }

    /**
     * Escribe un evento de seguridad en una línea, con un formato estable y
     * una marca al principio. El SIEM (Wazuh) lo decodifica con una regla
     * propia; el prefijo es lo que permite distinguirlo del ruido de PHP.
     *
     *   TARRACO-SEC evento=login_fallido origen=cliente email=... ip=... ruta=...
     *
     * No se registra nunca la contraseña, ni el hash, ni el contenido de la
     * petición: solo lo que hace falta para investigar el incidente.
     *
     * Va a un fichero propio y no a error_log por dos razones: el mensaje
     * queda al principio de la línea (sin el "[fecha]" que añade PHP), que es
     * lo que necesita el decoder del SIEM; y los eventos de seguridad no se
     * mezclan con los avisos de PHP.
     */
    public static function evento(string $evento, array $datos = [], int $nivel = 0): void
    {
        // Contrato con el SIEM: cinco campos fijos, siempre, en este orden.
        //   TARRACO-SEC evento=... email=... ip=... ruta=... motivo=... [extras]
        // Los que no aplican van como "na" para que el decoder del SIEM no
        // tenga que adivinar posiciones. Un contrato estable vale más que un
        // formato "bonito" que cambia según el evento.
        $fijos = [
            'evento' => $evento,
            'email'  => $datos['email'] ?? 'na',
            'ip'     => $datos['ip'] ?? self::ipCliente() ?: 'na',
            'ruta'   => $datos['ruta'] ?? ($_SERVER['SCRIPT_NAME'] ?? 'na'),
            'motivo' => $datos['motivo'] ?? 'na',
        ];

        $partes = ['TARRACO-SEC'];
        if ($nivel > 0) {
            $partes[] = 'nivel=' . $nivel;
        }

        foreach ($fijos as $clave => $valor) {
            $partes[] = $clave . '=' . self::campo((string) $valor);
        }

        // Extras: lo que no esté en los cinco fijos. Van detrás y el SIEM los
        // ignora salvo que una regla los pida.
        foreach ($datos as $clave => $valor) {
            if (!array_key_exists($clave, $fijos)) {
                $partes[] = $clave . '=' . self::campo((string) $valor);
            }
        }

        $linea = implode(' ', $partes) . "\n";
        $destino = getenv('SECURITY_LOG') ?: '/var/log/tarraco/seguridad.log';

        // Ni el evento puede acabar en la respuesta HTML, ni un fallo al
        // escribir el log puede tumbar la petición del usuario.
        if (@file_put_contents($destino, $linea, FILE_APPEND | LOCK_EX) === false) {
            error_log(rtrim($linea));
        }
    }

    /** Sanea un valor para que quepa en una línea clave=valor. */
    private static function campo(string $valor): string
    {
        if ($valor === '') {
            return 'na';
        }

        // Sin espacios, comillas ni saltos: el decoder separa por espacios.
        $limpio = preg_replace('/[^A-Za-z0-9@._:\/-]/', '_', $valor);
        return $limpio === '' ? 'na' : $limpio;
    }

    /** IP del cliente, sin fiarse de cabeceras que el cliente pueda falsear. */
    public static function ipCliente(): string
    {
        return (string) ($_SERVER['REMOTE_ADDR'] ?? '');
    }
}
