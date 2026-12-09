import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { ROOT } from './paths.mjs';

const css = readFileSync(join(ROOT, 'doc.css'), 'utf8');

const GRUPO = 'Grupo 6';
const MIEMBROS = [
  ['Pere Brau Martínez', 'PB', 'Arquitecto / Analista'],
  ['Mehta, Dhruva Pankajkumar', 'DM', 'Virtuoso / Explorador'],
  ['Seck, Boubacar', 'BS', 'Artista / Diplomático'],
];

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

const H = [];
H.push(`<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Sprint 1 · Sistema de Reservas de Parking para Tarragona</title>
<style>${css}</style>
</head>
<body>`);

// ================= PORTADA =================
H.push(`
<div class="cover">
  <div>
    <div class="cover-institution"><strong>Institut Vidal i Barraquer</strong> &nbsp;·&nbsp; ASIX2 0379</div>
    <h1>Sistema de Reservas<br>de Parking para Tarragona</h1>
    <div class="cover-rule"></div>
    <h2>Sprint 1 &mdash; Esquema funcional, modelo E/R, equipamiento y planificación del proyecto<br>Proyecto 1 &mdash; FASE 1 · Aplicación web de reserva de plazas</h2>
  </div>

  <dl class="cover-meta">
    <div><dt>Asignatura</dt><dd>Proyecto de administración de sistemas informáticos en red</dd></div>
    <div><dt>Grupo</dt><dd>${GRUPO}</dd></div>
    <div><dt>Entrega</dt><dd>SPRINT 1 (Proyecto1)</dd></div>
  </dl>

  <dl class="cover-meta">
    ${MIEMBROS.map(([n, r, p]) => `<div><dt>${p}</dt><dd>${n} <span style="color:#5d6d7e;font-weight:400">(${r})</span></dd></div>`).join('\n    ')}
  </dl>

  <div class="cover-foot">
    <span>Proyecto 1 &mdash; Fase 1</span>
    <span>Sprint 1 &middot; ${GRUPO}</span>
  </div>
</div>`);

// ================= ÍNDICE =================
const idx = [
  ['1', 'Introducción y alcance', [
    ['1.1', 'Contexto del proyecto'],
    ['1.2', 'Alcance del Sprint 1'],
    ['1.3', 'Decisiones de diseño que condicionan el modelo'],
    ['1.4', 'El proyecto y las asignaturas del curso'],
  ]],
  ['2', 'Esquema funcional de la aplicación', [
    ['2.1', 'Partes de la aplicación y actores del sistema'],
    ['2.2', 'Esquema funcional del sistema'],
    ['2.3', 'Casos de uso por área'],
    ['2.4', 'Catálogo de casos de uso'],
    ['2.5', 'Flujos funcionales'],
    ['2.6', 'Máquina de estados de la reserva'],
  ]],
  ['3', 'Modelo Entidad/Relación de la base de datos', [
    ['3.1', 'Diagrama E/R'],
    ['3.2', 'El equipamiento instalado en el modelo'],
    ['3.3', 'Entidades y atributos'],
    ['3.4', 'Relaciones y cardinalidades'],
    ['3.5', 'Reglas de negocio'],
  ]],
  ['4', 'Equipamiento del proyecto', [
    ['4.1', 'Criterios de selección y dimensionado'],
    ['4.2', 'El servidor y el RAID'],
    ['4.3', 'Elementos de red'],
    ['4.4', 'Equipos de los puestos de oficina'],
    ['4.5', 'Dispositivos de control de acceso'],
    ['4.6', 'Monitorización y mantenimiento'],
  ]],
  ['5', 'Planificación del proyecto', [
    ['5.1', 'Metodología y herramientas de gestión de tareas'],
    ['5.2', 'Identificación de tareas y subtareas'],
    ['5.3', 'Priorización y secuenciación'],
    ['5.4', 'Diagrama de Gantt'],
    ['5.5', 'Asignación de tareas y roles del grupo'],
    ['5.6', 'Hitos y criterios de aceptación'],
    ['5.7', 'Trazabilidad entre tareas y asignaturas'],
  ]],
  ['6', 'Conclusión y trabajo futuro', [
    ['6.1', 'Resultados alcanzados'],
    ['6.2', 'Riesgos identificados y mitigaciones'],
    ['6.3', 'Continuidad en el Sprint 2'],
  ]],
  ['Anexo A', 'Agentes de herramientas de IA empleados y prompts utilizados'],
  ['Anexo B', 'Fuentes consultadas'],
  ['Anexo C', 'Herramientas de gestión de tareas'],
];

H.push(`
<div class="toc">
  <h2>Índice</h2>
  <ol>
    ${idx.map(([n, t, subs]) => `<li><a href="#s${esc(n).replace(/ /g, '')}"><span class="num">${esc(n)}</span>${esc(t)}</a>${
      Array.isArray(subs) && subs.length ? `<ol>${subs.map(([sn, st]) => `<li><a href="#s${esc(sn)}"><span class="num">${esc(sn)}</span>${esc(st)}</a></li>`).join('')}</ol>` : ''
    }</li>`).join('\n    ')}
  </ol>
</div>`);

export default H;
