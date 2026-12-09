import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, OUT_DIR, diagram, svgPath } from './paths.mjs';
import { Graphviz } from '@hpcc-js/wasm';
import { digraphHead, P } from './dotlib.mjs';

mkdirSync(DIAGRAMS_DIR, { recursive: true });
mkdirSync(OUT_DIR, { recursive: true });

const gv = await Graphviz.load();

const cell = (text, { fill, border }, { font = 9, color = '#1A2332' } = {}) => `<TABLE BORDER="1" CELLBORDER="1" CELLSPACING="0" CELLPADDING="${font >= 16 ? 10 : 6}" COLOR="${border}" BGCOLOR="${fill}">
  <TR><TD ALIGN="CENTER"><FONT COLOR="${color}" POINT-SIZE="${font}">${text}</FONT></TD></TR>
</TABLE>`;

/**
 * Dibuja un flujo.
 *
 * Los nodos y las aristas se declaran por separado a proposito: encadenarlos
 * automaticamente colocaba la etiqueta "si" en la arista que va a la rama
 * "NO". Aqui cada arista dice de donde sale, a donde llega y como se llama.
 *
 * @param {'TB'|'LR'} orientacion  TB para el documento en A4 vertical;
 *   LR para la presentacion 16:9, donde sobra el ancho y falta la altura.
 *   En LR, los nodos que comparten `fase` se colocan en la misma columna.
 */
function flow(name, title, nodes, edges, { orientacion = 'TB', grupos = null } = {}) {
  const horizontal = orientacion === 'LR';
  const L = digraphHead({
    rankdir: orientacion,
    nodesep: horizontal ? 0.30 : 0.22,
    ranksep: horizontal ? 0.50 : 0.34,
    fontsize: horizontal ? 20 : 9,
  });
  L.push('  node [shape=plaintext];');
  // En la version horizontal el titulo flota sin sitio fijo y se solapa con el
  // flujo; la diapositiva ya lleva su propio encabezado.
  if (!horizontal) {
    L.push(`  t0 [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="4"><TR><TD><FONT POINT-SIZE="13" COLOR="#1A4E89"><B>${title}</B></FONT></TD></TR></TABLE>>];`);
  }
  L.push(`  fin [label=<${cell('Fin del flujo', { fill: '#D5F0DC', border: '#1E8449' }, { font: horizontal ? 20 : 9 })}>];`);

  const fontNodo = horizontal ? 20 : 9;
  for (const [id, texto, estilo] of nodes) L.push(`  ${id} [label=<${cell(texto, estilo, { font: fontNodo })}>];`);

  for (const [from, to, etiqueta] of edges) {
    // En la version apaisada la etiqueta de la arista va al mismo tamano que el
    // texto de las cajas: si se deja mas pequena, es el elemento mas pequeno
    // del grafo y el que marca el limite de escala de todo el diagrama. Con
    // "si" y "no" a 20 px el grafo entra en la diapositiva con 7,5 px de texto.
    if (etiqueta) L.push(`  ${from} -> ${to} [label="${etiqueta}", fontcolor="#7B241C", fontsize=${horizontal ? 20 : 8}];`);
    else L.push(`  ${from} -> ${to};`);
  }
  L.push(`  ${edges[edges.length - 1][1]} -> fin [style=dashed, color="#1E8449", color2="#1E8449", fontcolor="#1E8449"];`);

  // En horizontal, cada fase es una columna: sin esto el flujo sale en una
  // sola linea de varios miles de pixeles y es ilegible en una diapositiva.
  // Con cinco columnas el grafo sigue siendo demasiado ancho para los 265 mm
  // de la diapositiva (2799 px de ancho para un alto de 1248), asi que la
  // version apaisada agrupa las fases en menos columnas mas altas: `grupos`
  // dice que fases van en cada columna.
  if (horizontal) {
    const cols = grupos
      ? grupos.map((g) => nodes.filter(([, , , f]) => g.includes(f)).map(([id]) => id))
      : [...nodes.reduce((m, [id, , , f]) => m.set(f, [...(m.get(f) || []), id]), new Map()).entries()]
        .sort((a, b) => a[0] - b[0]).map(([, ids]) => ids);
    for (const ids of cols) if (ids.length) L.push(`  { rank=same; ${ids.join('; ')}; }`);
    // Alineacion vertical de las columnas. Sin esto Graphviz escalona las
    // fases (cada una un poco mas abajo que la anterior) y el grafo sale con
    // media altura vacia: 1248 px de alto para 460 px de contenido. Encadenar
    // el primer nodo de cada columna con aristas invisibles las deja a la misma
    // altura.
    for (let i = 0; i < cols.length - 1; i++) {
      if (cols[i].length && cols[i + 1].length) {
        L.push(`  ${cols[i][0]} -> ${cols[i + 1][0]} [style=invis, weight=40];`);
      }
    }
  }

  L.push('}');
  const dot = L.join('\n');
  writeFileSync(diagram(name, 'dot'), dot);
  const svg = gv.dot(dot, 'svg');
  writeFileSync(svgPath(name), svg);
  const m = svg.match(/width="([\d.]+)pt" height="([\d.]+)pt"/);
  const rel = m ? (Number(m[1]) / Number(m[2])).toFixed(2) : '?';
  console.log(`${name}.svg: ${svg.length} bytes, ${m ? `${m[1]}x${m[2]}` : '?'} (proporción ${rel})`);
}

// ---------------------------------------------------------------------------
// Los tres flujos, definidos una sola vez y emitidos en las dos orientaciones.
// El cuarto campo de cada nodo es la fase que usa la version horizontal.
// ---------------------------------------------------------------------------

const FLUJOS = [
  {
    nombre: 'flux_reserva',
    titulo: 'Flujo de reserva de una plaza',
    nodos: [
      ['n0', 'El usuario accede al sitio web', P.io, 0],
      ['n1', 'Inicia sesión o se registra', P.proc, 0],
      ['n2', 'Selecciona un aparcamiento', P.proc, 0],
      ['n3', 'Indica fecha y hora de entrada y de salida', P.proc, 1],
      ['n4', 'El sistema consulta plazas disponibles', P.db, 1],
      ['n5', '¿Hay plaza disponible?', P.cond, 1],
      ['n6', 'NO: informa y propone otros horarios', P.deny, 1],
      ['n7', 'El usuario selecciona el vehículo', P.proc, 1],
      ['n8', 'El usuario selecciona método de pago', P.proc, 2],
      ['n9', 'El sistema calcula el precio', P.proc, 2],
      ['n10', 'importe_base = horas × precio_hora<br/>importe_gestion = 10% del importe_base', P.proc, 2],
      ['n11', 'El usuario acepta las condiciones', P.proc, 3],
      ['n12', 'Se procesa el pago con la pasarela', P.sub, 3],
      ['n13', '¿Pago confirmado?', P.cond, 3],
      ['n14', 'NO: reserva en estado PENDIENTE y devuelve error', P.deny, 3],
      ['n15', 'Se genera la reserva con estado ACTIVA', P.proc, 4],
      ['n16', 'Se asigna la plaza y se genera el código de reserva', P.proc, 4],
      ['n17', 'Se genera el PDF y se envía por correo', P.io, 4],
    ],
    aristas: [
      ['n0', 'n1'], ['n1', 'n2'], ['n2', 'n3'], ['n3', 'n4'], ['n4', 'n5'],
      ['n5', 'n6', 'no'], ['n5', 'n7', 'sí'],
      ['n7', 'n8'], ['n8', 'n9'], ['n9', 'n10'], ['n10', 'n11'], ['n11', 'n12'], ['n12', 'n13'],
      ['n13', 'n14', 'no'], ['n13', 'n15', 'sí'],
      ['n15', 'n16'], ['n16', 'n17'],
    ],
    // Columnas de la version apaisada: tres, no cinco.
    grupos: [[0, 1], [2], [3], [4]],
  },
  {
    nombre: 'flux_entrada',
    titulo: 'Flujo de entrada al aparcamiento',
    nodos: [
      ['n0', 'El vehículo llega a la vía de entrada', P.io, 0],
      ['n1', 'El lector óptico lee la matrícula', P.proc, 0],
      ['n2', 'El sistema busca la matrícula en la base de datos', P.db, 1],
      ['n3', '¿La matrícula existe?', P.cond, 1],
      ['n4', 'NO: se deniega el acceso y se registra incidencia', P.deny, 1],
      ['n5', 'Se identifica el vehículo y el cliente', P.proc, 2],
      ['n6', '¿El vehículo tiene reserva activa y vigente?', P.cond, 2],
      ['n7', 'NO: se deniega el acceso (política A)', P.deny, 2],
      ['n8', 'SÍ: se comprueba la hora de entrada prevista', P.proc, 3],
      ['n9', 'Se registra la entrada real', P.proc, 3],
      ['n10', 'Se abre la barrera', P.proc, 4],
      ['n11', 'El cliente recibe confirmación en el móvil', P.io, 4],
    ],
    aristas: [
      ['n0', 'n1'], ['n1', 'n2'], ['n2', 'n3'],
      ['n3', 'n4', 'no'], ['n3', 'n5', 'sí'],
      ['n5', 'n6'], ['n6', 'n7', 'no'], ['n6', 'n8', 'sí'],
      ['n8', 'n9'], ['n9', 'n10'], ['n10', 'n11'],
    ],
    grupos: [[0, 1], [2], [3], [4]],
  },
  {
    nombre: 'flux_sortida',
    titulo: 'Flujo de salida y control de exceso',
    nodos: [
      ['n0', 'El vehículo llega a la vía de salida', P.io, 0],
      ['n1', 'El lector óptico lee la matrícula', P.proc, 0],
      ['n2', 'Se localiza la reserva activa asociada', P.db, 1],
      ['n3', '¿Existe reserva activa?', P.cond, 1],
      ['n4', 'NO: se trata como vehículo no autorizado', P.deny, 1],
      ['n5', 'Se registra la hora de salida real', P.proc, 2],
      ['n6', 'Se calcula el tiempo de estancia real', P.proc, 2],
      ['n7', '¿La estancia supera el tiempo previsto?', P.cond, 2],
      ['n8', 'NO: se cierra la reserva como FINALIZADA', P.proc, 2],
      ['n9', 'SÍ: se calcula el exceso de tiempo', P.proc, 2],
      ['n10', 'importe_exceso = minutos_exceso × precio_hora', P.proc, 3],
      ['n11', 'Se genera un pago de tipo EXCESO', P.proc, 3],
      ['n12', 'Se cobra con el método de pago de la reserva', P.sub, 3],
      ['n13', '¿Pago correcto?', P.cond, 4],
      ['n14', 'NO: se registra incidencia de cobro', P.deny, 4],
      ['n15', 'La reserva pasa a CON_EXCESO', P.proc, 4],
      ['n16', 'Se abre la barrera y se genera el PDF final', P.io, 5],
    ],
    aristas: [
      ['n0', 'n1'], ['n1', 'n2'], ['n2', 'n3'],
      ['n3', 'n4', 'no'], ['n3', 'n5', 'sí'],
      ['n5', 'n6'], ['n6', 'n7'], ['n7', 'n8', 'no'], ['n7', 'n9', 'sí'],
      ['n9', 'n10'], ['n10', 'n11'], ['n11', 'n12'], ['n12', 'n13'],
      ['n13', 'n14', 'no'], ['n13', 'n15', 'sí'],
      ['n15', 'n16'],
    ],
    grupos: [[0, 1], [2], [3], [4]],
  },
];

for (const f of FLUJOS) flow(f.nombre, f.titulo, f.nodos, f.aristas);
for (const f of FLUJOS) flow(`${f.nombre}_h`, f.titulo, f.nodos, f.aristas, { orientacion: 'LR', grupos: f.grupos });
