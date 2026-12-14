# Usabilidad · lo que se revisó y lo que se cambió

**Sprint 3 · aplicación Tarraco Parkings.** Repaso de usabilidad hecho el
11/12/2026 sobre las vistas del cliente y del administrador. No es una lista de
deseos: cada punto tiene el fichero y la línea, y los cambios están aplicados.
Lo que no he podido probar se dice al final.

## Cómo se revisó, y con qué límite

En este PC no hay intérprete PHP ni navegador, así que la aplicación **no la he
podido abrir**. Lo que sí se puede hacer, y es lo que hice, es leer el marcado
que generan las vistas y buscar los defectos que se detectan sin ejecutar nada:

```bash
python tools/revisa-usabilidad.py            # informe completo
python tools/revisa-usabilidad.py --min-severidad alta
python tools/verifica-sintaxis.py            # que ningún .php quede desequilibrado
```

El revisor sustituye cada bloque `<?php … ?>` y cada `<?= … ?>` por espacios
manteniendo los saltos de línea, de modo que las etiquetas HTML quedan enteras
y los números de línea del informe son los del fichero. Comprueba:

- controles de formulario sin etiqueta asociada;
- `id` repetidos en la misma página;
- campos de contraseña y correo sin `autocomplete`;
- `datetime-local` sin `min`, que deja elegir horas que el servidor rechaza;
- enlaces con texto genérico («Ver», «aquí»), que en un lector de pantalla se
  anuncian sin contexto;
- enlaces a otra pestaña sin `rel="noopener"`;
- `<button>` sin `type`, que dentro de un formulario se comporta como submit;
- imágenes sin `alt`, tablas sin `caption` y saltos de nivel en los encabezados.

**Lo que el revisor no ve:** si el flujo tiene sentido para una persona, si los
mensajes se entienden, si el orden de los campos es el natural y si algo
funciona en el navegador. Eso exige abrir la aplicación, y queda pendiente.

Lo he escrito así porque el informe automático solo vale para lo que se puede
leer. Lo demás lo digo aparte y sin mezclarlo.

## Lo que se arregló

### 1. La reserva nacía caducada para el recorrido normal

Era el defecto más caro y el que más afectaba a la demostración. El formulario
proponía una entrada **dentro de una hora** (`+1 hour`), pero el control de
acceso solo permite entrar desde **30 minutos antes** de la hora prevista. Un
cliente que reservaba y acto seguido iba a la pantalla de acceso recibía
«Tu reserva empieza a las 23:09; podrás entrar a partir de las 22:39». El
sistema hacía lo correcto; el valor por defecto del formulario empujaba al
error.

- **Ahora:** la entrada propuesta es **dentro de cinco minutos** y la salida,
  tres horas después. Hay margen para elegir vehículo y mirar el precio sin que
  la reserva empiece en el pasado ni quede fuera de la ventana de entrada.
- **Además:** los dos campos llevan `min` con la hora actual, así que el
  navegador no ofrece horas que el servidor va a rechazar, y cada campo lleva
  una línea de ayuda con la regla que le afecta (30 minutos de margen, horas
  completas o fracción).

- **En el navegador:** `app.js` mueve el `min` de la salida con la entrada y,
  si la salida se queda antes, propone una hora más. El servidor lo vuelve a
  comprobar; esto solo evita un viaje de ida y vuelta con un error previsible.

- **Dónde:** `app/public/reservation.php` y `app/public/js/app.js`.

### 2. El enlace «Ver» del listado no decía qué se veía

En `Mis reservas` cada fila tenía un botón «Ver» y otro «PDF». Con lector de
pantalla, ocho enlaces «Ver» seguidos son indistinguibles.

- **Ahora:** el texto visible sigue siendo corto, pero cada enlace lleva un
  `sr-only` con el código de la reserva: «Ver detalle de la reserva
  TRC-2026-0042».
- **Dónde:** `app/public/my-reservations.php`.

### 3. El panel de administración saltaba de `h1` a `h3`

La rejilla de parkings no tenía título de sección, así que los encabezados
pasaban de `h1` a `h3`. No es un adorno: quien navega por encabezados se pierde
un nivel y no sabe si le falta contenido.

- **Ahora:** hay un `h2` «Ocupación por parking» que además pone nombre a un
  bloque que antes empezaba sin decir qué era.
- **Dónde:** `app/public/admin/index.php`.

### 4. El correo del perfil no se podía autocompletar

`login.php` y `register.php` ya llevaban `autocomplete`, pero el campo de
correo del perfil no. Los gestores de contraseñas no lo rellenaban.

- **Ahora:** `autocomplete="email"`.
- **Dónde:** `app/public/profile.php`.

### 5. La portada afirmaba un número que puede cambiar

El texto de bienvenida decía «los tres aparcamientos». El panel permite crear
más, así que la frase podía quedarse mintiendo sin que nadie tocara la portada.

- **Ahora:** el texto no fija el número, y el recuento real sigue saliendo en el
  apartado de parkings con `plural()`.
- **Dónde:** `app/public/index.php`.

## Lo que se revisó y se dejó igual, a propósito

- **`datetime-local` sin `min` en `admin/reservations.php`.** Es el formulario
  con el que el administrador corrige una reserva ya creada. Puede necesitar
  escribir una hora pasada para arreglar un dato, y el servidor sigue validando
  el rango. Poner `min` ahí rompería una corrección legítima.

- **Los formularios con `novalidate`.** No es un descuido: la validación se hace
  en el servidor para que los mensajes salgan en castellano y con el mismo
  texto en todos los navegadores. `register.php` ya marca cada campo con
  `aria-invalid` y su `field-error` al lado.

- **El aviso general de `reservation.php`.** Ahí solo hay un mensaje, pero dice
  qué pasa y el precio se recalcula en vivo mientras se escribe.

- **Los `id` repetidos, los `alt` y los `caption`.** El revisor no encontró
  ninguno: la mayoría de tablas ya llevan `caption` con `sr-only` y las
  imágenes del sitio son decorativas o no existen.

## Lo que queda por comprobar con la aplicación abierta

Nada de esto se puede afirmar sin ejecutarla, y no se presenta como hecho:

- [ ] Que la reserva con el valor por defecto nuevo se crea y se puede entrar
      justo después. Es el cambio con más riesgo: toca el camino principal.

- [ ] Que el precio en vivo sigue cuadrando con el total que se guarda.

- [ ] Que el aviso de 30 minutos y el `min` no se contradicen en el borde
      (reservar a las 23:58 para las 00:03).

- [ ] El recorrido completo en un móvil de verdad, no solo en la vista
      estrecha del navegador.

- [ ] Los mensajes de error tal como los lee una persona: el revisor mira el
      marcado, no la redacción.

## Cómo se cierra

```bash
python tools/verifica-sintaxis.py     # 40 archivos, 0 problemas estructurales
python tools/revisa-usabilidad.py     # 23 vistas, 0 por corregir, 2 aceptados
node --check app/public/js/app.js     # sintaxis del JavaScript
bash scripts/smoke-test.sh            # dentro de la VM, con el stack levantado
```

El smoke test y el `e2e_client.py` siguen siendo la prueba de verdad. Si el
cambio del valor por defecto rompe algo, lo dice el e2e en la primera pasada.

## Actualización 14/12/2026 · el paso que faltaba entre reservar y estar dentro

El recorrido natural se bloqueaba en la VM: al reservar y pagar con el vehículo
`1234JKL` (el del cliente de demostración) y pulsar *Registrar entrada*, la
respuesta era «El vehículo ya consta dentro de un parking». La causa era una
reserva `EN_CURSO` del seed con fechas ya pasadas que nunca se cerraba; no era
el pago, que deja la reserva en `ACTIVA` y el coche fuera.

Cambios de flujo y de pantalla:

- El detalle de la reserva y el panel indican el estado y el siguiente paso:
  con `ACTIVA`, «El vehículo todavía no consta dentro» y un botón
  **Registrar entrada**; con `EN_CURSO`, que se puede salir cuando quiera y un
  botón **Registrar salida**. Los dos enlaces llevan ya el parking y la
  matrícula puestos.
- *Control de acceso* propone el parking y la matrícula de la reserva en vigor,
  muestra si el aviso a la barrera se ha enviado y distingue «Salida
  registrada» de «Acceso autorizado».
- Si la entrada se deniega porque el coche ya está dentro, o la salida porque
  se ha elegido otro parking, el mensaje dice en qué parking está.
- La salida anticipada (antes de la hora prevista) queda explícita en la nota
  de la pantalla: no cobra exceso; solo se cobra si se pasa de 15 minutos.
- `db/init.sql` deja de sembrar reservas `EN_CURSO` y
  `db/migracion-flujo-20261214.sql` limpia las obsoletas de una base creada.

Comprobado en la VM el 14/12/2026: `tests/e2e_client.py` **57/57** y
`tools/prueba_cliente.py --comproba-barrera` **15/15**, con dos órdenes de
apertura en el simulador de barrera. Sigue pendiente la prueba con la placa
física (MicroPython 1.29.0) y el recorrido en un móvil de verdad.

## Actualización 14/12/2026 (tarde) · horario semanal y salida desde el panel

Dos cosas que faltaban en el flujo de usuario:

- **Horario semanal real en los parkings.** El campo «Horario» era solo un
  texto de 80 caracteres que no restringía nada. Ahora el alta y la edición
  tienen «Abierto 24 horas» o «Horario semanal»: días de la semana (casillas),
  hora de apertura y hora de cierre. Se guarda en `dias_semana`,
  `hora_apertura` y `hora_cierre` (migración
  `db/migracion-horarios-20261214.sql`), y el texto `horario` se genera para
  mostrarlo en la portada y en el desplegable de reserva. Un parking puede
  quedar, por ejemplo, de **lunes a miércoles de 10:00 a 16:00**.
  - Una reserva fuera de los días o de la franja se rechaza con el motivo y el
    horario; el cálculo en vivo (`quote.php`) devuelve el mismo error antes de
    enviar el formulario.
  - La entrada en el control de acceso exige que el parking esté abierto en ese
    momento. La **salida no mira el horario**: si el coche está dentro, se
    puede sacar a cualquier hora, también con el parking cerrado.
- **Salida desde los paneles de usuario.** El panel del cliente ya tenía
  «Registrar entrada/salida» en la reserva en curso, pero `Reservation::proxima()`
  ocultaba las reservas `EN_CURSO` cuya hora de salida prevista ya había pasado.
  Ahora una estancia `EN_CURSO` se muestra siempre en el panel y en el acceso,
  y **Mis reservas** añade el botón directo **Registrar entrada** (si está
  `ACTIVA`) o **Registrar salida** (si está `EN_CURSO`) con el parking y la
  matrícula ya puestos.

Comprobado en la VM el 14/12/2026:

- `tests/e2e_client.py`: **64/64** (7 comprobaciones nuevas: alta con horario
  semanal, formulario que conserva días y horas, horario visible al reservar,
  día cerrado, fuera de franja y reserva válida).
- A mano con la cuenta `pere.brau@example.com` y el vehículo `1234JKL`:
  parking lunes-miércoles 10-16 → reserva en jueves rechazada; lunes 17-18
  rechazada; martes 10-12 aceptada; entrada en parking cerrado denegada con
  «El parking está cerrado ahora. Horario: …»; salida registrada con éxito
  desde el panel con el parking cerrado y la hora de salida prevista ya pasada
  (sin exceso, dentro de los 15 minutos de gracia), con el botón visible en
  **Mi panel** y **Mis reservas**, y la barrera avisada.
- `scripts/smoke-test.sh`: **26/26**. `php -l` sin errores en los ocho PHP
  tocados. `revisa-usabilidad.py`: 0 hallazgos por corregir.

## Actualización 14/12/2026 (noche) · roles intermedios

El panel de gestión tenía tres roles, pero `SUPERADMIN` y `ADMIN` hacían
exactamente lo mismo y ninguno estaba limitado a un parking. Se añaden dos
roles intermedios y una página de administración de cuentas:

- `ADMIN_PARKING`: administra solo los parkings que tiene asignados (datos,
  plazas, tarifas, reservas, accesos y auditoría de esos parkings).
- `AUXILIAR_PARKING`: consulta sus parkings y reservas, ve su auditoría y
  registra entradas y salidas en el control de acceso, sin modificar parkings
  ni cancelar reservas.
- `OPERADOR` queda como solo consulta global; ya no puede registrar accesos.
- `SUPERADMIN` gestiona las cuentas de administración en **Administradores**
  (`admin/admins.php`); `ADMIN` es el administrador global y no entra ahí.

En las pantallas:

- El menú muestra el rol de la persona conectada y solo enseña **Clientes** a
  los roles globales y **Administradores** al superadministrador.
- Parkings y reservas filtran por los parkings asignados; donde no se puede
  escribir, los formularios y botones desaparecen y aparece una nota de «solo
  consulta».
- La auditoría se filtra a los parkings asignados: no se ven acciones de
  parkings ajenos ni de tablas sin parking.
- En control de acceso, el operador ve el historial sin formulario; un
  administrador o auxiliar de parking solo puede registrar movimientos en sus
  parkings.

Cuentas de prueba nuevas: `admin.parc@tarraco.local` / `AdminParc1234`
(administrador de Parc Central), `aux.parc@tarraco.local` / `AuxParc1234`
(auxiliar de Parc Central), `admin.port@tarraco.local` / `AdminPort1234`
(administrador de Port Esportiu) y `gestor@tarraco.local` / `Gestor1234`
(administrador global). `db/migracion-roles-20261214.sql` es idempotente.

Comprobado en la VM el 14/12/2026: `tests/e2e_client.py` **93/93** (29
comprobaciones nuevas de roles), con denegaciones efectivas por servidor en
cada caso; `scripts/smoke-test.sh` **26/26**. `php -l` sin errores y
`revisa-usabilidad.py` sin hallazgos.
