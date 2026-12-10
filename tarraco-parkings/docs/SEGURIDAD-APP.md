# Seguridad de la aplicación web · endurecimiento del 10/12/2026

Este documento recoge lo que se cambió en la aplicación después de la entrega
del Sprint 2, por qué, y cómo se comprobó. **Todo lo que hay aquí está medido
contra el stack real** (Apache + PHP 8.2 + MariaDB en la VM `sprint2-ubuntu`),
no es una lista de buenas intenciones.

## 1. Lo que ya estaba bien (y no se ha tocado)

Antes de este trabajo la aplicación ya tenía lo importante:

- Consultas preparadas en toda la capa de datos; el único SQL con interpolación
  (`Auth::rehashIfNeeded`) usa nombres de tabla internos, nunca entrada del
  usuario.
- `password_hash` con bcrypt coste 12 y `password_verify`, con rehash
  automático si el coste cambia.
- Token CSRF en todos los formularios POST (`verify_csrf`), y ninguna acción que
  modifique datos por GET.
- `session_regenerate_id(true)` al iniciar sesión, cookies `HttpOnly`, `Secure`
  y `SameSite=Lax`, `session.use_strict_mode`.
- Escapado con `e()` en las plantillas; `textContent` y no `innerHTML` en el JS.
- Control de acceso por rol y comprobación de propiedad en las reservas
  (`Reservation::find($id, $idCliente)`), sin IDOR evidente.
- Registro de auditoría de las acciones de administración.

## 2. Lo que se ha añadido

### 2.1 Cabeceras de seguridad (CSP, HSTS y compañía)

Las pone **PHP**, en `app/src/Security.php` → `Security::headers()`, que se
llama desde `bootstrap.php` antes de cualquier salida. Se hace en PHP y no solo
en Apache para que valgan también detrás del proxy de la demo.

- `Content-Security-Policy` con `script-src 'self'` y **sin** `unsafe-inline`:
  un `<script>` inyectado no se ejecuta. `style-src` sí admite inline porque las
  plantillas usan atributos `style=""` sueltos, y un estilo no ejecuta código.
  `object-src 'none'`, `base-uri 'none'` y `frame-ancestors 'self'` cierran el
  resto.
- `Strict-Transport-Security: max-age=31536000; includeSubDomains`, solo cuando
  la petición llega por HTTPS.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`,
  `Referrer-Policy: strict-origin-when-cross-origin`,
  `Cross-Origin-Opener-Policy: same-origin` y
  `Permissions-Policy` cerrando cámara, micrófono, geolocalización y pago.

Para que la CSP no rompa nada se quitaron los dos únicos manejadores inline que
quedaban (`onclick="window.print()"` y `onchange="this.form.submit()"`) y se
pasaron a `app/public/js/app.js` con atributos `data-`.

En Apache quedan solo HSTS (para las respuestas que no llegan a PHP: 404,
errores) y el endurecimiento de TLS: fuera SSLv3, TLS 1.0 y 1.1, suites solo
AEAD (GCM/CHACHA20), sin RC4, 3DES ni export, y sin tickets de sesión.

### 2.2 Freno a la fuerza bruta

Tabla nueva `INTENTO_LOGIN` (una fila por intento, con correo, IP, resultado y
fecha). `Auth::bloqueoPorIntentos()` cuenta los fallos de los últimos
**15 minutos** y, a partir de **5**, deja de comparar la contraseña: la cuenta
espera. Al entrar bien se borran los fallos de esa cuenta; cada cierto tiempo se
tiran las filas de más de 7 días.

Detalles que importan:

- El mensaje de error es el mismo exista o no la cuenta: no se puede usar el
  formulario para averiguar qué correos están dados de alta.
- El bloqueo es por cuenta, no global: un ataque contra una cuenta no deja
  fuera a los demás.
- Si la tabla no existe (instalación sin la migración), la aplicación **no se
  bloquea**: se registra en el log y se sigue. Es preferible a quedarse sin
  poder entrar.
- La IP se toma de `REMOTE_ADDR`, no de cabeceras que el cliente pueda falsear.
  Detrás del proxy de la demo todas las peticiones parecen del proxy, así que
  el límite efectivo es por cuenta.

### 2.3 Política de contraseñas

Una sola regla, en `Security::motivoContrasenaInvalida()`, aplicada al alta y al
cambio de contraseña:

- Mínimo **10** caracteres (antes 8), máximo 72 (límite de bcrypt).
- Letras y números.
- No puede contener el correo de la cuenta **ni su parte de antes de la
  arroba**: «pepe2026» para `pepe@…` se rechaza.
- Lista corta de contraseñas comunes (`password123`, `1234567890`,
  `tarracoparkings`…) rechazada.

## 3. Cómo se comprueba

Todo esto está automatizado en `scripts/smoke-test.sh`, bloque **4.b**, y se
ejecuta contra el stack levantado:

```
4.b. Seguridad de la aplicación web
  OK    la CSP no permite JavaScript inline
  OK    HSTS presente
  OK    X-Content-Type-Options: nosniff
  OK    X-Frame-Options presente
  OK    sin manejadores de eventos inline
  OK    el límite de intentos bloquea a la sexta prueba
  OK    la tabla INTENTO_LOGIN existe
```

Resultado de la última ejecución completa en la VM (10/12/2026): **26/26**.

Además se probó a mano, con `curl` y cookies reales:

- Cinco contraseñas malas y la sexta: bloqueada con «Demasiados intentos
  fallidos».
- Con la contraseña **correcta** durante el bloqueo: sigue bloqueada.
- Otra cuenta distinta: entra sin problema (el bloqueo no es global).
- Alta con contraseña corta, común, sin números o con el correo: rechazada con
  el motivo correcto.
- Alta con contraseña válida y login posterior: 303 al panel.

## 4. Cómo se aplica en una instalación que ya existe

La tabla va en `db/init.sql` para las instalaciones nuevas. Para una base que ya
tiene datos, sin borrarla:

```bash
docker compose exec -T db mariadb -uroot -p"$DB_ROOT_PASSWORD" tarraco_parkings \
    < db/migracion-seguridad.sql
```

El script es idempotente (`CREATE TABLE IF NOT EXISTS`).

## 5. Lo que sigue sin hacerse, y por qué

- **Segundo factor (TOTP)** para el panel de administración: es la mejora con
  más impacto que queda, pero exige decidir dónde se guarda el secreto y cómo se
  recupera si se pierde el móvil. No entra sin esa decisión.
- **Bloqueo por IP además de por cuenta**: con el proxy de la demo todas las
  peticiones llegan de la misma IP, así que un límite por IP bloquearía a toda
  la clase. Habría que confiar en `X-Forwarded-For` del proxy, y eso exige
  configurar el proxy para que lo ponga él y no el cliente.
- **Gestión de secretos**: las contraseñas de demostración siguen en
  `db/init.sql`. En un despliegue real se generarían al instalar y no estarían
  en el repositorio.
- **WAF**: fuera del alcance de una práctica; el freno a la fuerza bruta y la
  CSP cubren lo que se puede cubrir con el código de la aplicación.

## 6. Lo que la aplicación le cuenta al SIEM

La aplicación no se queda en defenderse: deja constancia de lo que intentan
contra ella. `Security::evento()` escribe una línea por evento en
`/var/log/tarraco/seguridad.log` (en la VM, `logs/seguridad.log` del proyecto).

**Contrato con el SIEM: cinco campos fijos, siempre, en este orden.**

```
TARRACO-SEC [nivel=N ]evento=X email=Y ip=Z ruta=R motivo=M [extras]
```

| Evento | Cuándo se emite |
|---|---|
| `login_fallido` | usuario o contraseña incorrectos (cliente o admin) |
| `login_correcto` | acceso correcto, para poder correlacionar con los fallos |
| `cuenta_bloqueada` | se han superado los 5 fallos en 15 minutos |
| `csrf_invalido` | token CSRF malo y presente, o ausente |
| `permiso_denegado` | un rol sin permiso intenta una acción de administración |
| `alta_rechazada` | la política de contraseñas ha cortado un alta |

Tres decisiones que no son obvias:

1. **Campos fijos con `na`.** Los eventos no siempre tienen matrícula o correo;
   en vez de omitir el campo, se escribe `na`. Así el decoder del SIEM no tiene
   que adivinar posiciones y una regla puede contar sobre cualquier evento.
2. **Fichero propio, no `error_log`.** El `error_log` de PHP antepone
   `[fecha]`, y con eso el decoder de Roundcube del ruleset de Wazuh se queda
   la línea antes de que llegue al decoder de Tarraco. Pasó, y está documentado
   en `sprint3-iot/siem/README.md`.
3. **Nunca se escribe la contraseña, ni el hash, ni el cuerpo de la petición.**
   Solo lo que hace falta para investigar: qué evento, con qué cuenta, desde
   qué IP, en qué ruta y con qué motivo.

El resultado, medido contra el gestor: la regla 100110 de Wazuh convierte cinco
fallos sueltos en **una alerta de nivel 12** con la IP de origen. El detalle
está en `sprint3-iot/siem/README.md`.

## 7. Cómo se despliega el cambio

```bash
cd /opt/tarraco-parkings
sudo docker compose build app && sudo docker compose up -d app
```

El `docker-compose.yml` monta `./logs` en `/var/log/tarraco`; el agente Wazuh
del host lee de ahí. Sin ese volumen, los eventos se quedan dentro del
contenedor y el SIEM no ve nada.
