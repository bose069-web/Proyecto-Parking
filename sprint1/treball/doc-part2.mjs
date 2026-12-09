const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const svgIn = (name) => `<img src="assets/${name}.svg" alt="Diagrama ${name}">`;

const B = [];

// ============ 1. INTRODUCCIÓN ============
B.push(`
<h1 class="section" id="s1">1. Introducción y alcance</h1>

<h2 id="s1.1">1.1 Contexto del proyecto</h2>
<p>Tarraco Parkings es la empresa encargada de la gestión de los aparcamientos municipales de la ciudad de Tarragona. El proyecto consiste en el desarrollo de una aplicación web que permita a la ciudadanía reservar una plaza de parking en línea, controlando su ocupación, validando el acceso al recinto mediante lectores ópticos de matrícula y gestionando el pago.</p>
<p>La aplicación consta de tres frentes de interacción que convergen en una entidad central, la <strong>reserva</strong>: la parte de usuarios finales, la parte de gestión y el control de acceso al parking. En torno a esta entidad giran el cálculo del precio, el pago, la generación del PDF de la reserva, la entrada y salida por matrícula y la liquidación de posibles excesos de tiempo.</p>

<h2 id="s1.2">1.2 Alcance del Sprint 1</h2>
<p>Este sprint <strong>no implementa el sistema</strong>: establece la base conceptual y el plan de trabajo. Se entregan cuatro cosas:</p>
<ol>
  <li><strong>Un documento</strong> que describe qué vamos a hacer: el esquema funcional de la aplicación y el modelo de datos.</li>
  <li><strong>El equipamiento</strong> que sostiene la solución: servidor, elementos de red, dispositivos de acceso y equipos de oficina, con su cableado y su plan de mantenimiento.</li>
  <li><strong>El plan</strong> del proyecto: tareas, prioridades, reparto de roles e hitos.</li>
  <li><strong>Una presentación</strong> para la exposición oral, que explica el proceso seguido.</li>
</ol>

<h2 id="s1.3">1.3 Decisiones de diseño que condicionan el modelo</h2>
<p>Del enunciado se derivan <strong>seis decisiones</strong> que condicionan el resto del proyecto. Las dejamos documentadas porque son las que justifican la estructura del modelo.</p>
<table class="data compact">
  <thead><tr><th class="num">#</th><th>Decisión</th><th>Justificación y efecto en el modelo</th></tr></thead>
  <tbody>
    <tr>
      <td class="num">1</td>
      <td><strong>Política de entrada: solo con reserva activa</strong></td>
      <td>Se adopta la opción A: únicamente acceden vehículos con reserva previa activa y vigente. Es la opción coherente con la naturaleza de un sistema de reservas y evita la sobreocupación. Un vehículo sin reserva se registra como incidencia y el paso se autoriza solo de forma manual por un administrador.</td>
    </tr>
    <tr>
      <td class="num">2</td>
      <td><strong>Entidad <code>TARIFA</code> separada</strong></td>
      <td>El precio se modela con una entidad propia y con vigencia temporal, en lugar de incrustar <code>precio_hora</code> y <code>porcentaje_gestion</code> en <code>PARKING</code>. Así se puede historizar el precio y aplicar tarifas por tipo de plaza sin tocar la estructura.</td>
    </tr>
    <tr>
      <td class="num">3</td>
      <td><strong>Plaza asignada a la reserva</strong></td>
      <td>La reserva ocupa siempre una plaza concreta (<code>id_plaza</code> es obligatoria), lo que permite garantizar el sitio reservado y detectar ocupaciones indebidas.</td>
    </tr>
    <tr>
      <td class="num">4</td>
      <td><strong>No se eliminan reservas</strong></td>
      <td>Según el enunciado, las reservas nunca se borran: como máximo se marcan como <code>cancelada</code>. La regla se refleja en las claves foráneas con <code>ON DELETE RESTRICT</code>.</td>
    </tr>
    <tr>
      <td class="num">5</td>
      <td><strong>Datos de pago tokenizados</strong></td>
      <td>No se almacenan datos de tarjeta. El campo <code>token</code> de <code>METODO_PAGO</code> solo contiene la referencia opaca que devuelve la pasarela de pago.</td>
    </tr>
    <tr>
      <td class="num">6</td>
      <td><strong>El equipamiento instalado se modela</strong></td>
      <td>Los lectores de matrícula y controladores de cada vía se modelan como la entidad <code>DISPOSITIVO</code>. Sin ella no se puede auditar una lectura: si una matrícula se lee mal, hay que poder saber qué cámara la leyó.</td>
    </tr>
  </tbody>
</table>

<h2 id="s1.4">1.4 El proyecto y las asignaturas del curso</h2>
<p>El proyecto se ha construido para que <strong>implique varias asignaturas del curso</strong>, y no solo esta. Cada una aporta una parte que ninguna otra puede dar, y todas convergen en el mismo sistema. La tabla siguiente relaciona cada asignatura con lo que aporta; el detalle de en qué tareas concretas se trabaja está en el apartado 5.7.</p>
<table class="data compact">
  <thead><tr><th style="width:62mm">Asignatura</th><th style="width:74mm">Qué aporta al proyecto</th><th>Dónde se trabaja</th></tr></thead>
  <tbody>
    <tr>
      <td><strong>ASIX1 0371 · Fonaments de Maquinari</strong><br/><span style="color:#5d6d7e;font-size:8.5pt">la parte de equipamiento del proyecto</span></td>
      <td>Selección del equipamiento con criterios técnicos: el servidor y su RAID, los elementos de red, los dispositivos de control de acceso y los equipos de los puestos de oficina, con su cableado y su mantenimiento.</td>
      <td>Capítulo 4 completo y tareas 2.1 a 2.7 en el Gantt.</td>
    </tr>
    <tr>
      <td><strong>ASIX2 0374 · Administración de Sistemas Operativos</strong></td>
      <td>Servidor GNU/Linux, servicios (Apache, MariaDB, SSH), usuarios y permisos del sistema de ficheros, automatización de las copias de seguridad y monitorización del servidor.</td>
      <td>Tareas 2.2, 4.3 y 9 en el Gantt.</td>
    </tr>
    <tr>
      <td><strong>ASIX2 0375 · Servicios de Red e Internet</strong></td>
      <td>Topología en estrella, segmentación en VLAN, enrutamiento entre VLAN, cortafuegos perimetral, DNS y DHCP, cableado estructurado y monitorización de red con SNMP.</td>
      <td>Apartados 4.3 y 4.6, y tareas 2.3, 2.6 y 9.</td>
    </tr>
    <tr>
      <td><strong>ASIX2 0378 · Seguridad y Alta disponibilidad</strong></td>
      <td>Certificado SSL, cifrado de los datos sensibles, copias de seguridad incrementales y completas, RAID, redundancia de fuentes y de red, SAI y reglas de integridad referencial del modelo.</td>
      <td>Apartados 4.2 y 4.6, capítulo 3 y tarea 9.</td>
    </tr>
    <tr>
      <td><strong>ASIX2 0379 · Proyecto de ASIX en red</strong></td>
      <td>Coordinación de todo lo anterior: el modelo de datos, la aplicación web, la planificación y la integración de las partes.</td>
      <td>Todo el documento; es el eje que une las demás asignaturas.</td>
    </tr>
  </tbody>
</table>
<div class="note info">
  <b>Por qué el equipamiento ocupa un capítulo entero.</b> Porque en este sistema el software no se sostiene solo: el acceso al aparcamiento lo ejecuta un dispositivo físico, la validación depende de la red y la disponibilidad depende del RAID y de la alimentación del servidor. Diseñar la aplicación sin definir el equipamiento que la sostiene es diseñar la mitad del problema, y la asignatura de Fonaments de Maquinari cubre precisamente esa otra mitad.
</div>`);

// ============ 2. ESQUEMA FUNCIONAL ============
B.push(`
<h1 class="section" id="s2">2. Esquema funcional de la aplicación</h1>

<h2 id="s2.1">2.1 Partes de la aplicación y actores del sistema</h2>
<p>La aplicación se divide en tres áreas funcionales, cada una con sus actores y sus responsabilidades, más un actor externo que interviene en el cobro.</p>

<div class="actor-grid">
  <div class="actor-card">
    <h4>Cliente / Usuario registrado</h4>
    <p>Se registra, inicia sesión y gestiona su perfil. Puede añadir vehículos y métodos de pago, consultar la disponibilidad de los aparcamientos, reservar plazas, pagar, descargar el PDF de la reserva y consultar o cancelar sus propias reservas.</p>
  </div>
  <div class="actor-card admin">
    <h4>Administrador</h4>
    <p>Gestiona el catálogo de aparcamientos, plazas y tarifas. Visualiza y busca todas las reservas, puede modificarlas y cancelarlas, consulta los registros de acceso y las plazas ocupadas, genera informes básicos y administra las cuentas de otros administradores.</p>
  </div>
  <div class="actor-card access">
    <h4>Sistema de control de acceso</h4>
    <p>Compone el lector óptico de matrícula y el controlador de la barrera. Lee la matrícula, identifica el vehículo, valida que tenga una reserva activa, abre o bloquea la barrera y registra los movimientos de entrada y salida.</p>
  </div>
  <div class="actor-card pay">
    <h4>Pasarela de pago</h4>
    <p>Sistema externo que procesa los cobros. Recibe el pago de la reserva y el cobro adicional por exceso de tiempo, y devuelve la confirmación o el fracaso de la operación.</p>
  </div>
</div>

<p>Aparte de estos actores existe un <strong>visitante no registrado</strong>, que puede consultar la información pública de los aparcamientos pero no puede completar ninguna reserva sin crear una cuenta.</p>

<p>El <strong>personal de mantenimiento</strong> —el técnico que revisa cámaras, barreras y switches— no tiene una interfaz propia: gestiona su trabajo desde el área de administración, con los casos de uso <code>CU-30</code> y <code>CU-31</code> del inventario de hardware. Su efecto en el sistema es directo, porque un dispositivo en estado <code>averiado</code> obliga a poner la vía en modo manual y a dejar constancia de ello.</p>

<h2 id="s2.2">2.2 Esquema funcional del sistema</h2>
<p>La figura 2.1 resume la arquitectura funcional: qué actor actúa sobre qué área y qué casos de uso contiene cada una. El detalle de los casos de uso de cada área se desarrolla en las tres figuras siguientes.</p>

<figure class="us">
  ${svgIn('casos_us')}
  <figcaption><b>Figura 2.1.</b> Esquema funcional del sistema. Cada actor se relaciona con el área que gobierna; las líneas discontinuas naranjas son las relaciones entre áreas que pasan por la pasarela de pago y por el control de salida.</figcaption>
</figure>`);

export default B;
