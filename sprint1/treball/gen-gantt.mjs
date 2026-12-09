import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, OUT_DIR, diagram, svgPath } from './paths.mjs';
import { Graphviz } from '@hpcc-js/wasm';

mkdirSync(DIAGRAMS_DIR, { recursive: true });
mkdirSync(OUT_DIR, { recursive: true });

const gv = await Graphviz.load();

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const dur = (from, to) => Math.round((to - from) * 24);

// Fases del proyecto (semana 3 -> entrega final). Las fases y subtareas
// coinciden con la tabla TASKS de gantt.mjs, que es la que se imprime en el
// documento y en la presentacion.
const TASKS = [
  { id: 't1', w: '1. Reunión inicial y definición de alcance', s: 2.9, d: 2.5, p: '1', r: 'PB', col: '#1A4E89' },
  { id: 't2', w: '1.1 Análisis de requisitos del enunciado', s: 2.9, d: 4, p: '1', r: 'PB', col: '#2E86C1' },
  { id: 't3', w: '1.2 Identificación de actores y casos de uso', s: 2.9, d: 5, p: '1', r: 'DM', col: '#2E86C1' },
  { id: 't4', w: '1.3 Modelo E/R de la base de datos', s: 3.0, d: 6, p: '1', r: 'PB', col: '#2E86C1' },
  { id: 't5', w: '1.4 Diccionario de datos', s: 3.1, d: 5, p: '2', r: 'PB', col: '#5D6D7E' },
  { id: 't6', w: '1.5 Diagrama de casos de uso', s: 3.2, d: 6, p: '1', r: 'DM', col: '#2E86C1' },
  { id: 't7', w: '1.6 Diagramas de flujo funcionales', s: 3.4, d: 6, p: '1', r: 'DM', col: '#2E86C1' },
  { id: 't8', w: '1.7 Reglas de negocio', s: 3.6, d: 4, p: '2', r: 'BS', col: '#5D6D7E' },
  { id: 't9', w: '1.8 Tablero de tareas (Trello)', s: 3.5, d: 6, p: '1', r: 'BS', col: '#2E86C1' },
  { id: 't10', w: '1.9 Planificación Gantt y secuenciación', s: 3.9, d: 4, p: '1', r: 'BS', col: '#2E86C1' },
  { id: 'th', w: '2. Equipamiento del proyecto', s: 2.9, d: 6, p: '1', r: 'DM', col: '#1E8449' },
  { id: 'th1', w: '2.1 Criterios de selección y dimensionado', s: 2.9, d: 4, p: '1', r: 'DM', col: '#52BE80' },
  { id: 'th2', w: '2.2 Selección del servidor y del RAID', s: 3.0, d: 5, p: '1', r: 'PB', col: '#52BE80' },
  { id: 'th3', w: '2.3 Selección de los elementos de red', s: 3.2, d: 4, p: '1', r: 'BS', col: '#52BE80' },
  { id: 'th4', w: '2.4 Selección de los dispositivos de acceso', s: 2.9, d: 6, p: '1', r: 'DM', col: '#52BE80' },
  { id: 'th5', w: '2.5 Selección de los equipos de oficina', s: 3.2, d: 4, p: '2', r: 'BS', col: '#52BE80' },
  { id: 'th6', w: '2.6 Cableado estructurado y rack', s: 3.2, d: 5, p: '1', r: 'PB', col: '#52BE80' },
  { id: 'th7', w: '2.7 Monitorización y mantenimiento', s: 4.0, d: 4, p: '2', r: 'BS', col: '#52BE80' },
  { id: 't11', w: '3. Revisión y unificación de la documentación', s: 4.1, d: 3, p: '2', r: 'PB', col: '#5D6D7E' },
  { id: 't12', w: '3.1 Incorporación de los comentarios del profesor', s: 4.2, d: 2, p: '3', r: 'DM', col: '#909497' },
  { id: 't13', w: '4. Diseño técnico de la solución', s: 4.2, d: 5, p: '2', r: 'PB', col: '#5D6D7E' },
  { id: 't14', w: '4.1 Modelo relacional (SQL DDL)', s: 4.2, d: 5, p: '2', r: 'DM', col: '#5D6D7E' },
  { id: 't15', w: '4.2 Diseño de la interfaz (bocetos)', s: 4.4, d: 5, p: '2', r: 'BS', col: '#5D6D7E' },
  { id: 't16', w: '4.3 Preparación del servidor (LAMP + SSL)', s: 4.5, d: 5, p: '2', r: 'DM', col: '#5D6D7E' },
  { id: 't17', w: '5. Desarrollo del módulo de usuarios', s: 4.6, d: 8, p: '2', r: 'BS', col: '#909497' },
  { id: 't18', w: '5.1 Autenticación y perfil de usuario', s: 4.6, d: 5, p: '2', r: 'DM', col: '#909497' },
  { id: 't19', w: '5.2 Vehículos y métodos de pago', s: 4.8, d: 5, p: '2', r: 'BS', col: '#909497' },
  { id: 't20', w: '6. Desarrollo del módulo de reservas', s: 5.0, d: 8, p: '2', r: 'BS', col: '#909497' },
  { id: 't21', w: '6.1 Motor de precios y tarifas', s: 5.0, d: 5, p: '2', r: 'DM', col: '#909497' },
  { id: 't22', w: '6.2 Generación del PDF de la reserva', s: 5.2, d: 4, p: '3', r: 'BS', col: '#909497' },
  { id: 't23', w: '7. Módulo de administración', s: 5.2, d: 6, p: '3', r: 'DM', col: '#909497' },
  { id: 't24', w: '7.1 Gestión de aparcamientos, plazas y tarifas', s: 5.2, d: 5, p: '3', r: 'PB', col: '#909497' },
  { id: 't25', w: '7.2 Inventario de dispositivos instalados', s: 5.5, d: 5, p: '3', r: 'PB', col: '#909497' },
  { id: 't26', w: '8. Control de acceso con lectura de matrícula', s: 5.5, d: 7, p: '3', r: 'PB', col: '#909497' },
  { id: 't27', w: '8.1 Integración con el lector óptico', s: 5.7, d: 4, p: '3', r: 'DM', col: '#909497' },
  { id: 't28', w: '9. Seguridad, copias de seguridad y monitorización', s: 5.8, d: 5, p: '3', r: 'PB', col: '#909497' },
  { id: 't29', w: '10. Pruebas, documentación y manual de usuario', s: 5.9, d: 6, p: '3', r: 'BS', col: '#909497' },
  { id: 't30', w: '11. Exposición oral y entrega final', s: 6.2, d: 3, p: '3', r: 'PB', col: '#E74C3C' },
];

const L = [];
L.push('digraph gantt {');
L.push('  graph [rankdir=LR, nodesep=0.16, ranksep=0.30, fontname="DejaVu Sans", fontsize=10, bgcolor=transparent, splines=ortho, compound=true, newrank=true];');
L.push('  node [shape=plaintext, fontname="DejaVu Sans", margin="0.10,0.05"];');
L.push('  edge [color="#5D6D7E", penwidth=1.6, arrowsize=0.5];');

// cabecera
L.push('  lab [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="4"><TR><TD ALIGN="LEFT"><FONT POINT-SIZE="11" COLOR="#1A4E89"><B>Tarea</B></FONT></TD><TD><FONT POINT-SIZE="11" COLOR="#1A4E89"><B>Resp.</B></FONT></TD><TD><FONT POINT-SIZE="11" COLOR="#1A4E89"><B>Rol</B></FONT></TD><TD><FONT POINT-SIZE="11" COLOR="#1A4E89"><B>Sem.</B></FONT></TD></TR></TABLE>>];');
for (let w = 3; w <= 7; w++) {
  L.push(`  w${w} [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="4"><TR><TD><FONT POINT-SIZE="10"><B>S${w}</B></FONT></TD></TR></TABLE>>];`);
  L.push(`  lab -> w${w} [style=invis];`);
}
L.push('  { rank=same; lab; w3; w4; w5; w6; w7; }');

// filas
for (const t of TASKS) {
  const w = t.w.replace('\\u2019', '\u2019');
  const indent = /^\d\.\d/.test(w) ? '&nbsp;&nbsp;&nbsp;' : '';
  L.push(`  ${t.id}_l [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="3"><TR><TD ALIGN="LEFT"><FONT POINT-SIZE="9" COLOR="#1A2332">${indent}${esc(w)}</FONT></TD></TR></TABLE>>];`);
  L.push(`  ${t.id}_b [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="3"><TR><TD><FONT POINT-SIZE="8" COLOR="#566573">P${t.p}</FONT></TD></TR></TABLE>>];`);
  L.push(`  ${t.id}_r [label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="3"><TR><TD><FONT POINT-SIZE="8" COLOR="#566573">${t.r}</FONT></TD></TR></TABLE>>];`);
  // barra
  L.push(`  ${t.id} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0" COLOR="${t.col}" BGCOLOR="${t.col}" HEIGHT="0.30" WIDTH="${dur(t.s, t.s + t.d) * 0.30}"><TR><TD/></TR></TABLE>>];`);
  // conecta con la cabecera de la semana
  L.push(`  ${t.id} -> w${Math.floor(t.s)} [style=invis];`);
  L.push(`  lab -> ${t.id}_l [style=invis];`);
  L.push(`  ${t.id}_l -> ${t.id}_b [style=invis];`);
  L.push(`  ${t.id}_b -> ${t.id}_r [style=invis];`);
  L.push(`  ${t.id}_r -> ${t.id} [style=invis];`);
  // dependencias
  const deps = {
    t2: 't1', t3: 't1', t4: 't2', t5: 't4', t6: 't3', t7: 't6', t8: 't4', t9: 't1', t10: ['t7', 't8', 't9'],
    th1: 't1', th2: 'th1', th3: 'th1', th4: 'th1', th5: 'th1', th6: 'th3', th7: ['th3', 'th4'], th: ['th2', 'th3', 'th4', 'th5', 'th6', 'th7'],
    t11: ['t5', 't7', 't10', 'th'], t12: 't11', t13: 't11', t14: 't4', t15: 't6', t16: ['t13', 'th2'], t17: 't13', t18: 't13', t19: ['t18'],
    t20: ['t19'], t21: ['t14'], t22: ['t20'], t23: ['t20'], t24: ['t14'], t25: ['t14', 'th4'], t26: ['t20', 'th4'], t27: ['t26'],
    t28: ['t13', 'th2'], t29: ['t22', 't23', 't25', 't26', 't28'], t30: 't29',
  }[t.id];
  if (deps) for (const d of [].concat(deps)) L.push(`  ${d} -> ${t.id} [style=dashed, color="#AEB6BF"];`);
}

L.push('}');

const dot = L.join('\n');
writeFileSync(diagram('gantt', 'dot'), dot);
const svg = gv.dot(dot, 'svg');
writeFileSync(svgPath('gantt'), svg);
const m = svg.match(/width="(\d+)pt" height="(\d+)pt"/);
console.log(`gantt.svg: ${svg.length} bytes, ${m ? m[1] + 'x' + m[2] : '?'}`);
