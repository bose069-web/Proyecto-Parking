// Presentacion del Sprint 1 (16:9) -> slides.html
//
// Cada diapositiva va seguida de un bloque .notas con el guion del orador,
// que se imprime en el PDF pero no se proyecta. El guion esta escrito para
// durar entre 5 y 10 minutos (el limite que pide el enunciat): en total unas
// 1.120 palabras, repartidas en 18 bloques, que son unos ocho minutos a 140
// palabras por minuto.
//
// Los diagramas usan las variantes apaisadas (nombre en sufijo _h): la
// diapositiva es de 265 x 139 mm y los diagramas verticales, casi cuadrados,
// salen con la letra en 2 px al proyectarlos. Las variantes apaisadas las
// generan gen-usos.mjs, gen-flujos.mjs y gen-infra.mjs.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { ASSETS_DIR, BUILD_DIR, ROOT } from './paths.mjs';
import { ganttHtml } from './gantt.mjs';

const css = readFileSync(join(ROOT, 'slides.css'), 'utf8');
const img = (n) => `<img src="assets/${n}.svg" alt="${n}">`;

const MIEMBROS = [
  ['Arquitecto / Analista', 'Pere Brau Martínez', 'PB'],
  ['Virtuoso / Explorador', 'Mehta, Dhruva Pankajkumar', 'DM'],
  ['Artista / Diplomático', 'Seck, Boubacar', 'BS'],
];

/** Una diapositiva: titulo + cuerpo + guion del orador. */
const slide = ({ n, titulo, kicker, cuerpo, notas }) => `
<section class="slide">
  <h1>${n ? `<span class="n">${n}</span>` : ''}${titulo}</h1>
  ${kicker ? `<p class="kicker">${kicker}</p>` : ''}
  ${cuerpo}
</section>
${notas ? `<div class="notas">${notas}</div>` : ''}`;

const S = [];

// ---------------------------------------------------------------- 1 Portada
S.push(`
<section class="slide cover">
  <div>
    <div class="inst"><b>Institut Vidal i Barraquer</b> &nbsp;·&nbsp; ASIX2 0379</div>
    <h1>Sistema de Reservas<br>de Parking para Tarragona</h1>
    <div class="rule"></div>
    <h2>Sprint 1 &mdash; Esquema funcional, modelo E/R, equipamiento y plan del proyecto</h2>
    <dl class="members">
      ${MIEMBROS.map(([rol, nom, r]) => `<div><dt>${rol}</dt><dd>${nom} <span>(${r})</span></dd></div>`).join('\n      ')}
    </dl>
  </div>
  <div class="foot">
    <span>Proyecto 1 &mdash; Fase 1</span>
    <span>Grupo 6 &middot; Exposición oral</span>
  </div>
</section>
<div class="notas">
  <p><b>Buenos días.</b> Somos el grupo 6 y presentamos el Sprint 1 del sistema de reservas de plazas de parking de Tarragona.</p>
  <p>En este sprint <b>no hemos implementado el sistema</b>: presentamos qué vamos a hacer, con qué datos lo sostenemos, con qué equipamiento y cómo se planifica.</p>
  <p>Vamos bien de tiempo: <b>unos ocho minutos</b>. Reparto: <b>Pere</b> el modelo de datos y el servidor, <b>Dhruva</b> el esquema funcional y el equipamiento, y yo la planificación.</p>
</div>`);

// ------------------------------------------------------- 2 Qué vamos a hacer
S.push(slide({
  n: '1',
  titulo: 'Qué vamos a hacer',
  kicker: 'El problema y la solución',
  cuerpo: `
  <p class="big">Reservar una plaza de parking en línea, con el acceso controlado por matrícula y el pago resuelto.
    <small>Para los usuarios finales, para la gestión municipal y para el propio parking.</small></p>
  <div class="cols">
    <div class="card"><h3>El problema</h3><p>Hoy la gestión de los aparcamientos municipales es manual: no se sabe qué plaza está libre, no se puede garantizar el sitio reservado y el cobro del exceso depende de que haya alguien en la caseta.</p></div>
    <div class="card access"><h3>La solución</h3><p>Una aplicación web con dos interfaces —usuario y administración— y un subsistema de control de acceso. El lector de matrícula abre la barrera si la reserva es válida y, a la salida, calcula y cobra el exceso.</p></div>
  </div>`,
  notas: `<p>El encargo es del enunciado: gestionar las reservas de los aparcamientos municipales de Tarragona.</p>
  <p>Las tres partes del sistema —usuario, administración y control de acceso— <b>convergen en la misma entidad, la reserva</b>. De ella cuelgan el precio, el pago, el PDF, la entrada, la salida y el cobro del exceso.</p>`,
}));

// ------------------------------------------------------ 3 Alcance del Sprint 1
S.push(slide({
  n: '2',
  titulo: 'Alcance de este sprint',
  kicker: 'Qué sí y qué no',
  cuerpo: `
  <div class="cols">
    <div>
      <h3 style="font-size:13pt;color:var(--access);margin:0 0 3mm">Lo que entregamos</h3>
      <ul>
        <li><strong>Esquema funcional</strong>: 31 casos de uso priorizados, tres flujos y la máquina de estados de la reserva.</li>
        <li><strong>Modelo de datos</strong> en notación Chen, con sus claves foráneas y sus relaciones.</li>
        <li><strong>Equipamiento</strong>: qué servidor, qué red y qué dispositivos de acceso, y por qué.</li>
        <li><strong>El plan del proyecto</strong>: tareas, prioridades, reparto de roles e hitos.</li>
      </ul>
    </div>
    <div>
      <h3 style="font-size:13pt;color:var(--pay);margin:0 0 3mm">Lo que NO entregamos</h3>
      <ul>
        <li>El código de la aplicación.</li>
        <li>El montaje físico del servidor y de la red.</li>
        <li>La integración con el lector de matrícula real.</li>
      </ul>
      <p style="font-size:10pt;color:var(--muted)">Todo eso es Sprint 2. Lo que dejamos aquí es la base conceptual que <b>condiciona</b> esa implementación.</p>
    </div>
  </div>
  <div class="stats" style="margin-top:4mm">
    <div><b>31</b><span>casos de uso<br>catalogados y priorizados</span></div>
    <div><b>10</b><span>entidades en el<br>modelo de datos</span></div>
    <div><b>28</b><span>reglas de negocio<br>verificables</span></div>
    <div><b>11</b><span>fases de trabajo<br>planificadas</span></div>
  </div>`,
  notas: `<p>Conviene ser claros, porque es la pregunta que más nos van a hacer: aquí <b>no hay producto funcionando</b>, hay diseño y plan.</p>
  <p>No es nada descartable: el modelo de datos y las reglas de negocio se convierten directamente en el script <code>CREATE TABLE</code> y en los casos de prueba del Sprint 2.</p>`,
}));

// ---------------------------------------------------- 4 Decisiones de diseño
S.push(slide({
  n: '3',
  titulo: 'Seis decisiones que condicionan el modelo',
  kicker: 'Los supuestos que dejamos fijados y por qué',
  cuerpo: `
  <table class="data sm" style="font-size:9.5pt">
    <thead><tr><th style="width:8mm">#</th><th style="width:62mm">Decisión</th><th>Por qué</th></tr></thead>
    <tbody>
      <tr><td class="num">1</td><td><strong>Solo entra quien tiene reserva activa</strong></td><td>Es lo coherente con un sistema de reservas y evita la sobreocupación. Sin reserva se deniega y se registra la incidencia.</td></tr>
      <tr><td class="num">2</td><td><strong>Entidad <code>TARIFA</code> separada</strong></td><td>Permite historizar precios y aplicar tarifas por tipo de plaza sin tocar la estructura de <code>PARKING</code>.</td></tr>
      <tr><td class="num">3</td><td><strong>La reserva ocupa una plaza concreta</strong></td><td>Garantiza el sitio reservado y permite detectar ocupaciones indebidas. Por eso <code>id_plaza</code> es obligatoria.</td></tr>
      <tr><td class="num">4</td><td><strong>Las reservas no se eliminan</strong></td><td>Lo dice el enunciado: solo se cancelan. Se traduce en <code>ON DELETE RESTRICT</code> en todas las claves foráneas de <code>RESERVA</code>.</td></tr>
      <tr><td class="num">5</td><td><strong>Datos de pago tokenizados</strong></td><td>Nunca guardamos datos de tarjeta: solo la referencia opaca que devuelve la pasarela.</td></tr>
      <tr><td class="num">6</td><td><strong>El equipamiento se modela</strong></td><td>Cada lector de matrícula es una fila de <code>DISPOSITIVO</code>: sin ella no se puede saber qué cámara leyó una matrícula.</td></tr>
    </tbody>
  </table>`,
  notas: `<p>Estas seis decisiones son las que más condicionan el resto, y las elegimos por criterio, no por defecto.</p>
  <p>La <b>primera</b> es la más discutible: el enunciado no la especifica. La opción B sería dejar entrar si hay plazas libres; elegimos la A.</p>
  <p>La <b>cuarta</b> tiene un efecto técnico claro: si nada se borra, ninguna clave foránea puede ir en cascada. La <b>sexta</b> conecta el modelo con el capítulo 4.</p>`,
}));

// -------------------------------------------------------- 5 Esquema funcional
S.push(slide({
  n: '4',
  titulo: 'Esquema funcional del sistema',
  kicker: 'Actores, áreas y la relación de casos de uso',
  cuerpo: `
  <figure class="fit">
    ${img('casos_us_h').replace('<img ', '<img style="max-height: 82mm" ')}
    <figcaption><b>Figura.</b> Tres áreas —cliente, administración y control de acceso— y el visitante sin registrar. Cada actor entra por su área.</figcaption>
  </figure>
  <div class="cols" style="margin-top:2mm">
    <div class="card compact client"><h3>Cliente</h3><p>Se registra, mantiene su perfil, sus vehículos y sus métodos de pago. Reserva, paga y descarga el PDF.</p></div>
    <div class="card compact access"><h3>Control de acceso</h3><p>No es una persona: es el lector y la barrera. Lee, valida contra el servidor, abre o bloquea y registra.</p></div>
  </div>`,
  notas: `<p>Este es el mapa general: tres áreas, y cada actor entra por la suya.</p>
  <p>Lo que conviene destacar es que <b>el control de acceso no es una persona</b>: es un subsistema. El lector dispara el proceso, valida y decide sin intervención humana.</p>
  <p>Hemos hecho <b>un diagrama por área</b>: con 31 casos de uso en un solo dibujo sería ilegible.</p>`,
}));

// ------------------------------------------------- 6 y 7 Casos de uso por área
// Los dos diagramas de detalle van en diapositivas propias: medidos juntos y en
// dos columnas, la letra se queda en 2 px; con una sola figura a todo el ancho
// se leen sin esfuerzo.
S.push(slide({
  n: '5',
  titulo: 'Casos de uso · cliente',
  kicker: 'Registro, perfil y el proceso de reserva',
  cuerpo: `
  <figure class="fit">
    ${img('casos_us_cliente_h').replace('<img ', '<img style="max-height: 84mm" ')}
    <figcaption><b>Figura.</b> El visitante sin registrar solo puede consultar, registrarse o iniciar sesión; el resto de casos exigen sesión iniciada.</figcaption>
  </figure>
  <p style="font-size:10.5pt;margin-top:2mm">El proceso de reserva es una cadena de cinco pasos hasta el PDF. «include» en gris discontinuo: comportamiento obligatorio.</p>`,
  notas: `<p>Registro, perfil, vehículos, métodos de pago y el proceso de reserva: cinco pasos hasta el PDF.</p>
  <p>Lo relevante es que el visitante sin registrar solo puede consultar y crearse la cuenta; todo lo demás exige sesión iniciada.</p>
  <p>Y «Confirmar reserva y pagar» incluye siempre «Seleccionar horario y consultar precio»: es una relación «include», no una casualidad.</p>`,
}));

S.push(slide({
  n: '6',
  titulo: 'Casos de uso · administración',
  kicker: 'Catálogo, tarifas y gestión de reservas',
  cuerpo: `
  <figure class="fit">
    ${img('casos_us_admin_h').replace('<img ', '<img style="max-height: 72mm" ')}
    <figcaption><b>Figura.</b> Catálogo, tarifas y gestión de reservas. Los dos últimos casos —inventario de hardware y estado de los dispositivos— son los que exigen el equipamiento del capítulo 4.</figcaption>
  </figure>
  <p style="font-size:10.5pt;margin-top:2mm"><span style="color:#B9770E">«extend»</span> en naranja: opcional · De acuerdo con el enunciado, el administrador puede <strong>modificar</strong> y <strong>cancelar</strong> reservas, pero <strong>nunca eliminarlas</strong>: esa restricción se traslada al modelo de datos como integridad referencial.</p>`,
  notas: `<p>Administración: mantener el catálogo y operar sobre las reservas. Es fácil cumplir «no se eliminan» poniendo un botón menos en la web; nosotros lo hemos trasladado también a la base de datos, que es donde de verdad se garantiza.</p>
  <p>Los dos últimos casos de uso son los de equipamiento: inventario de dispositivos y consulta de su estado.</p>`,
}));

// ---------------------------------------------------- 8 Cómo funciona
S.push(slide({
  n: '7',
  titulo: 'Cómo funciona',
  kicker: 'Reserva, entrada y salida',
  cuerpo: `
  <figure class="fit">
    ${img('flux_reserva_h').replace('<img ', '<img style="max-height: 84mm" ')}
    <figcaption><b>Proceso de reserva.</b> Las cajas rojas son las ramas en las que se deniega: «no» informa y devuelve el error, «sí» continúa.</figcaption>
  </figure>
  <p style="font-size:10.5pt;margin-top:2mm">Entrada y salida son el mismo circuito con dos diferencias: en la entrada se comprueba la franja y en la salida si la estancia supera la prevista. La validación es de <strong>tres condiciones encadenadas</strong>: matrícula conocida, reserva activa y franja vigente.</p>`,
  notas: `<p>Este es el flujo que más se va a preguntar. El usuario elige aparcamiento y horario, se comprueba que hay plaza y se calcula el precio.</p>
  <p>Lo importante es la <b>última decisión</b>: la reserva no nace activa. Se crea en PENDIENTE y solo pasa a ACTIVA cuando la pasarela confirma el pago.</p>
  <p>Si el pago falla no se pierde nada. A la salida se compara la estancia real con la prevista y, si hay exceso, se cobra un segundo pago.</p>`,
}));

// ------------------------------------------------------- 9 Modelo de datos
S.push(slide({
  n: '8',
  titulo: 'El modelo de datos',
  kicker: 'Notación Chen: 10 entidades, 15 relaciones, 14 claves foráneas',
  cuerpo: `
  <figure class="fit">
    ${img('er_chen_s').replace('<img ', '<img style="max-height: 92mm" ')}
    <figcaption><b>Figura.</b> Notación Chen: <strong>rectángulos</strong> = entidades, <strong>rombos</strong> = relaciones, <strong>óvalos</strong> = atributos, y las cardinalidades en las líneas. La relación con <b>TARIFA</b> va en trazo discontinuo porque no hay clave foránea: el precio se congela en la reserva al crearla.</figcaption>
  </figure>
  <div class="legend">
    <span><i style="background:#1a4e89"></i> Entidad</span>
    <span><i style="background:#b9770e"></i> Relación</span>
    <span><i style="background:#5d6d7e"></i> Atributo</span>
    <span><i style="background:#8e9aaf"></i> Relación sin clave foránea</span>
  </div>`,
  notas: `<p>Aquí entra Pere. La idea que hay que quedarse es que <b>todo cuelga de la reserva</b>.</p>
  <p>RESERVA tiene cinco claves foráneas: cliente, vehículo, aparcamiento, plaza y método de pago. Es intencionado, porque una reserva es literalmente eso.</p>
  <p>Y fíjense en TARIFA, la única relación <b>sin clave foránea</b>: el importe se congela en la reserva al crearla, para que un cambio de precios no altere lo ya facturado.</p>`,
}));

// ------------------------------------------ 10 Entidades y reglas clave
S.push(slide({
  n: '9',
  titulo: 'Entidades y reglas de negocio',
  kicker: 'Tres bloques y las reglas que no fallan',
  cuerpo: `
  <table class="data sm" style="font-size:9.5pt">
    <thead><tr><th style="width:46mm">Bloque</th><th>Entidades</th><th style="width:70mm">Qué aportan</th></tr></thead>
    <tbody>
      <tr><td><strong>Cuenta</strong></td><td class="mono">CLIENTE, VEHICULO, METODO_PAGO</td><td>Quién reserva, con qué vehículo y cómo paga. La matrícula es la clave natural del vehículo porque es lo que lee el lector.</td></tr>
      <tr><td><strong>Servicio</strong></td><td class="mono">PARKING, PLAZA, TARIFA</td><td>Dónde se aparca, cuántas plazas hay y a qué precio, con historial de tarifas.</td></tr>
      <tr><td><strong>Operación</strong></td><td class="mono">RESERVA, PAGO, REGISTRO_ACCESO, DISPOSITIVO</td><td>El hecho en sí, el dinero, la auditoría de accesos y el lector que hizo cada lectura.</td></tr>
    </tbody>
  </table>
  <div class="cols" style="margin-top:3mm">
    <div class="card compact pay"><h3>El precio se calcula, no se inventa</h3><p><code>importe_base</code> = horas × <code>precio_hora</code>; <code>importe_gestion</code> = 10% de la base; total = base + gestión. Y los importes quedan <strong>congelados</strong> en la reserva.</p></div>
    <div class="card compact admin"><h3>Las reservas no se borran</h3><p>Cancelar cambia el estado y libera la plaza. No hay <code>DELETE</code> en ninguna parte y todas las claves foráneas de <code>RESERVA</code> van con <code>ON DELETE RESTRICT</code>.</p></div>
    <div class="card compact access"><h3>Dos clientes, la misma plaza, no</h3><p>Una plaza tiene como mucho <strong>una reserva activa por franja</strong>. Se comprueba con <code>SELECT … FOR UPDATE</code> dentro de una transacción, para que dos usuarios a la vez no se queden la misma plaza.</p></div>
  </div>
  <p style="font-size:10pt;margin-top:2mm">Las <strong>28 reglas</strong> están escritas de forma comprobable: en el Sprint 2 cada una es un caso de prueba de aceptación.</p>`,
  notas: `<p>Las diez entidades se agrupan en tres bloques por criterio funcional, no técnico.</p>
  <p>Lo que más nos costó decidir fue <b>duplicar las fechas en RESERVA</b>. Guardar solo las previstas impediría distinguir un retraso de la entrada de un exceso de la salida.</p>
  <p>De las 28 reglas, destaco la tercera: la plaza se bloquea con <code>FOR UPDATE</code> dentro de una transacción, para que dos usuarios no puedan obtener la misma plaza a la vez.</p>`,
}));

// ------------------------------------------------- 11, 12 y 13 Equipamiento
// La topología va partida en dos figuras, cada una en su diapositiva: en un
// solo grafo, con los cinco bloques, la letra se queda en 6,4 px.
S.push(slide({
  n: '10',
  titulo: 'El equipamiento del proyecto · la red',
  kicker: 'Salida a Internet, centro de datos y oficina',
  cuerpo: `
  <figure class="fit">
    ${img('infra_red_h').replace('<img ', '<img style="max-height: 79mm" ')}
    <figcaption><b>Figura.</b> Doble WAN, cortafuegos perimetral, el centro de datos y las sedes de trabajo —los tres aparcamientos y la oficina—, cada una con su switch.</figcaption>
  </figure>
  <div class="cols" style="margin-top:2mm">
    <div class="card compact access"><h3>7 VLAN</h3><p>Un lector comprometido en la red de control de acceso no tiene ruta hacia la base de datos. La segmentación no es estética.</p></div>
    <div class="card compact pay"><h3>Doble WAN y SAI</h3><p>Dos salidas a Internet con failover y apagado ordenado del servidor ante corte de corriente: el coste es de los cables, no del servicio.</p></div>
  </div>`,
  notas: `<p>El sistema necesita un servidor, una red y, en este caso, unos dispositivos que abran la barrera. Definimos <b>qué hace falta y por qué</b>, sin inventar precios: los precios se piden a tres proveedores en el Sprint 2.</p>
  <p>La razón de las VLAN no es estética: es que un lector de matrícula comprometido no pueda llegar a la base de datos.</p>`,
}));

S.push(slide({
  n: '11',
  titulo: 'El equipamiento del proyecto · los aparcamientos',
  kicker: 'Tres sedes, seis vías de acceso y el mismo equipamiento en todas',
  cuerpo: `
  <figure class="fit">
    ${img('infra_par_h').replace('<img ', '<img style="max-height: 86mm" ')}
    <figcaption><b>Figura.</b> Los tres aparcamientos municipales: 210 + 150 + 320 plazas y 2 + 1 + 3 vías de acceso. El equipamiento de cada vía es el del capítulo 4.</figcaption>
  </figure>
  <p style="font-size:10.5pt;margin-top:2mm">Cada sede repite el mismo equipamiento y solo cambia el número de vías: 680 plazas y seis puntos de acceso. Un switch por recinto hace que una avería no deje fuera más de un aparcamiento.</p>`,
  notas: `<p>Aquí se ve por qué el dimensionado son 680 plazas y seis puntos de acceso: el equipamiento es el mismo en las tres sedes y solo cambia el número de vías.</p>
  <p>Lo que se pide es lo mínimo que permite el automatismo: espiral, cámara, controlador, barrera y terminal. Ni una cámara más ni una spiral de más.</p>`,
}));

S.push(slide({
  n: '12',
  titulo: 'El equipamiento del proyecto · por qué este',
  kicker: 'Criterio de elección de cada pieza',
  cuerpo: `
  <table class="data sm" style="font-size:9.5pt">
    <thead><tr><th style="width:38mm">Qué</th><th>Por qué este</th></tr></thead>
    <tbody>
      <tr><td><strong>Servidor rack 2U</strong></td><td>RAID 6 por hardware, 2 fuentes y red agregada. Con RAID por software, una caída deja la base de datos en mal estado y hay que reconstruir el volumen a mano.</td></tr>
      <tr><td><strong>NAS de copias</strong></td><td>RAID 6 aparte: si cae el servidor, las copias siguen accesibles. Es el destino de la copia diaria y semanal.</td></tr>
      <tr><td><strong>Switch + cortafuegos</strong></td><td>Uno por recinto y doble WAN, para que ni una avería del switch ni la pérdida del proveedor tumben el sistema.</td></tr>
      <tr><td><strong>7 VLAN</strong></td><td>Un lector comprometido en la red de control de acceso no tiene ruta hacia la base de datos.</td></tr>
      <tr><td><strong>Dispositivos por vía</strong></td><td>Espiral, cámara, controlador, barrera y terminal. Se pide lo mínimo que permite el automatismo completo.</td></tr>
    </tbody>
  </table>
  <div class="cols" style="margin-top:3mm">
    <div class="card compact pay"><h3>RAID 6, no RAID 5</h3><p>Cuesta la mitad del espacio útil, pero con 680 plazas en juego un segundo fallo durante una reconstrucción no es aceptable.</p></div>
    <div class="card compact admin"><h3>Sin precios inventados</h3><p>Las características mínimas sí quedan fijadas; los importes se piden a tres proveedores en el Sprint 2 y se comparan con los cuatro criterios del capítulo 4.</p></div>
  </div>`,
  notas: `<p>La decisión más discutida es el <b>RAID 6</b> en vez del RAID 5. Cuesta la mitad del espacio útil, pero con 680 plazas en juego un segundo fallo durante una reconstrucción no es aceptable.</p>
  <p>Y sobre los precios: aquí no hay cifras inventadas. Fijamos las características mínimas, que es lo que permite comparar ofertas, y el dinero se pregunta en el Sprint 2.</p>`,
}));

// ---------------------------------------------------- 13 El plan
S.push(slide({
  n: '13',
  titulo: 'El plan del proyecto',
  kicker: '11 fases, 27 subtareas, 5 semanas',
  cuerpo: `
  <p>Metodología ágil por sprints de una semana, con un <strong>tablero de tareas compartido</strong> (una tarjeta por tarea, con su responsable y su etiqueta de prioridad), un <strong>diagrama de Gantt</strong> generado a partir de la misma lista de tareas y <strong>Git</strong> con ramas <code>main</code> y <code>develop</code>. Las tareas se priorizan con MoSCoW: <strong>P1 crítica</strong>, <strong>P2 alta</strong> y <strong>P3 media</strong>.</p>
  <div class="stats" style="margin-top:3mm">
    <div><b>11</b><span>fases, de análisis<br>a entrega</span></div>
    <div><b>27</b><span>subtareas con<br>responsable único</span></div>
    <div><b>3</b><span>miembros, carga<br>repartida 13/13/12</span></div>
    <div><b>6</b><span>hitos de control<br>revisados cada semana</span></div>
  </div>
  <div class="cols" style="margin-top:3mm">
    <div class="card compact access"><h3>El camino crítico pasa por el modelo E/R</h3><p>No se puede escribir una línea de SQL sin él. Por eso lo resolvimos en la <strong>primera semana</strong>.</p></div>
    <div class="card compact client"><h3>El equipamiento arranca en paralelo</h3><p>La fase 2 solo depende de la lista de requisitos, así que avanza en la misma semana que el análisis.</p></div>
  </div>`,
  notas: `<p>El plan: once fases y veintisiete subtareas, cada una con un único responsable y un criterio de aceptación verificable.</p>
  <p>La carga está repartida a tercios y las tareas críticas están en las dos primeras semanas, que es cuando todavía hay margen para reaccionar.</p>
  <p>Si hay que quedarse con una sola idea del plan, es esta: <b>el modelo E/R es el camino crítico</b>.</p>`,
}));

// ---------------------------------------------------- 14 Gantt
S.push(slide({
  n: '14',
  titulo: 'Diagrama de Gantt',
  kicker: 'Secuenciación y carga de trabajo',
  cuerpo: `
  <table class="gantt compacto">
    <thead>
      <tr><th class="num"></th><th>Fase</th><th class="prio">Prio.</th><th class="role">Rol</th>
      <th class="chart"><div class="weeks"><span>Sem. 3</span><span>Sem. 4</span><span>Sem. 5</span><span>Sem. 6</span><span>Sem. 7</span></div></th></tr>
    </thead>
    <tbody>${(() => {
      const html = ganttHtml({ soloFases: true });
      return html.replace(/^[\s\S]*?<tbody>/, '').replace(/<\/tbody>[\s\S]*$/, '');
    })()}</tbody>
  </table>
  <p style="font-size:10pt;margin-top:2mm">Azul: <strong>Pere</strong> · Lila: <strong>Dhruva</strong> · Verde: <strong>Boubacar</strong>. Las dos primeras semanas son de análisis y equipamiento; desde la semana 5 entra el desarrollo por módulos.</p>`,
  notas: `<p>Este es el Gantt a nivel de fases; la versión completa, con las veintisiete subtareas, está en el documento.</p>
  <p>Mirad cómo cada color se concentra en un tipo de tarea: el azul de Pere es modelo de datos y servidor, el lila de Dhruva es análisis funcional y equipamiento de acceso, y el verde de Boubacar es coordinación, red y ejecución.</p>`,
}));

// ---------------------------------------------------- 15 Quién hace qué
S.push(slide({
  n: '15',
  titulo: 'Quién hace qué y con qué riesgos',
  kicker: 'Roles, hitos y lo que puede salir mal',
  cuerpo: `
  <div class="cols">
    <div>
      <h3 style="font-size:12.5pt;color:var(--navy);margin:0 0 2mm">Reparto</h3>
      <table class="data sm" style="font-size:9.5pt">
        <thead><tr><th style="width:30mm">Miembro</th><th>Responsabilidad</th></tr></thead>
        <tbody>
          <tr><td><strong>Pere</strong> <span style="color:#5d6d7e">(PB)</span></td><td>Arquitectura de datos, coordinación, servidor y RAID, cableado del centro de datos.</td></tr>
          <tr><td><strong>Dhruva</strong> <span style="color:#5d6d7e">(DM)</span></td><td>Actores, casos de uso, flujos, modelo relacional y equipamiento de las vías de acceso.</td></tr>
          <tr><td><strong>Boubacar</strong> <span style="color:#5d6d7e">(BS)</span></td><td>Tablero de tareas y versiones, elementos de red, equipos de oficina, módulos y pruebas.</td></tr>
        </tbody>
      </table>
      <h3 style="font-size:12.5pt;color:var(--navy);margin:3mm 0 2mm">Hitos</h3>
      <p style="font-size:10pt">Modelo E/R validado (sem. 3) · Esquema funcional (sem. 4) · Equipamiento definido (sem. 4) · Planificación cerrada (sem. 5) · Entrega y exposición (sem. 7)</p>
    </div>
    <div>
      <h3 style="font-size:12.5pt;color:var(--navy);margin:0 0 2mm">Riesgos con más impacto</h3>
      <table class="data sm" style="font-size:9.5pt">
        <thead><tr><th>Riesgo</th><th style="width:16mm">Prob.</th><th style="width:16mm">Impacto</th></tr></thead>
        <tbody>
          <tr><td>Retraso en la definición del modelo de datos</td><td class="num">Alta</td><td class="num">Alta</td></tr>
          <tr><td>El lector de matrícula lee mal en condiciones reales</td><td class="num">Media</td><td class="num">Alta</td></tr>
          <tr><td>Ambigüedad del enunciado sobre la política de entrada</td><td class="num">Media</td><td class="num">Alta</td></tr>
          <tr><td>El coste del equipamiento sube al pedir precios</td><td class="num">Media</td><td class="num">Media</td></tr>
        </tbody>
      </table>
      <div class="card compact pay" style="margin-top:2mm"><h3>La mitigación del riesgo alto</h3><p>No es «tenemos cuidado»: es <strong>resolver el modelo en la primera semana</strong>. Y la ambigüedad del enunciado se mitiga dejándola por escrito y justificada.</p></div>
    </div>
  </div>`,
  notas: `<p>El reparto sale de la prueba de personalidad que hicimos al principio, y después equilibramos la carga: trece, trece y doce tareas.</p>
  <p>El riesgo que más nos preocupa es el retraso del modelo, y la mitigación es deliberadamente fuerte: no «vamos a tener cuidado», sino resolverlo en la primera semana.</p>
  <p>Y la ambigüedad del enunciado la hemos mitigado <b>dejando constancia escrita</b> de la decisión tomada.</p>`,
}));

// ------------------------------------------- 16 Trazabilidad curricular
S.push(slide({
  n: '16',
  titulo: 'Qué asignatura cubre qué',
  kicker: 'El proyecto no es solo de una asignatura',
  cuerpo: `
  <table class="data sm" style="font-size:9pt">
    <thead><tr><th style="width:50mm">Asignatura</th><th>Qué aporta al proyecto</th><th style="width:56mm">Dónde se trabaja</th></tr></thead>
    <tbody>
      <tr><td><strong>ASIX1 0371 · Fonaments de Maquinari</strong></td><td>Selección del equipamiento con criterios técnicos: servidor, RAID, elementos de red, dispositivos de acceso y equipos de oficina.</td><td>Capítulo 4 y tareas 2.1 a 2.7</td></tr>
      <tr><td><strong>ASIX2 0374 · Administración de Sistemas Operativos</strong></td><td>Servidor GNU/Linux, servicios (Apache, MariaDB, SSH), usuarios y permisos, y automatización de las copias de seguridad.</td><td>Tareas 2.2, 4.3 y 9</td></tr>
      <tr><td><strong>ASIX2 0375 · Servicios de Red e Internet</strong></td><td>Topología en estrella, VLAN, enrutamiento, cortafuegos, DNS y DHCP, cableado estructurado y monitorización con SNMP.</td><td>Apartados 4.3 y 4.6; tareas 2.3 y 2.6</td></tr>
      <tr><td><strong>ASIX2 0378 · Seguridad y Alta disponibilidad</strong></td><td>Certificado SSL, cifrado de datos, copias incrementales y completas, RAID, redundancia, SAI e integridad referencial del modelo.</td><td>Apartados 4.2 y 4.6; capítulo 3; tarea 9</td></tr>
      <tr><td><strong>ASIX2 0379 · Proyecto de ASIX en red</strong></td><td>Coordinación de todo lo anterior: modelo de datos, aplicación web, planificación e integración de las partes.</td><td>Todo el documento</td></tr>
    </tbody>
  </table>
  <div class="card compact" style="margin-top:2mm;border-left-color:var(--pay)"><h3>Por qué importa</h3><p>El proyecto no está partido en asignaturas: <strong>el mismo modelo de datos, el mismo servidor y la misma instalación</strong> dan contenido a todas. Por eso la fase 2 —elegir y justificar el equipamiento— depende solo de la lista de requisitos y puede empezar en la primera semana.</p></div>`,
  notas: `<p>Esta diapositiva responde a «¿esto es solo un proyecto web?». No: las cinco asignaturas trabajan sobre el mismo sistema.</p>
  <p>La que más pesa aquí es Fonaments de Maquinari, de primer año: el capítulo 4 entero es suyo.</p>
  <p>Y fíjense en que casi ninguna tarea es de una sola asignatura: elegir el servidor es de Maquinari, de Sistemas Operativos y de Seguridad a la vez.</p>`,
}));

// ---------------------------------------------------- 17 Sprint 2 y cierre
S.push(slide({
  n: '17',
  titulo: 'Y a partir de aquí',
  kicker: 'Qué hacemos en el Sprint 2',
  cuerpo: `
  <div class="cols" style="margin-top:2mm">
    <div>
      <ol style="padding-left:6mm;margin:0;font-size:11pt">
        <li>El <strong>modelo relacional</strong> y el script <code>CREATE TABLE</code> derivado del modelo de hoy.</li>
        <li>El <strong>montaje físico</strong>: conexionado del rack, etiquetado y parametrización de los lectores.</li>
        <li>El <strong>servidor</strong>: Apache, PHP, MySQL y certificado SSL.</li>
        <li>Los <strong>módulos</strong>: usuarios, reservas y administración.</li>
      </ol>
    </div>
    <div>
      <ol start="5" style="padding-left:6mm;margin:0;font-size:11pt">
        <li>El <strong>control de acceso</strong> con lectura de matrícula y cálculo de excesos.</li>
      </ol>
      <div class="stats" style="margin-top:3mm">
        <div><b>31</b><span>casos de uso<br>priorizados</span></div>
        <div><b>10</b><span>entidades y 14<br>claves foráneas</span></div>
        <div><b>28</b><span>reglas de negocio<br>comprobables</span></div>
      </div>
    </div>
  </div>
  <div class="cols" style="margin-top:3mm">
    <div class="card compact client"><h3>Lo que hemos entregado</h3><p>Esquema funcional con 31 casos de uso, modelo de datos en notación Chen, equipamiento definido y plan completo con su trazabilidad curricular.</p></div>
    <div class="card compact access"><h3>Lo que queda</h3><p>Montar el equipamiento elegido, convertir el modelo en el esquema real de la base de datos y empezar el desarrollo por módulos, con las reglas de negocio como criterio de aceptación.</p></div>
  </div>`,
  notas: `<p>Para cerrar, este es el orden: primero el modelo relacional, después el montaje físico y el servidor, y a partir de ahí los módulos, empezando por usuarios.</p>
  <p>Y lo que queríamos dejar claro: <b>las 28 reglas de negocio que hemos escrito hoy son los casos de prueba del Sprint 2</b>. No es un trabajo que se tira después.</p>
  <p>Estamos a vuestra disposición. Gracias.</p>`,
}));

// ----------------------------------------------------------------- Ensamblado
const html = `<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Sprint 1 · Sistema de Reservas de Parking para Tarragona</title>
<style>${css}</style>
</head>
<body>
${S.join('\n')}
</body>
</html>`;

mkdirSync(ASSETS_DIR, { recursive: true });
const out = join(BUILD_DIR, 'slides.html');
writeFileSync(out, html);
console.log(`slides.html: ${html.length} chars, ${S.length} bloques, ${S.filter((s) => s.includes('<section class="slide')).length} diapositivas`);
