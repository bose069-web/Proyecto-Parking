import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, OUT_DIR, diagram, svgPath } from './paths.mjs';
import { Graphviz } from '@hpcc-js/wasm';
import { oval } from './dotlib.mjs';

mkdirSync(DIAGRAMS_DIR, { recursive: true });
mkdirSync(OUT_DIR, { recursive: true });

const gv = await Graphviz.load();

// ---------------------------------------------------------------------------
// Modelo de datos unico: alimenta la vista general y los tres diagramas de
// detalle, de modo que no puedan divergir entre si.
// ---------------------------------------------------------------------------

const ACTORES = {
  visitante: { t: 'Visitante no registrado' },
  cliente: { t: 'Cliente / Usuario registrado' },
  admin: { t: 'Administrador' },
  sistema: { t: 'Sistema de control de acceso' },
  pasarela: { t: 'Pasarela de pago' },
};

// Actores externos: se dibujan fuera de los clusters. El sistema de control de
// acceso y la pasarela son agentes, no personas, y se distinguen por el color.
const AGENTES = new Set(['sistema', 'pasarela']);

const AREAS = {
  cliente: {
    titulo: 'ÁREA CLIENTE', actor: 'cliente',
    color: '#1A4E89', borde: '#5D8AC9', fondo: '#F5F9FF',
    // [id, texto, ...actores asociados]
    ucs: [
      ['u_reg', 'Registrarse', 'visitante'],
      ['u_log', 'Iniciar sesión', 'visitante', 'cliente', 'admin'],
      ['u_out', 'Cerrar sesión', 'cliente', 'admin'],
      ['u_rec', 'Recuperar contraseña', 'visitante'],
      ['u_prof', 'Modificar datos personales', 'cliente'],
      ['u_veh', 'Gestionar vehículos', 'cliente'],
      ['u_pay', 'Gestionar métodos de pago', 'cliente'],
      ['u_cons', 'Consultar aparcamientos y disponibilidad', 'cliente', 'visitante'],
      ['u_crea', 'Seleccionar horario y consultar precio', 'cliente'],
      ['u_conf', 'Confirmar reserva y pagar', 'cliente'],
      ['u_pdf', 'Descargar PDF de la reserva', 'cliente'],
      ['u_misl', 'Consultar mis reservas', 'cliente'],
      ['u_canc', 'Cancelar reserva', 'cliente'],
    ],
    incluye: [
      ['u_prof', 'u_log'], ['u_veh', 'u_prof'], ['u_pay', 'u_prof'],
      ['u_crea', 'u_cons'], ['u_conf', 'u_crea'], ['u_pdf', 'u_conf'], ['u_misl', 'u_prof'],
    ],
    extiende: [['u_canc', 'u_misl']],
    // Agrupaciones en la misma fila (evita cruces de aristas)
    // El orden de las filas respeta las relaciones «include» y «extend»: lo
    // que incluye a otro caso va por encima. Tres columnas como maximo, para
    // que el diagrama no salga tan ancho que quede ilegible en A4.
    filas: [
      ['u_reg', 'u_log'],
      ['u_out', 'u_rec'],
      ['u_misl'],
      ['u_prof', 'u_cons'],
      ['u_veh', 'u_pay'],
      ['u_crea'],
      ['u_canc', 'u_conf'],
      ['u_pdf'],
    ],
    // Version apaisada de la presentacion: las mismas filas agrupadas de dos en
    // dos para que salgan menos columnas. La diapositiva es de 265 x 139 mm y
    // es MUCHAS mas ancha que alta: con ocho columnas el grafo no cabe y la
    // letra se queda en 2 px; con cinco, la letra ya se lee.
    columnas: [
      ['u_reg', 'u_log', 'u_out', 'u_rec'],
      ['u_misl', 'u_prof', 'u_veh', 'u_pay'],
      ['u_cons', 'u_crea'],
      ['u_canc', 'u_conf'],
      ['u_pdf'],
    ],
  },

  admin: {
    titulo: 'ÁREA DE ADMINISTRACIÓN', actor: 'admin',
    color: '#6C3483', borde: '#A569BD', fondo: '#FBF7FC',
    ucs: [
      ['a_park', 'Dar de alta / modificar aparcamientos', 'admin'],
      ['a_plac', 'Gestionar plazas y tipos de plaza', 'admin'],
      ['a_tar', 'Configurar tarifas', 'admin'],
      ['a_resl', 'Visualizar y buscar reservas', 'admin'],
      ['a_resm', 'Modificar reserva', 'admin'],
      ['a_resc', 'Cancelar reserva', 'admin'],
      ['a_inf', 'Consultar entradas y salidas', 'admin'],
      ['a_ocu', 'Consultar plazas ocupadas', 'admin'],
      ['a_inf2', 'Generar informes básicos', 'admin'],
      ['a_usu', 'Gestionar administradores', 'admin'],
      ['a_har', 'Gestionar inventario de hardware', 'admin'],
      ['a_est', 'Consultar estado de los dispositivos', 'admin'],
    ],
    incluye: [
      ['a_resm', 'a_resl'], ['a_resc', 'a_resl'], ['a_inf', 'a_resl'],
      ['a_ocu', 'a_resl'], ['a_inf2', 'a_resl'], ['a_est', 'a_har'],
    ],
    extiende: [],
    // Orden que respeta los «include»: los cinco casos de gestion de reservas
    // van por encima de «Visualizar y buscar reservas».
    filas: [
      ['a_est', 'a_usu'],
      ['a_park', 'a_plac', 'a_tar'],
      ['a_har'],
      ['a_inf', 'a_ocu', 'a_inf2'],
      ['a_resm', 'a_resc'],
      ['a_resl'],
    ],
    // Version apaisada: dos de las seis filas se fusionan con la anterior para
    // dejar cuatro columnas, que es lo que cabe en el ancho de la diapositiva.
    columnas: [
      ['a_est', 'a_usu'],
      ['a_park', 'a_plac', 'a_tar', 'a_har'],
      ['a_inf', 'a_ocu', 'a_inf2'],
      ['a_resm', 'a_resc', 'a_resl'],
    ],
  },

  acceso: {
    titulo: 'ÁREA DE CONTROL DE ACCESO', actor: 'sistema',
    color: '#117864', borde: '#48C9B0', fondo: '#F4FCFA',
    ucs: [
      ['s_lleg', 'Leer matrícula', 'sistema'],
      ['s_id', 'Identificar vehículo', 'sistema'],
      ['s_val', 'Validar reserva activa', 'sistema'],
      ['s_bar', 'Abrir barrera', 'sistema'],
      ['s_reg', 'Registrar entrada / salida', 'sistema'],
      ['s_exc', 'Detectar exceso de tiempo', 'sistema'],
      ['s_cob', 'Cobrar importe adicional', 'sistema'],
    ],
    incluye: [
      ['s_id', 's_lleg'], ['s_val', 's_id'], ['s_bar', 's_val'],
      ['s_reg', 's_val'], ['s_cob', 's_exc'],
    ],
    extiende: [['s_exc', 's_reg']],
    filas: [
      ['s_lleg'],
      ['s_id'],
      ['s_val'],
      ['s_bar', 's_reg'],
      ['s_exc'],
      ['s_cob'],
    ],
    // Version apaisada: tres columnas en vez de seis.
    columnas: [
      ['s_lleg', 's_id', 's_val'],
      ['s_bar', 's_reg'],
      ['s_exc', 's_cob'],
    ],
  },
};

// Relaciones que cruzan areas
const CRUCES = [
  ['pasarela', 'u_conf', 'confirmar pago', '#B9770E'],
  ['pasarela', 's_cob', 'cobro del exceso', '#B9770E'],
  ['s_val', 's_exc', 'salida', '#B9770E'],
];

// ---------------------------------------------------------------------------
// Renderizadores
// ---------------------------------------------------------------------------

/**
 * Escala de cada version del diagrama.
 *
 * La version vertical se imprime en el documento A4 (174 mm de ancho); la
 * apaisada se proyecta en la diapositiva 16:9 (265 mm de ancho). Como el
 * grafo crece con la fuente, suben los dos a la vez: lo que decide es la
 * RELACION entre la fuente y el ancho total, y esa solo mejora si el grafo
 * tiene menos columnas. Por eso la version apaisada agrupa las filas.
 */
const ESC = {
  vertical: { rankdir: 'TB', actor: 10, uc: 9, edge: 8, titulo: 14, area: 12, sub: 10, node: 9,
    nodesep: 0.22, ranksep: 0.75, margin: 14, celpad: 8 },
  // En la apaisada la etiqueta «include»/«extend» va al mismo tamano que el
  // texto de las cajas: si se deja mas pequena es el elemento mas pequeno del
  // grafo y el que marca el limite de escala de todo el diagrama.
  apaisado: { rankdir: 'LR', actor: 17, uc: 16, edge: 16, titulo: 18, area: 17, sub: 15, node: 16,
    nodesep: 0.14, ranksep: 0.30, margin: 12, celpad: 6 },
};

/** id de nodo de actor: se prefija con A_ para no chocar con los casos de uso */
const nodoActor = (nodo, e) => {
  const id = nodo.replace(/^A_/, '');
  return `  ${nodo} [label=<${oval(ACTORES[id].t, {
    fill: AGENTES.has(id) ? '#E8F1FB' : '#DCE9F8',
    bold: true, font: e.actor,
  })}>];`;
};

const nodoUc = (id, t, e) => `  ${id} [label=<${oval(t, { fill: '#FFFFFF', font: e.uc })}>];`;

const arista = (from, to, label, color, fontcolor, extra = '') =>
  `  ${from} -> ${to} [label="${label}", color="${color}", fontcolor="${fontcolor}"${extra}];`;

/** Un extremo de CRUCES puede ser un actor o un caso de uso. */
const nodoDe = (id) => (ACTORES[id] ? `A_${id}` : id);

const inc = (p, c, e) => arista(p, c, '«include»', '#7F8C8D', '#7F8C8D',
  `, style=dashed, arrowsize=0.6, fontsize=${e.edge}, fontname="DejaVu Sans"`);
const ext = (p, c, e) => arista(p, c, '«extend»', '#B9770E', '#B9770E',
  `, style=dashed, arrowsize=0.6, fontsize=${e.edge}, fontname="DejaVu Sans"`);

const cabecera = (titulo, color, e) => [
  `  label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="${e.celpad}"><TR><TD><FONT POINT-SIZE="${e.area}" COLOR="${color}"><B>${titulo}</B></FONT></TD></TR></TABLE>>;`,
].join('\n');

/**
 * Cluster con los casos de uso de un area y sus relaciones «include»/«extend».
 *
 * @param {string} key      area
 * @param {object} [op]     e = escala, filas = grupos a poner en el mismo rango
 */
function cluster(key, { e = ESC.vertical, conRelaciones = true, filas = AREAS[key].filas } = {}) {
  const a = AREAS[key];
  const L = [];
  L.push(`  subgraph cluster_${key} {`);
  L.push(cabecera(a.titulo, a.color, e));
  L.push(`    color="${a.borde}"; fillcolor="${a.fondo}"; style="rounded"; penwidth=1.6; margin=${e.margin};`);
  for (const [id, t] of a.ucs) L.push('    ' + nodoUc(id, t, e).trim());
  if (conRelaciones) {
    for (const [p, c] of a.incluye) L.push('    ' + inc(p, c, e));
    for (const [p, c] of a.extiende) L.push('    ' + ext(p, c, e));
  }
  for (const fila of filas) L.push(`    { rank=same; ${fila.join('; ')}; }`);
  // Graphviz solo separa los grupos si hay una arista que lo obligue: rank=same
  // une lo que pidas en el MISMO rango, pero dos grupos distintos acaban en el
  // mismo si nada los separa. Por eso se encadenan con aristas invisibles de
  // peso alto, que no se ven pero fijan el orden.
  //   - en vertical (TB) el siguiente grupo va por encima: group[i+1] -> group[i]
  //   - en apaisado (LR) el siguiente grupo va a la derecha: group[i] -> group[i+1]
  if (e.rankdir === 'TB') {
    for (let i = 0; i < filas.length - 1; i++) L.push(`    ${filas[i + 1][0]} -> ${filas[i][0]} [style=invis, weight=20];`);
  } else {
    for (let i = 0; i < filas.length - 1; i++) L.push(`    ${filas[i][0]} -> ${filas[i + 1][0]} [style=invis, weight=20];`);
  }
  L.push('  }');
  return L.join('\n');
}

/** Aristas de asociacion entre un actor y los casos de uso de las areas dadas. */
function asociaciones(areas, e) {
  const L = [];
  for (const key of areas) {
    for (const [id, , ...actors] of AREAS[key].ucs) {
      for (const act of actors) {
        L.push(arista(`A_${act}`, id, '', '#4A5D73', '#4A5D73', ', arrowsize=0.65, penwidth=1.0'));
      }
    }
  }
  return L;
}

// --- 1. Vista general: esquema de arquitectura (un bloque por area) --------
/**
 * Vista de conjunto. No dibuja los 31 casos de uso con sus aristas porque el
 * resultado es ilegible al proyectarlo: cada area se resume en un bloque con
 * la lista de sus casos de uso. El detalle UML esta en los tres diagramas
 * siguientes.
 *
 * En la version vertical los tres bloques de area van apilados (rank=same); en
 * la apaisada van uno al lado del otro, que es lo unico que cabe en una
 * diapositiva de 265 mm de ancho.
 */
const areaBloque = (key, e) => {
  const a = AREAS[key];
  const filas = a.ucs.map(([, texto], i) =>
    `  <TR><TD ALIGN="LEFT" BALIGN="LEFT" CELLPADDING="3"${i % 2 ? ' BGCOLOR="#F8FAFC"' : ''}><FONT POINT-SIZE="${e.uc}" COLOR="#1A2332">${texto}</FONT></TD></TR>`
  ).join('\n  ');
  return [
    `  ${key} [label=<`,
    '<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0" COLOR="' + a.borde + '" BGCOLOR="#FFFFFF" STYLE="ROUNDED">',
    `  <TR><TD BGCOLOR="${a.fondo}" CELLPADDING="6"><FONT COLOR="${a.color}" POINT-SIZE="${e.area}"><B>${a.titulo}</B></FONT></TD></TR>`,
    filas,
    '</TABLE>>];',
  ].join('\n');
};

// Actor -> area que gobierna, y area -> area por las relaciones que cruzan.
const PILOTAJE = [
  ['visitante', 'cliente'],
  ['cliente', 'cliente'],
  ['admin', 'admin'],
  ['sistema', 'acceso'],
  ['pasarela', 'acceso'],
];

function general({ apaisado = false } = {}) {
  const e = apaisado ? ESC.apaisado : ESC.vertical;
  const L = [];
  L.push('digraph casos_us {');
  L.push(`  graph [rankdir=LR, nodesep=${apaisado ? 0.30 : 0.3}, ranksep=${apaisado ? 0.55 : 1.2}, fontname="DejaVu Sans", fontsize=${e.titulo - 3}, bgcolor=transparent, splines=ortho, newrank=true, compound=true];`);
  L.push(`  node [shape=plaintext, fontname="DejaVu Sans", fontsize=${e.node}, margin="0.12,0.08"];`);
  L.push(`  edge [fontname="DejaVu Sans", fontsize=${e.edge}, color="#4A5D73", fontcolor="#4A5D73", arrowsize=0.6, penwidth=1.0];`);
  L.push(`  labelloc="t"; label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6"><TR><TD><FONT POINT-SIZE="${e.titulo}" COLOR="#12365C"><B>Esquema funcional del sistema</B></FONT></TD><TD><FONT POINT-SIZE="${e.edge}" COLOR="#5D6D7E">actores, áreas y casos de uso de cada área</FONT></TD></TR></TABLE>>;`);
  for (const id of Object.keys(ACTORES)) L.push(nodoActor(`A_${id}`, e));
  for (const key of Object.keys(AREAS)) L.push(areaBloque(key, e));
  if (apaisado) {
    // Los actores en una columna y las tres areas en columnas consecutivas:
    // es lo que hace que el diagrama sea ancho y bajo, que es la forma de la
    // diapositiva. Con rank=same los bloques se apilarian y saldria un grafo
    // casi cuadrado de 583 x 750.
    L.push(`  { rank=same; ${Object.keys(ACTORES).map((x) => `A_${x}`).join('; ')}; }`);
    L.push('  cliente -> admin [style=invis, weight=30];');
    L.push('  admin -> acceso [style=invis, weight=30];');
  } else {
    L.push('  { rank=same; cliente; admin; acceso; }');
  }
  for (const [act, area] of PILOTAJE) {
    L.push(arista(`A_${act}`, area, '', '#4A5D73', '#4A5D73', ', arrowsize=0.6'));
  }
  // Relaciones entre areas, derivadas de CRUCES
  for (const [from, to, lab, color] of CRUCES) {
    const origen = ACTORES[from] ? from : (Object.keys(AREAS).find((k) => AREAS[k].ucs.some((u) => u[0] === from)));
    const destino = Object.keys(AREAS).find((k) => AREAS[k].ucs.some((u) => u[0] === to));
    if (origen && destino && origen !== destino) {
      L.push(arista(nodoDe(origen), destino, lab, color, color,
        `, arrowsize=0.6, style=dashed, fontsize=${e.edge}, fontname="DejaVu Sans"`));
    }
  }
  L.push('}');
  return L.join('\n');
}

// --- 2..4. Detalle por area: un area + sus actores + include/extend ---------
function detalle(key, titulo, { apaisado = false } = {}) {
  const a = AREAS[key];
  const e = apaisado ? ESC.apaisado : ESC.vertical;
  const enArea = (id) => a.ucs.some((u) => u[0] === id);
  const actores = new Set();
  for (const [, , ...as] of a.ucs) as.forEach((x) => actores.add(x));
  // Actores externos que solo participan en esta area a traves de CRUCES
  // (p. ej. la pasarela de pago cobra el exceso desde el area de acceso).
  for (const [from, to] of CRUCES) {
    if (ACTORES[from] && enArea(to)) actores.add(from);
    if (ACTORES[to] && enArea(from)) actores.add(to);
  }

  const L = [];
  L.push(`digraph casos_us_${key} {`);
  // rankdir=TB en el documento: cada "fila" del area es un rango, asi los casos
  // de uso quedan en filas horizontales y las aristas no se cruzan.
  // rankdir=LR en la diapositiva: cada grupo es una columna.
  L.push(`  graph [rankdir=${e.rankdir}, nodesep=${e.nodesep}, ranksep=${e.ranksep}, fontname="DejaVu Sans", fontsize=${e.titulo - 3}, bgcolor=transparent, splines=ortho, newrank=true, compound=true];`);
  L.push(`  node [shape=plaintext, fontname="DejaVu Sans", fontsize=${e.node}, margin="0.12,0.08"];`);
  L.push(`  edge [fontname="DejaVu Sans", fontsize=${e.edge}, color="#4A5D73", fontcolor="#4A5D73", arrowsize=0.65, penwidth=1.0];`);
  L.push(`  labelloc="t"; label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="6"><TR><TD><FONT POINT-SIZE="${e.titulo}" COLOR="${a.color}"><B>${titulo}</B></FONT></TD></TR></TABLE>>;`);
  for (const act of actores) L.push(nodoActor(`A_${act}`, e));
  L.push(`  { rank=same; ${[...actores].map((x) => `A_${x}`).join('; ')}; }`);
  // En vertical (TB) la primera fila se dibuja abajo: se invierte el orden. En
  // apaisado (LR) las columnas se leen de izquierda a derecha, sin invertir.
  L.push(cluster(key, {
    e,
    filas: apaisado ? a.columnas : [...a.filas].reverse(),
  }));
  L.push(...asociaciones([key], e));
  // Solo se dibuja la relacion si AMBOS extremos son representables aqui:
  // si no, apareceria un nodo suelto de otra area.
  for (const [from, to, lab, color] of CRUCES) {
    const visible = ACTORES[from]
      ? (actores.has(from) && enArea(to))
      : (enArea(from) || (actores.has(to) && enArea(from)));
    if (visible) {
      L.push(arista(nodoDe(from), to, lab, color, color,
        `, arrowsize=0.6, fontsize=${e.edge}, fontname="DejaVu Sans"`));
    }
  }
  L.push('}');
  return L.join('\n');
}

// --- Escritura --------------------------------------------------------------
// Cada diagrama se emite dos veces: la version vertical para el documento A4 y
// la apaisada para la presentacion 16:9. Es el mismo mecanismo que usan los
// flujos (gen-flujos.mjs genera flux_*_h.svg).
const SALIDAS = [
  ['casos_us', general(), general({ apaisado: true })],
  ['casos_us_cliente', detalle('cliente', 'Casos de uso · área de cliente'), detalle('cliente', 'Casos de uso · área de cliente', { apaisado: true })],
  ['casos_us_admin', detalle('admin', 'Casos de uso · área de administración'), detalle('admin', 'Casos de uso · área de administración', { apaisado: true })],
  ['casos_us_acceso', detalle('acceso', 'Casos de uso · área de control de acceso'), detalle('acceso', 'Casos de uso · área de control de acceso', { apaisado: true })],
];

const fuentesMin = (xs) => (xs.length ? Math.min(...xs) : '?');

for (const [name, dot, dotH] of SALIDAS) {
  for (const [n, d] of [[name, dot], [`${name}_h`, dotH]]) {
    writeFileSync(diagram(n, 'dot'), d);
    const svg = gv.dot(d, 'svg');
    writeFileSync(svgPath(n), svg);
    const m = svg.match(/viewBox="[\d.]+ [\d.]+ ([\d.]+) ([\d.]+)"/);
    const fuentes = [...svg.matchAll(/font-size="([\d.]+)"/g)].map((x) => Number(x[1]));
    const rel = Number(m ? m[1] / m[2] : 0).toFixed(2);
    console.log(`${n}.svg: ${svg.length} bytes, viewBox ${m ? `${m[1]}x${m[2]}` : '?'} `
      + `(proporción ${rel}, fuente mínima ${fuentesMin(fuentes)} px)`);
  }
}
