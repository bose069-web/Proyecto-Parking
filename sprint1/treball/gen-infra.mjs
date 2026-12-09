// Diagramas de la infraestructura de hardware del proyecto (capitulo 4 del
// documento):
//   infra_red  -> topologia fisica y logica (CPD, aparcamientos, oficina)
//   infra_via  -> detalle del equipamiento de una via de acceso por matricula
//   infra_rack -> conexionado del rack de 42 unidades del centro de datos
//
// Los tres se generan con los mismos helpers que el resto de diagramas
// (dotlib.mjs) para que el estilo sea identico.
import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, OUT_DIR, diagram, svgPath } from './paths.mjs';
import { Graphviz } from '@hpcc-js/wasm';
import { equipo, note, leyenda, zona } from './dotlib.mjs';

mkdirSync(DIAGRAMS_DIR, { recursive: true });
mkdirSync(OUT_DIR, { recursive: true });

const gv = await Graphviz.load();

const head = (nombre, { rankdir = 'TB', nodesep = 0.3, ranksep = 0.5, fontsize = 10, polilinea = true } = {}) => [
  `digraph ${nombre} {`,
  `  graph [rankdir=${rankdir}, nodesep=${nodesep}, ranksep=${ranksep}, fontname="DejaVu Sans", fontsize=${fontsize + 1}, bgcolor=transparent, splines=${polilinea ? 'polyline' : 'ortho'}, newrank=true, compound=true];`,
  `  node [shape=plaintext, fontname="DejaVu Sans", fontsize=${fontsize}, margin="0.10,0.06"];`,
  `  edge [fontname="DejaVu Sans", fontsize=${fontsize - 1}, color="#40566E", fontcolor="#40566E", arrowsize=0.7, penwidth=1.1];`,
].join('\n');

const salida = (nombre, dot) => {
  writeFileSync(diagram(nombre, 'dot'), dot);
  const svg = gv.dot(dot, 'svg');
  writeFileSync(svgPath(nombre), svg);
  const m = svg.match(/viewBox="[\d.]+ [\d.]+ ([\d.]+) ([\d.]+)"/);
  const fuentes = [...svg.matchAll(/font-size="([\d.]+)"/g)].map((x) => Number(x[1]));
  console.log(`${nombre}.svg: ${svg.length} bytes, viewBox ${m ? `${m[1]}x${m[2]}` : '?'} `
    + `(proporción ${m ? (Number(m[1]) / Number(m[2])).toFixed(2) : '?'}, `
    + `fuente mínima ${fuentes.length ? Math.min(...fuentes) : '?'} px)`);
};

// ===========================================================================
// 1. Topologia fisica y logica
// ===========================================================================
const COLOR = {
  wan: '#8E6C1F',
  nucleo: '#1A4E89',
  cpd: '#1A4E89',
  parking: '#117864',
  oficina: '#6C3483',
  fibra: '#A04000',
  legend: '#5D6D7E',
};

/**
 * Topologia fisica y logica, en las dos orientaciones.
 *
 * La version vertical es la del documento A4: cada sede es una columna, porque
 * en vertical el ancho es el recurso escaso. Es un solo grafo.
 *
 * La version apaisada es la de la diapositiva 16:9, donde el ancho sobra y
 * falta el alto. Tampoco cabe en un solo grafo: medido, con los cinco bloques
 * en fila salen 2207 x 743 y la letra se queda en 6,4 px. Se divide en DOS
 * grafos que van uno al lado del otro en la misma diapositiva, que es la
 * alternativaAccepted de dividir un diagrama denso:
 *
 *   infra_red_h -> perimetral + centro de datos + oficina   (3 columnas)
 *   infra_par_h -> los tres aparcamientos                     (3 columnas)
 *
 * @param {boolean} apaisado  version para la diapositiva
 * @param {'todo'|'nucleo'|'parkings'} solo  parte del grafo en la version apaisada
 */
function infra_red({ apaisado = false, solo = 'todo' } = {}) {
  const F = apaisado ? 16 : 10;      // fuente de los equipos
  const FT = apaisado ? 18 : 14;     // fuente del titulo del grafo
  const FS = apaisado ? 16 : 9;      // fuente de los subtitulos y de las aristas
  const nucleo = !apaisado || solo === 'todo' || solo === 'nucleo';
  const parcs = !apaisado || solo === 'todo' || solo === 'parkings';
  // En apaisado (rankdir=LR) el rango es una columna: rank=same apila los
  // equipos de cada sede. En vertical (TB) el rango es una fila y hace falta la
  // cadena invisible para que no crezcan hacia los lados.
  const columna = (ids) => (apaisado
    ? `    { rank=same; ${ids.join('; ')}; }`
    : null);

  const L = [head(solo === 'parkings' ? 'infra_par_h' : 'infra_red', apaisado
    ? { rankdir: 'LR', nodesep: 0.13, ranksep: 0.40, fontsize: FS }
    : { nodesep: 0.2, ranksep: 0.34, fontsize: 9 })];

  // La leyenda va en la cabecera del grafo y no como un nodo mas: si se
  // dibuja como nodo ensancha el diagrama, que ya va justo de ancho en A4.
  const titulo = solo === 'parkings'
    ? 'Los tres aparcamientos' : 'Topología física y lógica de la instalación';
  const sub = solo === 'parkings'
    ? '210 + 150 + 320 plazas · 2 + 1 + 3 vías · switch propio por sede'
    : '3 aparcamientos + oficina · 1 CPD · estrella jerárquica · VLAN separada por uso';
  const items = solo === 'parkings'
    ? [['#A04000', 'Fibra y enlaces de red'], ['#117864', 'Aparcamientos (control de acceso)'], ['#B9770E', 'Perimetral y energía']]
    : [['#A04000', 'Fibra y enlaces de red'], ['#117864', 'Aparcamientos (control de acceso)'],
      ['#1A4E89', 'Centro de datos'], ['#6C3483', 'Oficina'], ['#B9770E', 'Perimetral y energía']];
  L.push(`  labelloc="t"; label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6">
    <TR><TD ALIGN="LEFT"><FONT POINT-SIZE="${FT}" COLOR="#12365C"><B>${titulo}</B></FONT></TD><TD ALIGN="RIGHT"><FONT POINT-SIZE="${FS}" COLOR="#5D6D7E">${sub}</FONT></TD></TR>
    <TR><TD COLSPAN="2">${leyenda(items, { font: apaisado ? FS : FS - 2 })}</TD></TR></TABLE>>;`);

  // --- WAN y perimetral
  if (nucleo) {
    L.push(`  internet [label=<${equipo('Internet / operador', 'Fibra 1 Gbps', { fill: '#FDF3E3', border: COLOR.wan, font: F })}>];`);
    L.push(`  fw [label=<${equipo('Firewall perimetral + router', 'VLAN · VPN · NAT · IDS', { fill: '#FDF3E3', border: COLOR.wan, font: F })}>];`);
    L.push('  { rank=same; internet; fw; }');
    L.push('  internet -> fw [label="doble WAN\\n(failover)", color="#8E6C1F"];');
  }

  // --- Centro de datos: una sola columna (cadena invisible de ordenacion en
  //     vertical; rank=same en apaisado).
  if (nucleo) {
    L.push('  subgraph cluster_cpd {');
    L.push('    ' + zona('CENTRO DE DATOS (CPD)', COLOR.cpd, { sub: 'Local de la empresa · rack 42U · doble circuito eléctrico', font: FS, subfont: FS }));
    L.push('    color="#7FA8D4"; fillcolor="#F5F9FF"; style="rounded"; penwidth=1.6; margin=10;');
    L.push(`    sw_core [label=<${equipo('Switch núcleo L3', '48 puertos GE + 4 SFP+', { fill: '#FFFFFF', border: COLOR.cpd, font: F })}>];`);
    L.push(`    srv [label=<${equipo('Servidor de aplicación y BD', 'RAID 6 · 2 fuentes · 64 GB', { fill: '#FFFFFF', border: COLOR.cpd, font: F })}>];`);
    L.push(`    nas [label=<${equipo('NAS de copias de seguridad', 'RAID 6 · 4 discos', { fill: '#FFFFFF', border: COLOR.cpd, font: F })}>];`);
    L.push(`    mon [label=<${equipo('Monitorización', 'Zabbix + SNMP', { fill: '#FFFFFF', border: COLOR.cpd, font: F })}>];`);
    L.push(`    ups [label=<${equipo('SAI (UPS)', 'Apagado ordenado', { fill: '#FFFFFF', border: COLOR.cpd, font: F })}>];`);
    L.push('    sw_core -> srv [label="bond 802.3ad", color="#A04000"];');
    L.push('    sw_core -> nas [label="VLAN 60", color="#A04000"];');
    L.push('    sw_core -> mon [label="VLAN 70", color="#A04000"];');
    L.push('    ups -> sw_core [label="230 V + batería", color="#8E6C1F", style=dashed];');
    L.push(columna(['sw_core', 'srv', 'nas', 'mon', 'ups']) ?? '    sw_core -> srv -> nas -> mon -> ups [style=invis];');
    L.push('  }');
  }

  // --- Aparcamientos. Cada sede se dibuja como una columna: si los equipos de
  //     las tres sedes se alinearan en horizontal, el grafo mediria el doble
  //     que una pagina A4 y el texto quedaria ilegible al imprimir.
  const parkings = [
    ['p1', 'Parking 1 · Plaza de la Merced', '210 plazas · 2 vías', 5],
    ['p2', 'Parking 2 · Rambla Nova', '150 plazas · 1 vía', 3],
    ['p3', 'Parking 3 · Estación Central', '320 plazas · 3 vías', 3],
  ];
  parkings.forEach(([k, titulo, sub, detalle]) => {
    if (!parcs) return;
    L.push(`  subgraph cluster_${k} {`);
    L.push('    ' + zona(titulo, COLOR.parking, { sub, font: FS, subfont: FS }));
    L.push('    color="#7FD1BC"; fillcolor="#F4FCFA"; style="rounded"; penwidth=1.6; margin=8;');
    L.push(`    sw_${k} [label=<${equipo('Switch gestionado', '8 puertos · PoE', { fill: '#FFFFFF', border: COLOR.parking, font: F })}>];`);
    L.push(`    cam_${k} [label=<${equipo(`Cámaras ANPR${detalle > 3 ? ' (2 uds)' : ''}`, '4 MP · PoE · IP66 · WDR', { fill: '#FFFFFF', border: COLOR.parking, font: F })}>];`);
    L.push(`    ctrl_${k} [label=<${equipo('Controlador de barreras', '2 salidas · relé', { fill: '#FFFFFF', border: COLOR.parking, font: F })}>];`);
    L.push(`    sw_${k} -> cam_${k} [label="PoE", color="#A04000"];`);
    L.push(`    cam_${k} -> ctrl_${k} [label="ONVIF", color="#A04000"];`);
    if (detalle > 3) {
      L.push(`    ttp_${k} [label=<${equipo('Terminal de pago', 'NFC + tarjeta', { fill: '#FFFFFF', border: COLOR.parking, font: F })}>];`);
      L.push(`    sen_${k} [label=<${equipo('Espirales inductivas', 'Presencia y galibo', { fill: '#FFFFFF', border: COLOR.parking, font: F })}>];`);
      L.push(`    ttp_${k} -> ctrl_${k} [label="RS-232", color="#A04000"];`);
      L.push(`    sen_${k} -> ctrl_${k} [label="1-Wire", color="#A04000"];`);
      // Cadena invisible: obliga a que los cinco equipos queden en columna.
      L.push(columna(['sw_' + k, 'sen_' + k, 'ttp_' + k, 'cam_' + k, 'ctrl_' + k])
        ?? `    sw_${k} -> sen_${k} -> ttp_${k} -> cam_${k} -> ctrl_${k} [style=invis];`);
    } else {
      L.push(columna(['sw_' + k, 'cam_' + k, 'ctrl_' + k])
        ?? `    sw_${k} -> cam_${k} -> ctrl_${k} [style=invis];`);
    }
    L.push('  }');
  });

  // --- Oficina (tambien en columna)
  if (nucleo) {
    L.push('  subgraph cluster_ofi {');
    L.push('    ' + zona('OFICINA DE GESTIÓN', COLOR.oficina, { sub: '3 puestos + AP + VoIP', font: FS, subfont: FS }));
    L.push('    color="#C3A0D6"; fillcolor="#FBF7FC"; style="rounded"; penwidth=1.6; margin=8;');
    L.push(`    sw_ofi [label=<${equipo('Switch de oficina', '24 puertos · 8 PoE', { fill: '#FFFFFF', border: COLOR.oficina, font: F })}>];`);
    L.push(`    pc [label=<${equipo('Puestos de trabajo', 'i5 · 16 GB · SSD', { fill: '#FFFFFF', border: COLOR.oficina, font: F })}>];`);
    L.push(`    ap [label=<${equipo('Punto de acceso Wi-Fi', 'Wi-Fi 6 · invitados', { fill: '#FFFFFF', border: COLOR.oficina, font: F })}>];`);
    L.push(`    tl [label=<${equipo('Centralita IP', '16 extensiones', { fill: '#FFFFFF', border: COLOR.oficina, font: F })}>];`);
    L.push('    sw_ofi -> pc [label="VLAN 20", color="#A04000"];');
    L.push('    sw_ofi -> ap [label="VLAN 30", color="#A04000"];');
    L.push('    sw_ofi -> tl [label="VLAN 40 voz", color="#A04000"];');
    L.push(columna(['sw_ofi', 'pc', 'ap', 'tl']) ?? '    sw_ofi -> pc -> ap -> tl [style=invis];');
    L.push('  }');
  }

  // --- Enlaces
  if (nucleo) {
    L.push('  fw -> sw_core [label="VLAN 10 gestión", color="#A04000", penwidth=1.4];');
    L.push('  sw_core -> sw_ofi [label="VLAN 20/40", color="#A04000", penwidth=1.4];');
    if (parcs) for (const [k] of parkings) L.push(`  sw_core -> sw_${k} [label="VLAN 30", color="#A04000", penwidth=1.4];`);
  } else {
    // En el grafo de los aparcamientos no esta el switch nucleo: el enlace se
    // dibuja como un nodo de entrada, que es lo que entra por la VLAN 30.
    L.push(`  entrada [label=<${equipo('VLAN 30 desde el switch núcleo', 'del centro de datos a cada sede', { fill: '#FDF3E3', border: COLOR.wan, font: F })}>];`);
    L.push('  { rank=same; entrada; }');
    for (const [k] of parkings) L.push(`  entrada -> sw_${k} [label="VLAN 30", color="#A04000", penwidth=1.4];`);
  }
  if (apaisado) {
    // Sin esto los clusters se reparten en escalones (uno detras de otro) y el
    // grafo sale casi cuadrado. En la diapositiva lo que interesa es que sean
    // una fila de columnas. Se encadenan con aristas invisibles; un rank=same
    // entre clusters NO sirve, porque cada cluster ya lleva su propio rank=same
    // para apilar sus equipos y las dos cosas son incompatibles.
    // Las cadenas invisibles de la version vertical no se emiten aqui: igual
    // que el rank=same, contradicen el reparto en columnas.
    if (parcs && nucleo) {
      L.push('  sw_p1 -> sw_p2 -> sw_p3 -> sw_ofi [style=invis, weight=30];');
    } else if (parcs) {
      L.push('  sw_p1 -> sw_p2 -> sw_p3 [style=invis, weight=30];');
    } else {
      L.push('  sw_core -> sw_ofi [style=invis, weight=30];');
    }
  } else {
    // Filas forzadas: dos sedes por fila en lugar de cuatro, para que el grafo
    // tenga forma de bloque y quepa legible en el ancho de una pagina A4.
    L.push('  sw_p1 -> sw_p3 [style=invis];');
    L.push('  ctrl_p2 -> sw_ofi [style=invis];');
  }

  L.push('}');
  return L.join('\n');
}

// ===========================================================================
// 2. Equipamiento de una via de acceso
// ===========================================================================
function infra_via() {
  // Vertical (TB) y no horizontal: en una pagina A4 vertical una cadena
  // horizontal de 12 cajas sale con la letra ilegible al imprimir.
  const L = [head('infra_via', { nodesep: 0.2, ranksep: 0.62, fontsize: 9 })];
  const C = '#117864';

  L.push(`  labelloc="t"; label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6"><TR><TD ALIGN="LEFT"><FONT POINT-SIZE="14" COLOR="#0E4B3B"><B>Equipamiento de una vía de acceso por matrícula</B></FONT></TD><TD ALIGN="RIGHT"><FONT POINT-SIZE="9" COLOR="#5D6D7E">Del vehículo a la orden de abrir la barrera</FONT></TD></TR></TABLE>>;`);

  L.push('  subgraph cluster_via {');
  L.push('    ' + zona('INSTALADO EN LA VÍA (campo)', C, { sub: 'alimentado por el switch del recinto' }));
  L.push('    color="#7FD1BC"; fillcolor="#F4FCFA"; style="rounded"; penwidth=1.6; margin=10;');
  L.push(`    esp [label=<${equipo('Espiral inductiva', 'Dispara la captura', { fill: '#FFFFFF', border: C })}>];`);
  L.push(`    cam [label=<${equipo('Cámara ANPR', '4 MP · IR nocturno', { fill: '#FFFFFF', border: C })}>];`);
  L.push(`    sen [label=<${equipo('Sensores auxiliares', 'Presencia del vehículo', { fill: '#FFFFFF', border: C })}>];`);
  L.push(`    ttp [label=<${equipo('Terminal de pago', 'NFC · ticket', { fill: '#FFFFFF', border: C })}>];`);
  L.push(`    ctrl [label=<${equipo('Controlador de vía', 'CPU industrial · Linux', { fill: '#E8F6F1', border: C })}>];`);
  L.push('    esp -> cam [label="dispara", color="#4A5D73"];');
  L.push('    cam -> ctrl [label="ONVIF", color="#A04000"];');
  L.push('    sen -> ctrl [label="1-Wire", color="#A04000"];');
  L.push('    ttp -> ctrl [label="RS-232", color="#A04000"];');
  L.push('    { rank=same; esp; sen; ttp; }');
  L.push('    cam -> esp [style=invis];');
  L.push('    cam -> sen [style=invis];');
  L.push('    cam -> ttp [style=invis];');
  L.push('  }');

  L.push('  subgraph cluster_sw {');
  L.push(    '    ' + zona('LÓGICA DE ACCESO (servidor de aplicación)', '#1A4E89'));
  L.push('    color="#7FA8D4"; fillcolor="#F5F9FF"; style="rounded"; penwidth=1.6; margin=10;');
  L.push(`    srv [label=<${equipo('Consulta la reserva', '3 condiciones encadenadas', { fill: '#FFFFFF', border: '#1A4E89' })}>];`);
  L.push(`    dec [label=<${equipo('Decision', 'reserva activa + franja', { fill: '#FEF9E7', border: '#B9770E' })}>];`);
  L.push(`    ok [label=<${equipo('Orden de abrir', 'orden firmada', { fill: '#D5F0DC', border: '#1E8449' })}>];`);
  L.push(`    ko [label=<${equipo('Denegar + incidencia', 'Motivo en REGISTRO_ACCESO', { fill: '#FADBD8', border: '#943126' })}>];`);
  L.push('    srv -> dec;');
  L.push('    dec -> ok;');
  L.push('    dec -> ko [color="#943126"];');
  L.push('    { rank=same; ok; ko; }');
  L.push('  }');

  L.push(`  bar [label=<${equipo('Motor + brazo de barrera', 'con apertura manual', { fill: '#FFFFFF', border: C })}>];`);
  L.push(`  salida [label=<${note('A la SALIDA el mismo circuito calcula el exceso y cobra con el método de pago de la reserva', { fill: '#FDEDEC', border: '#943126' })}>];`);
  L.push(`  manual [label=<${note('Modo sin red: el operador valida la matrícula y se deja constancia', { fill: '#FEF9E7', border: '#B9770E' })}>];`);

  L.push('  ctrl -> srv [label="HTTPS / MQTT\nTLS 1.3", color="#A04000", penwidth=1.4];');
  L.push('  ok -> bar [label="ejecuta", color="#1E8449", style=dashed, penwidth=1.4];');
  L.push('  ko -> manual [label="degradado", color="#B9770E", style=dashed];');
  L.push('  bar -> salida [color="#943126", penwidth=1.4];');
  L.push('}');
  return L.join('\n');
}

// ===========================================================================
// 3. Rack de 42 unidades del centro de datos
// ===========================================================================
function infra_rack() {
  const L = [head('infra_rack', { rankdir: 'TB', nodesep: 0.06, ranksep: 0.12, fontsize: 9, polilinea: false })];
  const C = '#1A4E89';

  L.push(`  labelloc="t"; label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6"><TR><TD ALIGN="LEFT"><FONT POINT-SIZE="14" COLOR="#12365C"><B>Rack de 42U del centro de datos</B></FONT></TD><TD ALIGN="RIGHT"><FONT POINT-SIZE="9" COLOR="#5D6D7E">equipamiento instalado de arriba abajo y conexionado</FONT></TD></TR></TABLE>>;`);

  // [altura, titulo, detalle, color]
  const filas = [
    ['42U', 'Panel de parcheo 24 puertos', 'canalización superior · un puerto, una VLAN', C],
    ['1U', 'Switch de red gestionado', '48 puertos GE + 4 SFP+ · trunk y LACP', C],
    ['1U', 'Switch de los aparcamientos', '16 puertos · 8 PoE · 3 VLAN', C],
    ['1U', 'Servidor de aplicación y base de datos', 'RAID 6 · 64 GB ECC · 2 fuentes', '#1E8449'],
    ['1U', '   + tarjeta de red redundante', 'dos enlaces agregados con 802.3ad', '#1E8449'],
    ['4U', 'NAS de copias de seguridad', 'RAID 6 · 4 discos · destino de las copias', C],
    ['2U', 'Consola KVM sobre IP', 'acceso remoto al servidor en fallo', '#5D6D7E'],
    ['1U', 'Patch panel de monitorización', 'agente Zabbix y consulta SNMP', C],
    ['1U', 'Regleta de PDU', 'una por circuito', '#8E6C1F'],
    ['4U', 'SAI (UPS)', 'apagado ordenado ante corte de corriente', '#8E6C1F'],
  ];

  filas.forEach(([alt, titulo, detalle, color], i) => {
    const id = `u${i}`;
    const estilo = titulo.startsWith('   ') ? { fill: '#F4FBF7', font: 9, bold: false } : { fill: '#FFFFFF', font: 10 };
    // WIDTH fijo en las dos celdas: sin el, cada fila sale de un ancho
    // distinto y el rack queda en escalera en lugar de en columna.
    L.push(`  ${id} [label=<<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3"><TR><TD ALIGN="LEFT" WIDTH="30"><FONT COLOR="#B9770E" POINT-SIZE="9"><B>${alt}</B></FONT></TD><TD WIDTH="300">${equipo(titulo, detalle, { fill: estilo.fill, border: color, font: estilo.font, bold: estilo.bold })}</TD></TR></TABLE>>];`);
    if (i > 0) L.push(`  u${i - 1} -> ${id} [style=invis];`);
  });

  L.push('}');
  return L.join('\n');
}

// El rack y la via de acceso solo aparecen en el documento A4, cuya caja para
// una figura es casi cuadrada (172 x 174 mm). Alli la version vertical es la
// buena y una apaisada seria peor: se ha medido y no se generan.
// La topologia si sale en la diapositiva, y ahi se usa partida en dos grafos
// apaisados, uno al lado del otro.
for (const [nombre, dot] of [
  ['infra_red', infra_red()],
  ['infra_red_h', infra_red({ apaisado: true, solo: 'nucleo' })],
  ['infra_par_h', infra_red({ apaisado: true, solo: 'parkings' })],
  ['infra_via', infra_via()],
  ['infra_rack', infra_rack()],
]) {
  salida(nombre, dot);
}
