import { writeFileSync, mkdirSync } from 'node:fs';
import { OUT_DIR } from './paths.mjs';

export const WEEKS = ['S3', 'S4', 'S5', 'S6', 'S7'];
export const WEEK_LABELS = {
  S3: 'Semana 3',
  S4: 'Semana 4',
  S5: 'Semana 5',
  S6: 'Semana 6',
  S7: 'Semana 7',
};

// [id, tarea, inicioSemana, duracionSemana, prioridad, rol(s)]
export const TASKS = [
  ['1', 'Reunión inicial y definición de alcance', 0, 2, 1, 'PB', 'Fase 1 · Análisis funcional'],
  ['1.1', 'Análisis de requisitos del enunciado', 0, 4, 1, 'PB', ''],
  ['1.2', 'Identificación de actores y casos de uso', 0, 5, 1, 'DM', ''],
  ['1.3', 'Modelo E/R de la base de datos', 0, 6, 1, 'PB', ''],
  ['1.4', 'Diccionario de datos', 1, 5, 2, 'PB', ''],
  ['1.5', 'Diagrama de casos de uso', 1, 6, 1, 'DM', ''],
  ['1.6', 'Diagramas de flujo funcionales', 1, 6, 1, 'DM', ''],
  ['1.7', 'Definición de reglas de negocio', 1, 4, 2, 'BS', ''],
  ['1.8', 'Tablero de tareas compartido (Trello)', 1, 6, 1, 'BS', ''],
  ['1.9', 'Diagrama Gantt y secuenciación de tareas', 2, 4, 1, 'BS', ''],
  ['2', 'Equipamiento del proyecto', 0, 6, 1, 'DM', 'Fase 2 · Equipamiento'],
  ['2.1', 'Criterios de selección y dimensionado', 0, 4, 1, 'DM', ''],
  ['2.2', 'Selección del servidor y del RAID', 0, 5, 1, 'PB', ''],
  ['2.3', 'Selección de los elementos de red', 1, 4, 1, 'BS', ''],
  ['2.4', 'Selección de los dispositivos de acceso', 0, 6, 1, 'DM', ''],
  ['2.5', 'Selección de los equipos de oficina', 1, 4, 2, 'BS', ''],
  ['2.6', 'Cableado estructurado y montaje del rack', 1, 5, 1, 'PB', ''],
  ['2.7', 'Monitorización y plan de mantenimiento', 2, 4, 2, 'BS', ''],
  ['3', 'Revisión y unificación de la documentación', 2, 3, 2, 'PB', 'Fase 3 · Revisión'],
  ['3.1', 'Incorporación de los comentarios del profesor', 2, 2, 3, 'DM', ''],
  ['4', 'Diseño técnico de la solución', 3, 5, 2, 'PB', 'Fase 4 · Diseño'],
  ['4.1', 'Modelo relacional y SQL DDL', 3, 5, 2, 'DM', ''],
  ['4.2', 'Diseño de la interfaz (bocetos)', 3, 5, 2, 'BS', ''],
  ['4.3', 'Preparación del servidor (LAMP + SSL)', 3, 5, 2, 'DM', ''],
  ['5', 'Desarrollo del módulo de usuarios', 3, 6, 2, 'BS', 'Fase 5 · Desarrollo'],
  ['5.1', 'Autenticación y perfil de usuario', 3, 5, 2, 'DM', ''],
  ['5.2', 'Gestión de vehículos y métodos de pago', 4, 5, 2, 'BS', ''],
  ['6', 'Desarrollo del módulo de reservas', 4, 5, 2, 'BS', 'Fase 6 · Reservas'],
  ['6.1', 'Motor de precios y aplicación de tarifas', 4, 5, 2, 'DM', ''],
  ['6.2', 'Generación del PDF de la reserva', 4, 4, 3, 'BS', ''],
  ['7', 'Módulo de administración y de hardware', 4, 6, 3, 'DM', 'Fase 7 · Administración y hardware'],
  ['7.1', 'Gestión de aparcamientos, plazas y tarifas', 4, 5, 3, 'PB', ''],
  ['7.2', 'Inventario de dispositivos instalados y SAT', 5, 5, 3, 'PB', ''],
  ['8', 'Control de acceso con lectura de matrícula', 5, 6, 3, 'PB', 'Fase 8 · Control de acceso'],
  ['8.1', 'Integración con el lector óptico', 5, 4, 3, 'DM', ''],
  ['9', 'Seguridad, copias de seguridad y monitorización', 5, 5, 3, 'PB', 'Fase 9 · Seguridad'],
  ['10', 'Pruebas, documentación y manual de usuario', 6, 5, 3, 'BS', 'Fase 10 · Validación'],
  ['11', 'Exposición oral y entrega final', 6, 3, 3, 'PB', 'Fase 11 · Entrega'],
];

const ROLE_COLORS = {
  PB: '#1A4E89',
  DM: '#7D3C98',
  BS: '#117864',
};

const ROLE_NAMES = {
  PB: 'Pere Brau',
  DM: 'Dhruva Mehta',
  BS: 'Boubacar Seck',
};

const prioClass = { 1: 'p1', 2: 'p2', 3: 'p3' };
const prioName = { 1: 'Crítica', 2: 'Alta', 3: 'Media' };

const totalUnits = 10; // 5 semanas x 2 unidades de rejilla

function ganttHtml({ soloFases = false } = {}) {
  const lista = soloFases ? TASKS.filter(([id]) => !id.includes('.')) : TASKS;
  const rows = lista.map(([id, name, start, dur, prio, role, group]) => {
    const isGroup = !id.includes('.');
    const left = (start / totalUnits) * 100;
    const width = (dur / totalUnits) * 100;
    const color = ROLE_COLORS[role];
    const cls = [
      isGroup ? 'row group' : 'row task',
      prioClass[prio],
    ].join(' ');
    const bar = isGroup
      ? `<div class="bar" style="left:${left}%;width:${width}%;background:${color};"></div>`
      : `<div class="bar" style="left:${left}%;width:${width}%;background:${color};opacity:.72;"></div>`;
    return `<tr class="${cls}">
      <td class="num">${id}</td>
      <td class="name">${name}${group ? ` <span class="phase">${group}</span>` : ''}</td>
      <td class="prio" title="Prioridad ${prioName[prio]}">P${prio}</td>
      <td class="role"><span class="chip" style="background:${color}">${role}</span></td>
      <td class="chart">${bar}</td>
    </tr>`;
  }).join('\n');

  return `<table class="gantt">
    <thead>
      <tr><th class="num"></th><th class="name">Tarea</th><th class="prio">Prio.</th><th class="role">Rol</th>
      <th class="chart"><div class="weeks">${WEEKS.map((w) => `<span>${WEEK_LABELS[w]}</span>`).join('')}</div></th></tr>
    </thead>
    <tbody>${rows}</tbody>
  </table>`;
}

export { ganttHtml, ROLE_COLORS, ROLE_NAMES, prioName };

if (process.argv[1] && process.argv[1].endsWith('gantt.mjs')) {
  mkdirSync(OUT_DIR, { recursive: true });
  writeFileSync(`${OUT_DIR}/gantt_fragment.html`, ganttHtml());
  console.log('gantt fragment written');
}
