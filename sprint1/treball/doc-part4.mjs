import { ER } from './er-model.mjs';

const svgIn = (name) => `<img src="assets/${name}.svg" alt="Diagrama ${name}">`;

const B = [];

// ---------- Descripción ampliada de cada entidad ----------
const DESC = {
  CLIENTE: 'Personas registradas, tanto clientes finales como administradores. El campo <code>password_hash</code> almacena el resultado de <code>password_hash()</code> de PHP y nunca el texto en claro; <code>documento_ident</code> permite validar que la reserva es a nombre del usuario real.',
  VEHICULO: 'Cada cliente puede tener uno o varios vehículos. La matrícula es la clave natural del vehículo y es lo que lee el lector óptico. Un vehículo se da de baja con <code>activo = FALSE</code> para no perder su historial de reservas.',
  PARKING: 'Aparcamientos municipales gestionados por la empresa. Incluye la capacidad total y las coordenadas para que el cliente vea la ubicación. El estado distingue un aparcamiento operativo de uno en mantenimiento, que no acepta reservas nuevas.',
  PLAZA: 'Plazas de cada aparcamiento; la combinación de <code>id_parking</code> y <code>codigo_plaza</code> es única. El estado se deriva de las reservas asociadas pero se mantiene materializado para las consultas de disponibilidad en tiempo real.',
  RESERVA: 'Entidad central del sistema. Vincula un cliente, un vehículo, un aparcamiento y una plaza concreta durante una franja horaria. Descompone el precio en importe base, gastos de gestión y total, y separa las horas previstas de las reales, lo que permite detectar excesos. El <code>codigo_reserva</code> es el código legible que recibe el cliente (p. ej. <code>RSV-2026-0042</code>).',
  METODO_PAGO: 'Métodos de pago de cada cliente. Solo se guarda un <code>token</code> opaco devuelto por la pasarela: nunca números de tarjeta. Puede haber un único método por defecto por cliente.',
  PAGO: 'Registro inmutable de cada transacción. Una reserva puede generar dos (el pago inicial y el cobro por exceso), de ahí el campo <code>tipo_pago</code>. <code>referencia_externa</code> guarda el identificador de la pasarela para conciliar.',
  REGISTRO_ACCESO: 'Auditoría de los movimientos en las vías de entrada y salida, tanto autorizados como denegados, con su <code>motivo_denegacion</code>. La matrícula se guarda tal como la leyó el dispositivo, para detectar lecturas con errores.',
  TARIFA: 'Precio por hora de un aparcamiento, con el porcentaje de gastos de gestión y su vigencia. Modelarlo aparte permite conservar el historial de precios y aplicar tarifas de campaña sin alterar el modelo.',
  DISPOSITIVO: 'Equipamiento instalado en cada aparcamiento: lector de matrícula, controlador de vía, terminal de pago y switch del recinto. Se guardan la marca, el modelo y el número de serie, que es único, y el estado, que decide si la vía puede trabajar en modo automático o tiene que pasar a manual.',
};

// ---------- Relaciones con clave foránea ----------
const REL = [
  ['CLIENTE', 'VEHICULO', 'tiene', '1', '0..*', 'id_cliente', 'Un cliente puede tener entre 0 y muchos vehículos. Cada vehículo pertenece a un único cliente.'],
  ['CLIENTE', 'RESERVA', 'realiza', '1', '0..*', 'id_cliente', 'Un cliente puede hacer muchas reservas a lo largo del tiempo. Una reserva pertenece a un único cliente, titular de los importes.'],
  ['CLIENTE', 'METODO_PAGO', 'registra', '1', '0..*', 'id_cliente', 'Un cliente puede tener varios métodos de pago. El método por defecto debe pertenecer al cliente de la reserva.'],
  ['VEHICULO', 'RESERVA', 'participa en', '1', '0..*', 'id_vehiculo', 'Un vehículo puede figurar en muchas reservas sucesivas. Solo puede haber una reserva activa por vehículo y aparcamiento a la vez.'],
  ['VEHICULO', 'REGISTRO_ACCESO', 'genera', '1', '0..*', 'id_vehiculo', 'Cada movimiento queda asociado al vehículo leído. La matrícula leída se guarda aparte para auditoría.'],
  ['PARKING', 'PLAZA', 'contiene', '1', '0..*', 'id_parking', 'Un aparcamiento se compone de muchas plazas; la suma no debe superar <code>num_total_plazas</code>.'],
  ['PARKING', 'RESERVA', 'recibe', '1', '0..*', 'id_parking', 'Un aparcamiento recibe muchas reservas. En estado <code>mantenimiento</code> no admite reservas nuevas.'],
  ['PARKING', 'TARIFA', 'aplica', '1', '0..*', 'id_parking', 'Un aparcamiento puede tener varias tarifas sucesivas, una por periodo de vigencia.'],
  ['RESERVA', 'PLAZA', 'asignada a', '0..1', '1', 'id_plaza', 'Una plaza puede ser reservada sucesivamente por clientes distintos, pero solo por una reserva activa a la vez.'],
  ['RESERVA', 'PAGO', 'genera', '1', '0..*', 'id_reserva', 'Una reserva genera un pago inicial y, si procede, un segundo por exceso. Es 1:N porque hay casos con dos pagos.'],
  ['RESERVA', 'REGISTRO_ACCESO', 'registra', '1', '0..*', 'id_reserva', 'Una reserva genera exactamente dos registros: entrada y salida. Es 1:N porque los accesos denegados también se registran.'],
  ['RESERVA', 'METODO_PAGO', 'paga con', '0..1', '1', 'id_metodo_pago', 'Una reserva se paga con como mucho un método, que se reutiliza para el cobro del exceso.'],
  ['TARIFA', 'RESERVA', 'precio calculado con', '1', '0..*', '— (lógica)', 'El precio se calcula con la tarifa vigente en la creación y se congela en la reserva, para que una actualización de precios no altere importes ya facturados.'],
  ['PARKING', 'DISPOSITIVO', 'instala', '1', '0..*', 'id_parking', 'Un aparcamiento tiene muchos dispositivos: al menos un lector de matrícula y una barrera por vía.'],
  ['DISPOSITIVO', 'REGISTRO_ACCESO', 'realiza la lectura', '0..1', '1', 'id_dispositivo', 'Cada registro de acceso guarda qué equipo hizo la lectura. Sin esta clave no se puede auditar una matrícula mal leída.'],
];

// ---------- Atributos destacados por entidad ----------
const DESTACADOS = {
  CLIENTE: '<code>email</code> y <code>documento_ident</code> únicos; <code>password_hash</code> con hash y <i>salt</i>.',
  VEHICULO: '<code>matricula</code> única, es la que lee el lector óptico.',
  PARKING: '<code>num_total_plazas</code> como capacidad declarada y control por <code>estado</code>.',
  PLAZA: '<code>id_parking</code> + <code>codigo_plaza</code> identifican la plaza de forma única.',
  RESERVA: 'Fechas previstas y reales por separado; <code>importe_base</code>, <code>importe_gestion</code>, <code>importe_total</code> y <code>importe_exceso</code> congelados.',
  METODO_PAGO: '<code>token</code> opaco en lugar de datos de tarjeta; un solo <code>por_defecto</code> por cliente.',
  PAGO: '<code>tipo_pago</code> distingue el pago de la reserva del cobro por exceso.',
  REGISTRO_ACCESO: 'Tabla de solo inserción: los registros no se actualizan ni se borran, para conservar la traza de auditoría.',
  TARIFA: '<code>precio_hora</code> y <code>porcentaje_gestion</code> con <code>fecha_inicio_vigencia</code> y <code>fecha_fin_vigencia</code>.',
  DISPOSITIVO: '<code>num_serie</code> único; <code>estado</code> y <code>ubicacion</code> para saber qué equipo hay en cada vía y en qué condiciones.',
};

B.push(`
<h1 class="section" id="s3">3. Modelo Entidad/Relación de la base de datos</h1>

<h2 id="s3.1">3.1 Diagrama E/R</h2>
<p>La figura 3.1 presenta el modelo de datos completo en <strong>notación Chen</strong> (Peter Chen, 1976): cada entidad es un <strong>rectángulo</strong>, cada relación un <strong>rombo</strong> y cada atributo un <strong>óvalo</strong>, con las cardinalidades indicadas en las líneas. En total son <strong>10 entidades, 15 relaciones y 14 claves foráneas</strong>, cinco de ellas en RESERVA. El modelo cubre la totalidad de los 31 casos de uso del apartado 2.</p>

<figure class="er wide apaisado">
  ${svgIn('er_chen')}
  <figcaption><b>Figura 3.1.</b> Modelo Entidad/Relación en notación Chen, en página apaisada para que se lean las claves de cada entidad. En el rectángulo de cada entidad aparece su nombre, la clave primaria <u>subrayada</u> y las claves foráneas <i>en cursiva</i>; el óvalo de debajo es un atributo característico y el resto de atributos están en la tabla del apartado 3.3. RESERVA, en el centro, es el núcleo del modelo: concentra las cinco claves foráneas que la conectan con el cliente, el vehículo, el aparcamiento, la plaza y el método de pago. La relación con TARIFA va en trazo discontinuo porque no hay clave foránea física: el precio se calcula al crear la reserva y se congela en sus campos de importe.</figcaption>
</figure>

<div class="legend">
  <span><i style="background:#1a4e89"></i> Rectángulo — entidad</span>
  <span><i style="background:#b9770e"></i> Rombo — relación</span>
  <span><i style="background:#5d6d7e"></i> Óvalo — atributo</span>
  <span><i style="background:#b03a2e"></i> <u>Subrayado</u> — clave primaria</span>
  <span><i style="background:#6c3483"></i> <i>Cursiva</i> — clave foránea</span>
  <span><i style="background:#8e9aaf"></i> Trazo discontinuo — relación sin clave foránea</span>
</div>

<h2 id="s3.2">3.2 El equipamiento instalado en el modelo</h2>
<p>El control de acceso del enunciado no es solo software: detrás de cada lectura de matrícula hay una cámara concreta, instalada en una vía concreta. Si una matrícula se lee mal, la primera pregunta no es «¿por qué falló el sistema?», sino «<strong>¿qué cámara lo leyó?</strong>».</p>
<p>Por eso modelamos el equipamiento instalado con una entidad, <code>DISPOSITIVO</code>, que guarda lo mínimo imprescindible para responder a esa pregunta: qué equipo es, dónde está y en qué estado está.</p>
<figure class="us">
  ${svgIn('er_dispositivo')}
  <figcaption><b>Figura 3.2.</b> El equipamiento y de dónde sale cada lectura. Un <code>DISPOSITIVO</code> pertenece a un <code>PARKING</code> y es el que <em>realiza la lectura</em> que queda registrada en <code>REGISTRO_ACCESO</code>. La matrícula, además, se guarda dos veces: la del vehículo (<code>VEHICULO</code>) y la tal como la leyó el equipo, para poder compararlas.</figcaption>
</figure>
<table class="data compacta fluida">
  <thead><tr><th style="width:62mm">Necesidad real del negocio</th><th>Cómo la resuelve el modelo</th></tr></thead>
  <tbody>
    <tr><td>Saber qué equipo está instalado en cada vía y en qué estado</td><td>Una fila de <code>DISPOSITIVO</code> por equipo, con <code>id_parking</code>, <code>ubicacion</code> y <code>estado</code>. El estado <code>averiado</code> es lo que obliga a la vía a trabajar en modo manual.</td></tr>
    <tr><td>Saber qué cámara hizo cada lectura</td><td><code>REGISTRO_ACCESO.id_dispositivo</code>. Sin esta clave foránea, una matrícula mal leída no se puede depurar.</td></tr>
    <tr><td>Saber quién es el fabricante de cada equipo cuando se rompe</td><td><code>marca</code>, <code>modelo</code> y <code>num_serie</code>, con el número de serie único.</td></tr>
    <tr><td>Que el inventario no se pueda falsear</td><td>El número de serie es único en toda la tabla: el mismo equipo no puede aparecer en dos aparcamientos.</td></tr>
  </tbody>
</table>
<div class="note info">
  <b>Por qué una sola entidad y no más.</b> En una primera versión modelamos también las incidencias y el plan de mantenimiento de cada equipo. Las quitamos: es información que vive en el sistema de la empresa de mantenimiento, no en la base de datos de las reservas, y meterla aquí añadiría tablas que la aplicación no usa. La entidad <code>DISPOSITIVO</code> se queda porque sí la usa: cada registro de acceso apunta al equipo que hizo la lectura.
</div>

<h2 id="s3.3">3.3 Entidades y atributos</h2>
<p>Las diez entidades se agrupan en tres bloques funcionales:</p>
<ul>
  <li><strong>Identificación y cuenta</strong>: CLIENTE, VEHICULO, METODO_PAGO.</li>
  <li><strong>Infraestructura del servicio</strong>: PARKING, PLAZA, TARIFA.</li>
  <li><strong>Operación</strong>: RESERVA, PAGO, REGISTRO_ACCESO, DISPOSITIVO.</li>
</ul>
<table class="data compact">
  <thead><tr><th>Entidad</th><th class="num">Atr.</th><th>Finalidad y atributos clave</th></tr></thead>
  <tbody>
    ${ER.entities.map((e) => `<tr><td><strong>${e.name}</strong></td><td class="num">${e.attrs.length}</td><td>${DESC[e.name]}<br/><span style="color:#5d6d7e;font-size:8.5pt">${DESTACADOS[e.name]}</span></td></tr>`).join('\n    ')}
  </tbody>
</table>

<h2 id="s3.4">3.4 Relaciones y cardinalidades</h2>
<p>La tabla siguiente recoge las quince relaciones con su cardinalidad (notación mínima:máxima de Chen), la clave foránea que la materializa y su explicación funcional.</p>
<table class="data compact">
  <thead><tr><th>Relación</th><th>Card.</th><th>Clave foránea</th><th>Explicación</th></tr></thead>
  <tbody>
    ${REL.map(([a, b, v, c1, c2, fk, exp]) => `<tr><td><strong>${a}</strong> ${v} <strong>${b}</strong></td><td class="num">${c1} : ${c2}</td><td>${fk === '— (lógica)' ? `<span style="color:#7f8c8d">${fk}</span>` : `<code>${fk}</code>`}</td><td>${exp}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<div class="note">
  <b>Cardinalidades que merecen atención.</b> La relación <code>PLAZA &mdash; RESERVA</code> es 1:N porque una misma plaza puede reservarse sucesivamente por clientes distintos, pero el modelo restringe que solo haya una reserva <em>activa</em> por plaza y franja horaria. La relación <code>RESERVA &mdash; METODO_PAGO</code> es N:1 con cardinalidad 0..1 en el lado de la reserva, porque se permite crear una reserva sin método asociado mientras se completa el pago.
</div>

<div class="note info">
  <b>Integridad y concurrencia.</b> Todas las claves foráneas se definen con <code>ON DELETE RESTRICT</code> y <code>ON UPDATE CASCADE</code>: ninguna tabla dependiente puede perder registros silenciosamente, que es la forma que cobra la regla de no eliminar reservas —y, por el mismo motivo, la de no borrar hardware ya retirado. La confirmación de una reserva se ejecuta en una transacción con <code>SELECT … FOR UPDATE</code> sobre la fila de la plaza, de modo que dos clientes no puedan reservar la misma plaza para la misma franja a la vez. <code>REGISTRO_ACCESO</code> es de solo inserción para conservar la evidencia de auditoría.
</div>`);

export default B;
