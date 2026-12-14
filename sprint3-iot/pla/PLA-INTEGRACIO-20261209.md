# Plan de integración · datos del PC de la compañera y roles por parking

**Sprint 3 (IOT) · ASIX2 0379 · Grupo 6.** Escrito el **09/12/2026**, con menos de una
hora de clase por delante. **Actualización del 14/12/2026:** los roles por parking de este plan ya están
implementados y probados (`ADMIN_PARKING`, `AUXILIAR_PARKING`, página de
administración de cuentas y ámbito en cada consulta; ver `ESTAT.md`). El resto
del documento —la API para el PC de la compañera, el token de dispositivo y el
nodo con cámara— sigue siendo un plan.

**Escrito el 09/12/2026 como plan, no código aplicado en su momento:** nada de lo
que hay aquí estaba implementado todavía. Sirve para empezar la próxima sesión
sin volver a decidir lo que ya está decidido.

---

## 1. La pregunta primero: ¿hace falta el ESP32?

**No. No es imprescindible, y el proyecto no se cae sin él.**

El enunciado pide una barrera física con ESP32 y una cámara. Lo que se evalúa es el
circuito completo: se lee una matrícula, la aplicación decide si el vehículo puede
pasar y la barrera obedece. Ese circuito se puede demostrar entero sin tener el ESP32
en la mesa, con tres piezas que ya están escritas en `sprint3-IOT/pont/`:

| Pieza | Qué hace | Dónde corre |
|---|---|---|
| `simulador_barrera.py` | Hace de ESP32: recibe la orden y mueve un servo simulado | portátil de cualquiera |
| `pont_barrera.py` | Recibe la matrícula por HTTP y publica la orden en MQTT | la VM `sprint2-ubuntu` |
| La aplicación | Comprueba la reserva en la base de datos | la VM `sprint2-ubuntu` |

**Dónde sí hace falta el ESP32:** en el vídeo y en la demostración en directo, porque
una barrera que se mueve de verdad impresiona y el profesor la puede ver. Ese es el
trabajo del PC de la compañera, y encaja bien: ella pone cámara y placa, nosotros
ponemos la lógica y la base de datos.

**Cómo se dice en la memoria, sin que parezca una excusa:** el sistema se ha diseñado
en dos capas, una de decisión (la aplicación y el broker) y otra de campo (el nodo con
cámara y barrera). Las dos capas se comunican por un contrato HTTP y MQTT, y por eso
el nodo se puede sustituir por un simulador sin tocar la lógica. Eso es cierto y
además es una buena decisión de arquitectura, no una disculpa.

---

## 2. Arquitectura para recibir datos del PC de la compañera

### Lo que hay hoy

- La aplicación corre en la VM `sprint2-ubuntu` y se publica por `https://192.168.98.16:8443/`.
- `pont_barrera.py` escucha en `127.0.0.1:8099` y solo atiende a la propia máquina.
- El broker MQTT no se ha arrancado todavía (no hay Docker en el portátil de clase).

### Lo que hay que cambiar

```
PC de la compañera (Druva)                    VM sprint2-ubuntu
┌──────────────────────────┐                 ┌──────────────────────────────┐
│ webcam + papel con matrícula │              │                              │
│        │                 │   HTTPS 8443    │  app/public/api/v1/acceso.php │
│        ▼                 │ ──────────────► │        │                     │
│ OCR (o formulario)       │                 │        ▼                     │
│        │                 │                 │  AccessControl::entrada()    │
│        ▼                 │                 │        │                     │
│ cliente HTTP mínimo      │                 │        ▼                     │
│ (o el mismo pont_barrera)│ ◄────────────── │  pont_barrera → MQTT         │
└──────────────────────────┘   orden de abrir └──────────────┬───────────────┘
                                                             ▼
                                                    simulador o ESP32
```

**Decisión: la compañera no habla MQTT, habla HTTP con la aplicación.** Tres razones:

1. Su PC no tiene por qué instalar `paho` ni certificados del broker.
2. El punto de entrada ya existe como idea: `pont_barrera.py` ya recibe un JSON con
   `parking` y `matricula`. Solo hay que moverlo de `127.0.0.1` a una ruta de la
   aplicación y añadirle autenticación de dispositivo.
3. Si mañana el ESP32 funciona, el mismo contrato le sirve: el ESP32 publica en MQTT y
   el puente no cambia.

**Lo que hay que tocar en `pont_barrera.py`:** menos de lo que parecía. La dirección
 ya es configurable con la variable `HTTP_HOST` (por defecto `127.0.0.1`) y el puerto con
`HTTP_PORT`, así que abrirlo a la red es cuestión de arrancarlo con
`HTTP_HOST=0.0.0.0`. Lo que sí hay que escribir es la comprobación de la cabecera de
 dispositivo: un `if` al principio de `do_POST` y la consulta a `DISPOSITIVO`.

### El nodo de la compañera, en tres versiones por orden de dificultad

| Versión | Qué hace | Riesgo | Tiempo |
|---|---|---|---|
| **A. Formulario web** | Abre una página, teclea la matrícula del papel y envía | Ninguno | 20 min |
| **B. Cámara + OCR** | Captura un fotograma, lee el texto del papel y envía lo que sale | Medio: el OCR con papel escrito a mano acierta poco | 2 a 4 h |
| **C. Cámara + ESP32** | Lo mismo, y además mueve el servo de verdad | Alto: hardware y taller | 4 h o más |

**Recomendación:** hacer la **A** ya, porque es la que garantiza que hay demostración,
y la **B** como mejora si sobra tiempo. La A no es un apaño: es el modo manual que
tiene cualquier sistema real cuando el lector falla, y se puede presentar así.

Para la B, la opción que menos depende de internet es **OpenCV + Tesseract** en local,
con la imagen recortada a la zona del papel y en blanco y negro. Si el papel se escribe
con rotulador grueso y letras grandes, acierta lo suficiente para una demo. Lo que no
hay que hacer es prometer que leerá cualquier matrícula.

### El dato que hay que resolver sí o sí: la red

Los dos portátiles tienen que verse. En el aula están en la misma red, pero el cortafuegos
del portátil que hace de servidor tiene **UFW con política de entrada DROP** (ya pasó el
30/11). Antes de la demo:

```bash
sudo ufw allow 8443/tcp
```

Y el certificado del broker tiene que llevar la IP real del servidor en el SAN. El guion
`mqtt/crea-credencials.sh` ya acepta la IP como primer argumento; hay que pasarle la del
día, no la que está escrita por defecto.

---

## 3. Cambios de seguridad en la aplicación

Lo que ya está bien y no se toca: contraseñas con `password_verify` (bcrypt), CSRF con
`csrf_field()` y `verify_csrf()`, regeneración de sesión al entrar, y auditoría en
`REGISTRO_AUDITORIA`.

Lo que hay que añadir, en orden de importancia:

1. **Autenticación de dispositivo para el nodo.** Hoy la API no existe y cualquier
   `POST` sería anónimo. Cada nodo lleva un token propio; en la base de datos se guarda
   su **hash**, no el token, y se compara con `hash_equals()`. Si se pierde el token, se
   revoca y se emite otro.
2. **Caducidad de sesión por inactividad.** Ahora una sesión de administrador no caduca.
   Treinta minutos para el panel, y `session.cookie_httponly` y `SameSite=Lax`.
3. **Límite de intentos de acceso.** Cinco fallos por cuenta en quince minutos y bloqueo
   temporal. Se puede hacer contando en `REGISTRO_AUDITORIA`, sin tabla nueva.
4. **Límite de peticiones por dispositivo.** Treinta por minuto. Un nodo comprometido no
   puede inundar la base de datos.
5. **HTTPS obligatorio en la API.** Si la petición no es TLS, se rechaza con 400 y se
   audita. El token no viaja nunca en claro.
6. **Auditar también las denegaciones.** Hoy se audita lo que se hace; hay que auditar
   también lo que se intenta y no se permite, sobre todo un administrador que toca un
   parking que no es suyo.
7. **MQTT con un usuario por barrera.** La ACL actual permite `tarraco/barrera/+/obre`
   a `tarraco-app`, y eso está bien. Pero `barrera-sim` puede leer las órdenes de
   **todos** los parkings. Cuando haya más de una barrera, cada una tiene que llevar su
   usuario y su tema: `tarraco/barrera/1/#` para la del parking 1, nada más.

---

## 4. Los roles nuevos

Hoy hay tres roles planos y **ninguno está atado a un parking**:

```
rol ENUM('SUPERADMIN','ADMIN','OPERADOR')
```

`Auth::requireRole()` compara el rol y ya está: un `ADMIN` manda sobre los tres parkings
porque no hay nada que diga lo contrario.

### Los cinco roles que se proponen

| Rol | Alcance | Qué puede hacer | Qué no puede |
|---|---|---|---|
| `SUPERADMIN` | todos los parkings | todo, incluida la gestión de administradores | nada está fuera de su alcance |
| `ADMIN` | todos los parkings | reservas, usuarios, parkings, auditoría | crear otros administradores |
| `ADMIN_PARKING` | **uno o varios, los de su tabla** | lo mismo que `ADMIN` pero solo en los suyos | ver ni tocar los demás |
| `OPERADOR` | los parkings que tenga asignados | consultar reservas, abrir barrera a mano, leer auditoría | crear, modificar ni cancelar |
| `LECTOR` | los suyos | solo consultar y exportar | cualquier escritura |

`ADMIN_PARKING` es el **subrol de administrador** que pedías: mismas capacidades que un
administrador, pero encapsulado en su parking. `LECTOR` y `OPERADOR` son los de poco
calibre: sirven para que una persona pueda mirar sin poder romper nada.

**Decisión de diseño:** el defecto del `ENUM` pasa de `'ADMIN'` a `'OPERADOR'`. Si
alguien crea una cuenta y se olvida de decir el rol, no nace administrador.

### El DDL, listo para revisar (no aplicar sin copia)

```sql
-- 1. Un rol nuevo en el ENUM. Cambia también el valor por defecto.
ALTER TABLE ADMINISTRADOR
  MODIFY rol ENUM('SUPERADMIN','ADMIN','ADMIN_PARKING','OPERADOR','LECTOR')
  NOT NULL DEFAULT 'OPERADOR';

-- 2. Qué parkings puede tocar cada administrador. Sin filas, no toca ninguno.
CREATE TABLE ADMIN_PARKING (
  id_admin   INT UNSIGNED NOT NULL,
  id_parking INT UNSIGNED NOT NULL,
  PRIMARY KEY (id_admin, id_parking),
  CONSTRAINT fk_ap_admin   FOREIGN KEY (id_admin)   REFERENCES ADMINISTRADOR (id_admin)
    ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_ap_parking FOREIGN KEY (id_parking) REFERENCES PARKING (id_parking)
    ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Alcance de cada administrador. SUPERADMIN y ADMIN no necesitan filas: ven todo.';

-- 3. Los nodos de campo: cámara, barrera o las dos cosas.
CREATE TABLE DISPOSITIVO (
  id_dispositivo  INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre          VARCHAR(60)  NOT NULL,
  id_parking      INT UNSIGNED NOT NULL,
  token_hash      CHAR(64)     NOT NULL,   -- sha256 del token, nunca el token
  activo          TINYINT(1)   NOT NULL DEFAULT 1,
  ultima_conexion DATETIME         NULL,
  PRIMARY KEY (id_dispositivo),
  UNIQUE KEY uq_dispositivo_token (token_hash),
  CONSTRAINT fk_disp_parking FOREIGN KEY (id_parking) REFERENCES PARKING (id_parking)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Un nodo pertenece a un parking y solo puede pedir accesos de ese parking.';
```

**Antes de ejecutarlo:** `mysqldump` de la base entera, y comprobar que el `ENUM` actual
no tiene ningún valor que se pierda. Si un rol existente no está en la lista nueva, el
`ALTER` lo convierte a cadena vacía y la cuenta se queda sin permisos sin avisar.

### Los tres métodos que hay que añadir a `Auth`

```php
// Los parkings que puede gestionar el administrador de la sesión.
// SUPERADMIN y ADMIN devuelven todos; el resto, los de ADMIN_PARKING.
Auth::parkingsPermitidos(): array

// ¿Puede tocar este parking concreto?
Auth::puedeParking(int $idParking): bool

// Corta la petición si no puede. Es el que se pone en cada página del panel.
Auth::requireParking(int $idParking): void
```

Y después, en cada página de `app/public/admin/`, cambiar el `requireRole()` suelto por
una comprobación doble: primero el rol, después el parking. Las páginas afectadas son
`parkings.php`, `reservations.php`, `users.php`, `audit.php` e `index.php`.

---

## 5. Orden de trabajo, y qué queda pendiente

Menos de una hora no da para implementar esto. Lo que se puede hacer hoy es dejar el
plan y, como mucho, el DDL escrito. El resto va por bloques:

| Bloque | Qué | Horas | Depende de |
|---|---|---|---|
| **1** | DDL de roles, tabla de parkings y tabla de dispositivos, con copia previa | 1 h | nada |
| **2** | `Auth::parkingsPermitidos()` y `requireParking()`, y aplicarlo en las cinco páginas del panel | 2 h | bloque 1 |
| **3** | `POST /api/v1/acceso.php` con token de dispositivo y auditoría | 2 h | bloque 1 |
| **4** | `pont_barrera.py` en `0.0.0.0` con cabecera de dispositivo, y prueba desde otro PC | 1 h | bloque 3 |
| **5** | Formulario mínimo en el PC de la compañera (versión A) | 1 h | bloque 3 |
| **6** | Lectura de matrícula con webcam y Tesseract (versión B) | 3 h | bloque 5 |
| **7** | MQTT con un usuario por barrera y ACL por parking | 1 h | nada |
| **8** | Caducidad de sesión, límite de intentos y HTTPS obligatorio | 2 h | bloque 2 |
| **9** | ESP32 de verdad, servo y vídeo | 4 h o más | hardware |

**Lo que hay que hacer antes que nada, y no depende de nosotros:** confirmar con la
compañera qué tiene exactamente (¿ESP32?, ¿servo?, ¿cámara USB o webcam del portátil?),
si puede traer el portátil el día de la demo, y en qué red estará. Sin eso, los bloques
5, 6 y 9 se planifican a ciegas.

**Lo que se queda pendiente y hay que decir en la memoria:** el broker no se ha
arrancado nunca, la API no existe, los roles no están aplicados y la lectura de
matrícula no está probada. Ninguna de esas cuatro cosas se puede presentar como hecha.

---

## 6. Lo que este plan no hace

- **No toca `sprint2/`.** El ZIP entregado y su hash se quedan como están. Los cambios
  van sobre la copia de trabajo y se documentan aparte.
- **No cambia el formato de la entrega.** El documento del Sprint 3 va en APA y se
  genera con `entrega.apa()` y `valida_apa.py`, como dice `FORMAT-APA.md`.
- **No promete que el OCR acierte.** Con papel y rotulador se puede demostrar, pero no
  es un lector de matrículas de verdad y en la memoria hay que decirlo así.
