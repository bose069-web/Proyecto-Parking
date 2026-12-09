// Capitulo 4 del documento: plan de equipamiento (hardware).
//
// Alcance acotado a lo que realmente puede defenderse en un proyecto de ASIX:
// el servidor, los elementos de red, los equipos de los puestos de oficina y
// los dispositivos de control de acceso que menciona el enunciado (lector de
// matriculas, barrera y terminal de pago). No se inventan medidas de
// consumo, precios cerrados ni contratos de mantenimiento: lo que no se puede
// justificar con un dato, no se escribe.
const svgIn = (name) => `<img src="assets/${name}.svg" alt="Diagrama ${name}">`;

const B = [];

// ---------------------------------------------------------------------------
// 4.1 Criterios y dimensionado
// ---------------------------------------------------------------------------
const CRITERIOS = [
  ['C1', 'Que cubra la carga prevista', 'La aplicación debe atender 700 reservas y 2.400 accesos en el día punta sin degradarse.'],
  ['C2', 'Que siga funcionando si una pieza falla', 'El enunciado pide RAID y alta disponibilidad: nada de un único punto de fallo en el servidor.'],
  ['C3', 'Que se pueda mantener con piezas comunes', 'Repuestos disponibles y componentes estándar, para no depender de un único proveedor.'],
  ['C4', 'Que sea razonable de pagar', 'Costetotal de propiedad a cuatro años: compra, mantenimiento y consumo.'],
];

const CARGA = [
  ['Plazas gestionadas', '680', '210 + 150 + 320 en los tres aparcamientos municipales'],
  ['Usuarios previstos', '1.200', 'Estimación sobre el área de influencia de los aparcamientos'],
  ['Reservas en el día punta', '700', 'Un 12 % de los usuarios reserva el mismo día'],
  ['Accesos al día', '2.400', 'Entrada y salida de los vehículos en las franjas de mayor actividad'],
  ['Espacio de base de datos a 4 años', '18 GB', 'Clientes, vehículos, reservas, pagos, accesos y dispositivos'],
  ['Espacio para las copias', '2 TB', 'Una copia diaria durante un mes y una semanal durante un año'],
];

// ---------------------------------------------------------------------------
// 4.2 Servidor
// ---------------------------------------------------------------------------
const SERVIDORES = [
  ['PC de oficina con el RAID por software', 'i5 de consumo · 16 GB · SSD', 'RAID 1 por software', '1', 'Sin garantía de servidor ni RAID por hardware. Una caída del sistema deja el volumen en un estado que hay que reconstruir a mano.', 'Descartado'],
  ['Servidor en torre', '6 núcleos · 32 GB ECC', 'RAID 5 por hardware (3 discos)', '1', 'Entra en un armario, pero ocupa la mitad del hueco del rack y complica el mantenimiento y el cableado.', 'Descartado'],
  ['<strong>Servidor rack 2U con RAID por hardware</strong>', '6 núcleos · <strong>64 GB ECC</strong>', '<strong>RAID 6</strong> por hardware (4 discos)', '<strong>2</strong>', 'Entra en el rack, tolera dos discos caídos, se administra en remoto y deja ranuras libres para ampliar.', '<strong>Elegido</strong>'],
];

const RAID = [
  ['RAID 0', '0', 'Ninguno', '100 %', 'Un solo fallo pierde todo. El enunciado pide RAID, no concatenación.'],
  ['RAID 1', '1', 'Ninguno', '50 %', 'Se queda en 2 TB útiles de los 8 TB de disco.'],
  ['RAID 5', '1', '1', '75 %', 'Durante la reconstrucción, que puede tardar horas, el volumen queda sin ninguna copia.'],
  ['<strong>RAID 6</strong>', '<strong>2</strong>', '<strong>2</strong>', '50 %', '<strong>Elegido:</strong> con 680 plazas en juego, un segundo fallo durante una reconstrucción no es aceptable.'],
];

const CPD_HW = [
  ['Servidor de aplicación y base de datos', '1', '2U rack', 'RAID 6 por hardware · 64 GB ECC · 2 fuentes de alimentación · 2 tarjetas de red agregadas (802.3ad) · administración remota'],
  ['NAS de copias de seguridad', '1', '4U rack', 'RAID 6 ·Bahía para 4 discos · destino de la copia diaria y semanal'],
  ['Switch de red del centro de datos', '1', '1U rack', '48 puertos GigabitEthernet + 4 puertos 10 Gbps · trunk y LACP'],
  ['Cortafuegos perimetral', '1', '1U rack', '2 salidas a Internet con failover · VPN · NAT · filtrado por VLAN'],
  ['SAI (UPS)', '1', 'rack', 'Apagado ordenado del servidor ante corte de corriente'],
  ['Patch panels y cableado CAT6A', '1 lote', '—', '2 paneles de 24 puertos, etiquetados con su VLAN'],
];

// ---------------------------------------------------------------------------
// 4.3 Elementos de red
// ---------------------------------------------------------------------------
const RED = [
  ['Switch de red', '1 en el centro de datos + 1 en cada aparcamiento', 'Gestionado, con soporte de VLAN (802.1Q), LACP y monitorización por SNMP. Se elige uno por aparcamiento para que una avería no deje fuera más de un recinto.'],
  ['Cortafuegos perimetral', '1', 'Separa Internet de la red interna, hace la traducción de direcciones y el filtrado. Con doble WAN para que la pérdida del proveedor no tumbe el sistema.'],
  ['Punto de acceso Wi-Fi', '2 (oficina)', 'Banda dual, alimentado por el switch mediante PoE.'],
  ['Centralita IP', '1 (oficina)', 'Los teléfonos IP se registran contra ella en la VLAN de voz.'],
];

const VLAN = [
  ['10', 'Gestión', 'Servidor, NAS, cortafuegos, switches', '10.10.10.0/24', 'Red restringida: desde aquí se administra el resto.'],
  ['20', 'Usuarios de oficina', 'Puestos de trabajo e impresora', '10.10.20.0/24', 'Acceso a la aplicación, sin acceso directo a la base de datos.'],
  ['30', 'Control de acceso', 'Lectores de matrícula, controladores, barreras, terminales', '10.10.30.0/24', 'Aislada: un lector comprometido no alcanza el servidor de datos.'],
  ['40', 'Voz', 'Teléfonos IP', '10.10.40.0/24', 'La voz va separada de los datos.'],
  ['50', 'Invitados', 'Wi-Fi de la oficina', '10.10.50.0/24', 'Solo salida a Internet.'],
  ['60', 'Copias de seguridad', 'NAS y servidor', '10.10.60.0/24', 'Red propia para que la copia no compita con el tráfico de la aplicación.'],
  ['70', 'Monitorización', 'Agente de monitorización (SNMP)', '10.10.70.0/24', 'Solo se acepta tráfico de consulta.'],
];

// ---------------------------------------------------------------------------
// 4.4 Equipos de oficina
// ---------------------------------------------------------------------------
const OFICINA = [
  ['Puesto de trabajo', '3', 'i5 · 16 GB de RAM · SSD 512 GB', 'Es el equipo con el que se gestionan las reservas y se consulta el inventario de dispositivos.'],
  ['Monitor', '3', '24" Full HD', 'Con la aplicación de gestión y los informes de ocupación hace falta un tamaño cómodo.'],
  ['Teléfono IP', '5', 'Alimentado por el switch (PoE)', 'La centralita y el teléfono se configuran por web.'],
  ['Impresora multifunción', '1', 'Impresión y escaneo en red', 'Para los recibos de reserva y los partes de incidencias.'],
  ['Silla de trabajo', '3', 'Regulable en altura', 'El trabajo de atención al público es de pie y sentado en turnos largos.'],
];

// ---------------------------------------------------------------------------
// 4.5 Dispositivos de acceso
// ---------------------------------------------------------------------------
const DISPOSITIVOS = [
  ['Lector óptico de matrícula', '1 por vía', 'Cámara con lectura de matrículas, iluminación nocturna e IP66. Sobre una columna, para poder leer la placa a la altura del parabrisas.'],
  ['Controlador de la vía', '1 por aparcamiento', 'Equipo que recibe la matrícula, pregunta al servidor si la reserva es válida y da la orden de abrir la barrera.'],
  ['Barrera', '1 por vía', 'Brazo con motor. Debe poder abrirse a mano si hay un corte de red o de corriente.'],
  ['Terminal de pago', '1 por aparcamiento', 'Para pagar el exceso o comprar plaza sin pasar por la web, y como punto de cobro cuando el acceso deniega.'],
  ['Espiral inductiva', '2 por vía', 'Una detecta el vehículo y dispara la captura; la otra confirma que sigue en la vía.'],
];

// ---------------------------------------------------------------------------
// 4.6 Mantenimiento y monitorización
// ---------------------------------------------------------------------------
const MANTENIMIENTO = [
  ['Monitorización', 'Continua', 'Agente en el servidor y SNMP en el switch: uso de CPU y memoria, estado del RAID, temperatura, espacio en disco y disponibilidad de los lectores.', 'Zabbix, gratuito'],
  ['Copia de seguridad', 'Diaria y semanal', 'Copia incremental diaria y completa semanal al NAS, con aviso si no se ha ejecutado.', 'Tarea programada (cron)'],
  ['Revisión de los lectores', 'Trimestral', 'Limpieza del cristal, ajuste del ángulo de lectura y comprobación de la tasa de lecturas correctas.', 'Personal del parking'],
  ['Prueba de restauración', 'Semestral', 'Restaurar una copia en un servidor aparte: una copia que no se ha restaurado nunca no es una copia.', 'Administrador'],
  ['Prueba del SAI', 'Anual', 'Comprobar que avisa y que apaga el servidor de forma ordenada.', 'Servicio técnico'],
];

B.push(`
<h1 class="section" id="s4">4. Equipamiento del proyecto</h1>

<p>Una aplicación web no se sostiene sola: hace falta un servidor que la aloje, una red que la conecte y, en este caso, unos dispositivos que abran la barrera del aparcamiento. Este capítulo define <strong>qué equipamiento se necesita y por qué se elige este y no otro</strong>. El alcance es el que el enunciado exige y el que un equipo de ASIX puede defender: servidores, elementos de red, equipos de usuario y los dispositivos de control de acceso.</p>

<p>Lo que aquí <strong>no</strong> se hace es inventar datos. Los precios concretos, los consumos eléctricos y los acuerdos de mantenimiento se piden a los proveedores cuando se cierre la compra, y por eso no se dan como cifras cerradas: se indica el equipamiento y el criterio con el que se compararán las ofertas.</p>

<h2 id="s4.1">4.1 Criterios de selección y dimensionado</h2>
<p>La elección no se hace por catálogo. Los cuatro criterios se aplican en el mismo orden a todos los equipos, y el criterio que más pesa es que el sistema siga funcionando si una pieza falla.</p>
<table class="data compacta fluida">
  <thead><tr><th class="num" style="width:10mm">#</th><th style="width:62mm">Criterio</th><th>Qué significa aquí</th></tr></thead>
  <tbody>
    ${CRITERIOS.map(([c, n, m]) => `<tr><td class="num">${c}</td><td><strong>${n}</strong></td><td>${m}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<p>El dimensionado sale de una estimación de carga sencilla, que es lo que permite saber qué servidor hace falta antes de pedir precios:</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:70mm">Magnitud</th><th style="width:34mm">Valor estimado</th><th>De dónde sale</th></tr></thead>
  <tbody>
    ${CARGA.map(([n, v, o]) => `<tr><td><strong>${n}</strong></td><td class="num">${v}</td><td>${o}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<div class="note info">
  <b>Conclusión del dimensionado.</b> Con 18 GB de base de datos y 700 reservas diarias, el <em>disco</em> no es el cuello de botella, porque el tamaño de la base de datos no depende del número de usuarios; lo que manda es la memoria. Un servidor de 64 GB con RAID 6 cubre el caso con holgura y, si en dos años el número de reservas se multiplica, se amplía con discos sin cambiar de máquina.
</div>

<h2 id="s4.2">4.2 El servidor</h2>
<p>El servidor es la única pieza de la que depende toda la aplicación. Se han evaluado tres alternativas y se ha descartado también la más barata, porque el enunciado pide RAID y el RAID por software deja la base de datos en mal estado si el servidor se cae.</p>
<table class="data fluida">
  <thead><tr><th style="width:36mm">Alternativa</th><th style="width:28mm">CPU y memoria</th><th style="width:32mm">Almacenamiento</th><th class="num" style="width:12mm">Fuentes</th><th>Valoración</th><th style="width:20mm">Veredicto</th></tr></thead>
  <tbody>
    ${SERVIDORES.map(([n, c, a, f, v, ok]) => `<tr><td><strong>${n}</strong></td><td>${c}</td><td>${a}</td><td class="num">${f}</td><td>${v}</td><td>${ok.startsWith('<') ? `<strong style="color:#1E8449">${ok.replace(/<\/?strong>/g, '')}</strong>` : `<span style="color:#943126">${ok}</span>`}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<p>El nivel de RAID se elige con el mismo criterio, y es la decisión más discutida del capítulo:</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:22mm">Nivel</th><th class="num" style="width:20mm">Discos que tolera</th><th class="num" style="width:20mm">Discos que pierde</th><th class="num" style="width:18mm">Útil</th><th>Por qué en este proyecto</th></tr></thead>
  <tbody>
    ${RAID.map(([n, t, p, u, m]) => `<tr><td><strong>${n}</strong></td><td class="num">${t}</td><td class="num">${p}</td><td class="num">${u}</td><td>${m}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<p>Con RAID 6 sobre cuatro discos de 2 TB quedan 4 TB útiles, de los 8 TB instalados. Se acepta perder la mitad del espacio a cambio de que un fallo de disco no sea una incidencia grave.</p>

<table class="data compacta fluida">
  <thead><tr><th style="width:58mm">Equipo del centro de datos</th><th class="num" style="width:12mm">Uds.</th><th style="width:18mm">Formato</th><th>Lo que tiene que cumplir</th></tr></thead>
  <tbody>
    ${CPD_HW.map(([n, u, f, p]) => `<tr><td><strong>${n}</strong></td><td class="num">${u}</td><td>${f}</td><td>${p}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<figure class="hw">
  ${svgIn('infra_rack')}
  <figcaption><b>Figura 4.1.</b> Conexionado del rack del centro de datos, de arriba abajo: cableado, red, servidor, NAS, cortafuegos y SAI. Es el único punto donde converge todo el cableado de la instalación y, por eso, el lugar desde el que se vigila el sistema y desde el que se recupera.</figcaption>
</figure>

<h2 id="s4.3">4.3 Elementos de red</h2>
<p>La red se plantea como una estrella: todo el tráfico de las sedes pasa por el switch del centro de datos. Un switch por recinto limita el radio de impacto de una avería, que es un criterio sencillo y barato de cumplir.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:38mm">Elemento</th><th style="width:44mm">Dónde</th><th>Por qué y con qué criterio se elige</th></tr></thead>
  <tbody>
    ${RED.map(([n, d, p]) => `<tr><td><strong>${n}</strong></td><td>${d}</td><td>${p}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<p>La red se separa en VLAN según el uso. No es una medida estética: si un lector de matrícula de un aparcamiento queda comprometido, al estar en otra VLAN <strong>no tiene ruta hacia el servidor de la base de datos</strong>.</p>
<table class="data compacta fluida">
  <thead><tr><th class="num" style="width:12mm">VLAN</th><th style="width:32mm">Uso</th><th style="width:64mm">Qué hay conectado</th><th style="width:26mm">Rango</th><th>Regla aplicada</th></tr></thead>
  <tbody>
    ${VLAN.map(([n, u, d, r, g]) => `<tr><td class="num">${n}</td><td><strong>${u}</strong></td><td>${d}</td><td><code>${r}</code></td><td>${g}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<figure class="hw">
  ${svgIn('infra_red')}
  <figcaption><b>Figura 4.2.</b> Topología de la instalación: salida a Internet con doble conexión, cortafuegos perimetral, el centro de datos y las sedes de trabajo —los tres aparcamientos y la oficina de gestión—. Los enlaces de la red de control de acceso llevan etiquetada su VLAN.</figcaption>
</figure>

<h2 id="s4.4">4.4 Equipos de los puestos de oficina</h2>
<p>La oficina de gestión es donde se usan las dos interfaces de la aplicación. El dimensionado es modesto porque el trabajo es ofimático con consultas a la base de datos, no diseño ni vídeo.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:44mm">Equipo</th><th class="num" style="width:13mm">Uds.</th><th style="width:52mm">Configuración</th><th>Justificación</th></tr></thead>
  <tbody>
    ${OFICINA.map(([n, q, c, j]) => `<tr><td><strong>${n}</strong></td><td class="num">${q}</td><td>${c}</td><td>${j}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<div class="note info">
  <b>Por qué no clientes ligeros.</b> Un cliente ligero abarataría la compra inicial, pero obligaría a centralizar la aplicación en el servidor y a que toda la carga de los tres puestos pasara por la red. Con tres puestos, la opción más sencilla de mantener es un equipo completo por persona.
</div>

<h2 id="s4.5">4.5 Dispositivos de control de acceso</h2>
<p>El enunciado pide que el acceso se gestione leyendo la matrícula y abriendo la barrera automáticamente. Eso obliga a un equipamiento mínimo por vía, y son los equipos que se piden presupuesto.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:44mm">Elemento</th><th style="width:26mm">Cuántos</th><th>Qué hace y qué se le exige</th></tr></thead>
  <tbody>
    ${DISPOSITIVOS.map(([n, q, p]) => `<tr><td><strong>${n}</strong></td><td>${q}</td><td>${p}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<figure class="hw">
  ${svgIn('infra_via')}
  <figcaption><b>Figura 4.3.</b> Cadena de una vía de acceso: la espiral detecta el vehículo, la cámara lee la matrícula, el controlador pregunta al servidor si la reserva es válida y, si lo es, ejecuta la orden de abrir la barrera. La vía no decide por su cuenta; si pierde la red, la aplicación avisa y la vía queda en modo manual.</figcaption>
</figure>
<div class="note">
  <b>La información mínima que hay que guardar de cada equipo.</b> Marca, modelo y <strong>número de serie</strong>. Con eso, si un lector empieza a leer mal una matrícula, se sabe qué equipo es y se puede pedir su revisión. Esa información es la entidad <code>DISPOSITIVO</code> del modelo de datos del apartado 3.2.
</div>

<h2 id="s4.6">4.6 Monitorización y mantenimiento</h2>
<p>Un servidor sin vigilancia es un servidor que se cae sin avisar. El plan de mantenimiento es corto a propósito: se limita a lo que se puede sostener con el personal del que se dispone.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:36mm">Tarea</th><th style="width:24mm">Periodicidad</th><th>Qué se hace</th><th style="width:30mm">Con qué herramienta</th></tr></thead>
  <tbody>
    ${MANTENIMIENTO.map(([n, p, d, h]) => `<tr><td><strong>${n}</strong></td><td>${p}</td><td>${d}</td><td>${h}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<div class="note">
  <b>Qué se pedirá a los proveedores.</b> El coste final del equipamiento no se puede fijar sin mercado: en el Sprint 2 se pedirán presupuestos a tres proveedores el servidor, los switches, el cortafuegos y los lectores, y la comparación se hará con los cuatro criterios del apartado 4.1. Lo que sí queda fijado en este documento son las características técnicas mínimas, que es lo que permite comparar ofertas de forma objetiva.
</div>`);

export default B;
