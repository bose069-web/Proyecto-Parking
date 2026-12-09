// Modelo Entidad/Relacion en notacion CHEN (Peter Chen, 1976):
//   rectangulo = entidad      rombo = relacion      ovalo = atributo
//   cardinalidades en las lineas (1 / 0..N) y SIN pico de loro ni flechas
//
// Se generan tres figuras:
//   er_chen        -> documento (pagina apaisada): entidades con PK/FK,
//                     rombos, cardinalidades y un atributo caracteristico
//                     por entidad en ovalo
//   er_chen_s      -> diapositivas: solo entidades y relaciones
//   er_dispositivo -> apartado 3.2: de donde sale la matricula de un acceso
import { writeFileSync, mkdirSync } from 'node:fs';
import { ER, submodelo } from './er-model.mjs';
import { Graphviz } from '@hpcc-js/wasm';
import { DIAGRAMS_DIR, OUT_DIR, diagram, svgPath } from './paths.mjs';

mkdirSync(DIAGRAMS_DIR, { recursive: true });
mkdirSync(OUT_DIR, { recursive: true });

const gv = await Graphviz.load();

// Atributo caracteristico que se dibuja en ovalo para cada entidad (el resto
// esta en la tabla del apartado 3.3 del documento).
const OVALO = {
  CLIENTE: 'email',
  VEHICULO: 'matrícula',
  PARKING: 'dirección',
  PLAZA: 'código plaza',
  RESERVA: 'fecha entrada',
  METODO_PAGO: 'tipo',
  PAGO: 'importe',
  REGISTRO_ACCESO: 'matrícula leída',
  TARIFA: 'precio_hora',
  DISPOSITIVO: 'num_serie',
};

// Tipos que se escriben dentro del rectangulo: clave primaria (subrayada) y
// claves foraneas (en cursiva). Se decide por las marcas de er-model.mjs.
const pkDe = (e) => e.attrs.find(([, , m]) => /PK/.test(m))?.[0];
const fksDe = (e) => e.attrs.filter(([, , m]) => /FK/.test(m)).map(([n]) => n);

const C = {
  entidad: { fill: '#EAF1F8', line: '#1A4E89', text: '#12365C' },
  pk: { fill: '#EAF1F8', line: '#1A4E89', text: '#B03A2E' },
  hardware: { fill: '#EAF4F0', line: '#117864', text: '#0E4B3B' },
  rel: { fill: '#FDF3E3', line: '#B9770E', text: '#7E5109' },
  attr: { fill: '#FFFFFF', line: '#5D6D7E', text: '#1A2332' },
  attrHW: { fill: '#FFFFFF', line: '#117864', text: '#0E4B3B' },
};

/**
 * Rotulo de entidad en Chen: nombre en negrita, clave primaria subrayada y
 * claves foraneas en cursiva. Es la forma habitual de presentar Chen cuando
 * la entidad tiene muchos atributos: el resto va en la tabla del documento.
 */
function rectangulo(e, { conClaves = true } = {}) {
  const estilo = e.fill === '#EAF4F0' ? C.hardware : C.entidad;
  const filas = [];
  if (conClaves) {
    filas.push(`<TR><TD ALIGN="CENTER"><FONT COLOR="${estilo.text}" POINT-SIZE="13"><B>${e.name}</B></FONT></TD></TR>`);
    const pk = pkDe(e);
    if (pk) filas.push(`<TR><TD ALIGN="CENTER"><FONT COLOR="${C.pk.text}" POINT-SIZE="10"><U>${pk}</U></FONT></TD></TR>`);
    const fks = fksDe(e);
    for (const fk of fks) filas.push(`<TR><TD ALIGN="CENTER"><FONT COLOR="#6C3483" POINT-SIZE="10"><I>${fk}</I></FONT></TD></TR>`);
  } else {
    filas.push(`<TR><TD ALIGN="CENTER"><FONT COLOR="${estilo.text}" POINT-SIZE="14"><B>${e.name}</B></FONT></TD></TR>`);
  }
  return `<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="7" COLOR="${estilo.line}" BGCOLOR="${estilo.fill}">
  ${filas.join('\n  ')}
</TABLE>`;
}

/** Rotulo de relacion: rombo real de Graphviz (shape=diamond). */
const rotuloRel = (verbo, discontinua) => ({
  shape: 'diamond',
  style: 'filled' + (discontinua ? ',dashed' : ''),
  fillcolor: C.rel.fill,
  color: discontinua ? '#8E9AAF' : C.rel.line,
  fontcolor: C.rel.text,
  fontname: 'DejaVu Sans',
  fontsize: 11,
  margin: '0.22,0.06',
  label: verbo,
});

/** Rotulo de atributo: ovalo real de Graphviz (shape=oval). */
const rotuloOvalo = (nombre, hardware) => ({
  shape: 'oval',
  style: 'filled',
  fillcolor: hardware ? C.attrHW.fill : C.attr.fill,
  color: hardware ? C.attrHW.line : C.attr.line,
  fontcolor: hardware ? C.attrHW.text : C.attr.text,
  fontname: 'DejaVu Sans',
  fontsize: 11,
  margin: '0.16,0.04',
  label: nombre,
});

// Verbo abreviado para el rombo: los textos largos deforman el rombo y
// hacen el diagrama ilegible.
const VERBO_CHEN = {
  'tiene': 'tiene',
  'realiza': 'realiza',
  'registra': 'registra',
  'participa en': 'participa',
  'genera': 'genera',
  'contiene': 'contiene',
  'recibe': 'recibe',
  'aplica': 'aplica',
  'instala en': 'instala',
  'asignada a': 'asignada',
  'paga con': 'paga',
  'precio calculado con': 'precio',
  'realiza la lectura': 'lee',
};

const idRel = (from, to, lab) => `r_${from}_${to}_${lab}`.replace(/[^A-Za-z0-9_]/g, '_');

/** DOT de un subconjunto del modelo en notacion Chen. */
function toChen(er, { conClaves = true, conOvalos = true } = {}) {
  const L = [];
  L.push('digraph CHEN {');
  L.push('  graph [rankdir=TB, nodesep=0.34, ranksep=0.62, fontname="DejaVu Sans", fontsize=12, bgcolor=transparent, splines=spline, newrank=true];');
  L.push('  node [fontname="DejaVu Sans", margin="0.10,0.06", penwidth=1.3];');
  L.push('  edge [fontname="DejaVu Sans", fontsize=11, color="#40566E", fontcolor="#40566E", dir=none, arrowsize=0.7, penwidth=1.2];');

  for (const e of er.entities) {
    // shape=box explicito: sin el, Graphviz dibuja la entidad como elipse.
    const hardware = e.fill === '#EAF4F0';
    L.push(`  ${e.name} [shape=box, style=filled, label=<${rectangulo(e, { conClaves })}>, fillcolor="${hardware ? C.hardware.fill : C.entidad.fill}", color="${hardware ? C.hardware.line : C.entidad.line}"];`);
  }

  // Relacion: rombo en medio, cardinalidades en los extremos de cada linea.
  for (const [from, to, lab, cf, ct, style] of er.relations) {
    const rid = idRel(from, to, lab);
    const discontinua = style === 'dashed';
    const puntos = discontinua ? ', style=dashed, color="#8E9AAF", fontcolor="#8E9AAF"' : '';
    const props = rotuloRel(VERBO_CHEN[lab] || lab, discontinua);
    L.push(`  ${rid} [${Object.entries(props).map(([k, v]) => `${k}="${v}"`).join(', ')}];`);
    L.push(`  ${from} -> ${rid} [taillabel="${cf}"${puntos}];`);
    L.push(`  ${rid} -> ${to} [headlabel="${ct}"${puntos}];`);
  }

  // Ovalos: un atributo caracteristico por entidad, en una banda al pie.
  if (conOvalos) {
    const conAttr = er.entities.filter((e) => OVALO[e.name]);
    for (const e of conAttr) {
      const hardware = e.fill === '#EAF4F0';
      const props = rotuloOvalo(OVALO[e.name], hardware);
      L.push(`  at_${e.name} [${Object.entries(props).map(([k, v]) => `${k}="${v}"`).join(', ')}];`);
      L.push(`  ${e.name} -> at_${e.name} [color="${hardware ? C.attrHW.line : C.attr.line}"];`);
    }
    L.push(`  { rank=sink; ${conAttr.map((e) => `at_${e.name}`).join('; ')}; }`);
  }

  L.push('}');
  return L.join('\n');
}

// --- 1. Figura del documento ------------------------------------------------
const dotChen = toChen(ER, { conClaves: true, conOvalos: true });
writeFileSync(diagram('er_chen', 'dot'), dotChen);
const svgChen = gv.dot(dotChen, 'svg');
writeFileSync(svgPath('er_chen'), svgChen);

// --- 2. Figura de la diapositiva -------------------------------------------
const dotSimple = toChen(ER, { conClaves: false, conOvalos: false });
writeFileSync(diagram('er_chen_s', 'dot'), dotSimple);
const svgSimple = gv.dot(dotSimple, 'svg');
writeFileSync(svgPath('er_chen_s'), svgSimple);

// --- 3. Subconjunto del apartado 3.2 ---------------------------------------
const sub = submodelo(ER, ER.sub.er_dispositivo);
const dotSub = toChen(sub, { conClaves: true, conOvalos: true });
writeFileSync(diagram('er_dispositivo', 'dot'), dotSub);
const svgSub = gv.dot(dotSub, 'svg');
writeFileSync(svgPath('er_dispositivo'), svgSub);

for (const [n, svg] of [['er_chen', svgChen], ['er_chen_s', svgSimple], ['er_dispositivo', svgSub]]) {
  const m = svg.match(/viewBox="[\d.]+ [\d.]+ ([\d.]+) ([\d.]+)"/);
  console.log(`${n}.svg: ${svg.length} bytes, ${m[1]}x${m[2]} (proporcion ${(m[1] / m[2]).toFixed(2)})`);
}
console.log(`Entidades ${ER.entities.length}, relaciones ${ER.relations.length}, claves foraneas ${ER.entities.flatMap((e) => e.attrs.filter((a) => /FK/.test(a[2]))).length}`);
