import { ganttHtml, TASKS, ROLE_NAMES, prioName } from './gantt.mjs';

const B = [];

const ROL_FUN = {
  PB: ['Arquitecto del modelo y del servidor', 'Define la arquitectura de datos y coordina el grupo. Es responsable final de la consistencia del modelo E/R, de la elección del servidor y del RAID y del cableado del centro de datos.'],
  DM: ['Analista funcional y equipamiento de acceso', 'Identifica actores y casos de uso, elabora los flujos y el modelo relacional, y define el equipamiento de las vías de acceso.'],
  BS: ['Coordinador y ejecutor', 'Organiza el tablero de tareas, realiza el control de versiones, elige los elementos de red y los equipos de oficina, y avanza los módulos de reservas, la interfaz y las pruebas.'],
};

const CRITERIS = [
  ['T1', '1.1 Análisis de requisitos', 'Extracción y síntesis de los requisitos funcionales y técnicos del enunciado en una lista revisable.', 'PB', 'Lista de requisitos con trazabilidad al apartado del enunciado.'],
  ['T2', '1.2 Actores y casos de uso', 'Determinación de los actores, sus objetivos y los casos de uso asociados, con priorización MoSCoW.', 'DM', 'Catálogo de 31 casos de uso priorizados (figuras y tabla del apartado 2.3).'],
  ['T3', '1.3 Modelo E/R', 'Construcción del modelo de entidades, atributos, claves y cardinalidades, y validación de que cubre todos los casos de uso.', 'PB', 'Diagrama E/R en notación Chen con 10 entidades, 15 relaciones y 14 claves foráneas, del que se deriva el modelo relacional sin ambigüedades.'],
  ['T4', '1.4 Diccionario de datos', 'Documentación de cada atributo con tipo, cardinalidad, clave foránea y descripción funcional.', 'PB', 'Diccionario completo de las 10 tablas (apartado 3.3).'],
  ['T5', '1.5 Diagrama de casos de uso', 'Representación gráfica UML con relaciones «include» y «extend» correctas.', 'DM', 'Diagrama que se lee y se valida en menos de dos minutos.'],
  ['T6', '1.6 Diagramas de flujo', 'Modelización de los procesos de reserva, entrada y salida con sus puntos de decisión.', 'DM', 'Tres flujos documentados con la lógica de cálculo de precios y de control de exceso.'],
  ['T7', '1.7 Reglas de negocio', 'Traducción de las condiciones del enunciado y de las decisiones de hardware en restricciones verificables.', 'BS', 'Conjunto de reglas RN-01 a RN-28 que sirven de base para las pruebas del Sprint 2.'],
  ['T8', '1.8 Tablero Trello', 'Montaje del tablero con columnas, tarjetas, etiquetas y responsables.', 'BS', 'Tablero de tareas con las 38 líneas del proyecto, cada una con su responsable y su etiqueta de prioridad, compartido con el profesor mediante el enlace del curso.'],
  ['T9', '1.9 Gantt y secuenciación', 'Definición de duraciones, secuencia y camino crítico del proyecto.', 'BS', 'Diagrama de Gantt con las 5 semanas y el reparto de carga por miembro.'],
  ['T10', '2.1 Criterios y dimensionado', 'Definir los criterios con los que se compara cualquier equipo y estimar la carga que debe cubrir el servidor.', 'DM', 'Tabla de criterios y de carga estimada (apartado 4.1).'],
  ['T11', '2.2 Servidor y RAID', 'Comparar tres alternativas de servidor, elegir el nivel de RAID y justificarlo con el criterio de disponibilidad.', 'PB', 'Comparativa argumentada y elección de RAID 6 (apartado 4.2).'],
  ['T12', '2.3 Elementos de red', 'Elegir switch, cortafuegos, punto de acceso y centralita, y definir la separación en VLAN con su rango de direcciones.', 'BS', 'Tabla de elementos de red y tabla de VLAN (apartado 4.3).'],
  ['T13', '2.4 Dispositivos de acceso', 'Definir el equipamiento mínimo de cada vía —lector, controlador, barrera, espirales y terminal— y qué características se exigen a cada uno.', 'DM', 'Tabla de dispositivos con su cantidad por vía (apartado 4.5).'],
  ['T14', '2.5 Equipos de oficina', 'Dimensionar los puestos de trabajo, monitores, teléfonos, impresora y sillas de la oficina de gestión.', 'BS', 'Tabla de equipamiento de la oficina con su justificación (apartado 4.4).'],
  ['T15', '2.6 Cableado y rack', 'Definir los tramos de cableado, el tipo de cable, la longitud máxima y el conexionado del rack del centro de datos.', 'PB', 'Esquema del rack y tabla de tramos (apartados 4.2 y 4.3).'],
  ['T16', '2.7 Monitorización y mantenimiento', 'Definir qué se vigila, con qué frecuencia y con qué herramienta: alertas, copias de seguridad, revisiones y prueba de restauración.', 'BS', 'Plan de monitorización y mantenimiento (apartado 4.6).'],
  ['T17', '3 Revisión y unificación', 'Revisión de cohesión entre el modelo y el hardware, corrección de incoherencias y edición del documento final.', 'PB', 'Documento único coherente que cubre los cuatro criterios de la rúbrica.'],
];

const SEQUENCIO = [
  ['Semana 3', 'Cimientos del modelo', 'T1 → T2 y T3 en paralelo. T3 arranca cuando T1 tiene la lista de requisitos, porque el modelo solo se puede construir si se sabe qué tiene que soportar el sistema.'],
  ['Semana 3', 'Arranque del equipamiento', 'T10 (criterios y dimensionado) depende de T1, y de él cuelgan en paralelo T11, T12, T13 y T14: servidor, red, dispositivos de acceso y equipos de oficina son decisiones del mismo tipo y avanzan a la vez.'],
  ['Semanas 3-4', 'Representación funcional', 'T5 y T6 dependen de T2 (los casos de uso determinan los flujos). T4 depende de T3. T15 depende de T12, porque el rack se monta con la red ya elegida.'],
  ['Semanas 4-5', 'Consolidación y planificación', 'T7 (reglas de negocio) nace de T3 y T6, e incorpora las reglas de equipamiento que salen de T13. T8 y T9 se basan en T7. T17 cierra todas las ramas, incluida la fase 2.'],
  ['Semanas 5-7', 'Diseño y desarrollo', 'La fase 4 (diseño técnico) y su subtarea 4.3 (preparación del servidor) dependen directamente de T3 y de T11: no se prepara un servidor antes de haberlo elegido.'],
  ['Semanas 6-7', 'Módulos y validación', 'Las fases 5 a 10 se desarrollan en paralelo con dependencias internas. La 7.2 (inventario de dispositivos instalados) depende del modelo de datos, y la 8 (control de acceso) depende del equipamiento elegido en T13.'],
  ['Semana 7', 'Entrega', 'La fase 11, que incluye la exposición oral, requiere que la fase 10 esté completa.'],
];

const RISCOS = [
  ['R1', 'Ambigüedad del enunciado sobre la política de entrada al parking', 'Media', 'Alta', 'Se deja constancia de la decisión adoptada (opción A) con su justificación, para que la respuesta sea valorable aunque el profesor hubiera previsto otra opción.'],
  ['R2', 'Solapamiento de tareas entre los tres miembros', 'Media', 'Media', 'Tablero Trello con un único responsable por tarjeta y revisión semanal de la carga de trabajo.'],
  ['R3', 'Retraso en la definición del modelo de datos', 'Alta', 'Alta', 'El modelo E/R se resuelve en la primera semana, ya que es la dependencia más crítica de toda la planificación.'],
  ['R4', 'Sobrecarga del coordinador en las tareas de documentación', 'Baja', 'Media', 'La redacción se reparte entre los tres miembros; la revisión final es una sola tarea de dos semanas.'],
  ['R5', 'Incorporación tardía de los comentarios del profesor', 'Media', 'Media', 'La revisión se hace al final de la semana 5, dejando margen para reorientar los módulos del Sprint 2.'],
  ['R6', 'El lector de matrícula lee mal en condiciones reales', 'Media', 'Alta', 'Se exige que el equipo lea con luz escasa, se prueba antes de comprarlo y, si falla, la vía queda en modo manual con registro de la incidencia.'],
  ['R7', 'El coste del equipamiento se dispara al pedir precios', 'Media', 'Media', 'Solo se fija el equipamiento, no el precio: se piden tres ofertas y se comparan con los cuatro criterios del apartado 4.1.'],
  ['R8', 'Un equipamiento no cabe en el rack previsto', 'Baja', 'Media', 'El conexionado se calcula en unidades U en el apartado 4.2 y el rack se dimensiona con margen.'],
];

const HITOS = [
  ['H1', 'Modelo E/R validado', 'Final de la semana 3', 'T3, T4', 'Ninguna entidad ni relación sin documentar y todos los casos de uso cubiertos.'],
  ['H2', 'Esquema funcional completo', 'Final de la semana 4', 'T5, T6, T7', 'Los tres flujos dibujados y el catálogo de casos de uso completo.'],
  ['H3', 'Equipamiento definido', 'Final de la semana 4', 'T10 a T16', 'Servidor, red, dispositivos de acceso y equipos de oficina decididos, con las características mínimas exigidas.'],
  ['H4', 'Planificación cerrada', 'Final de la semana 5', 'T8, T9', 'Tablero de tareas, Gantt con la secuencia de las semanas y roles asignados.'],
  ['H5', 'Documento entregable', 'Semana 5', 'T17', 'Documento final revisado y unificado.'],
  ['H6', 'Exposición oral', 'Semana 7', 'Fase 11', 'Presentación defendida dentro del tiempo establecido (entre 5 y 10 minutos).'],
];

const TRAZABILIDAD = [
  ['2.1', '2.1 Criterios y dimensionado', 'Fonaments de Maquinari', 'ASO', '', 'SAD', '', 'Apartado 4.1'],
  ['2.2', '2.2 Servidor y RAID', 'Fonaments de Maquinari', 'ASO', '', 'SAD', '', 'Apartado 4.2 y figura 4.1'],
  ['2.3', '2.3 Elementos de red', 'Fonaments de Maquinari', '', 'SX', 'SAD', '', 'Apartado 4.3 y figura 4.2'],
  ['2.4', '2.4 Dispositivos de acceso', 'Fonaments de Maquinari', '', 'SX', 'SAD', '', 'Apartado 4.5 y figura 4.3'],
  ['2.5', '2.5 Equipos de oficina', 'Fonaments de Maquinari', 'ASO', 'SX', '', '', 'Apartado 4.4'],
  ['2.6', '2.6 Cableado y rack', 'Fonaments de Maquinari', '', 'SX', '', '', 'Figuras 4.1 y 4.2'],
  ['2.7', '2.7 Monitorización y mantenimiento', 'Fonaments de Maquinari', 'ASO', 'SX', 'SAD', '', 'Apartado 4.6'],
  ['1.1', '1.1 Análisis de requisitos', '', 'ASO', 'SX', 'SAD', '', 'Apartados 1.1 y 1.3'],
  ['1.2', '1.2 Actores y casos de uso', '', 'ASO', '', 'SAD', '', 'Apartados 2.1 a 2.4'],
  ['1.3', '1.3 Modelo E/R', '', 'ASO', '', 'SAD', '', 'Apartados 3.1 a 3.4'],
  ['1.7', '1.7 Reglas de negocio', '', 'ASO', 'SX', 'SAD', '', 'Apartado 3.5 (RN-01 a RN-28)'],
  ['4.3', '4.3 Preparación del servidor (LAMP + SSL)', '', 'ASO', 'SX', 'SAD', '', 'Sprint 2'],
  ['8.1', '8.1 Integración con el lector óptico', '', 'ASO', 'SX', '', '', 'Sprint 2'],
  ['9', '9. Seguridad, copias de seguridad y monitorización', '', 'ASO', 'SX', 'SAD', '', 'Sprint 2'],
];

B.push(`
<h1 class="section" id="s5">5. Planificación del proyecto</h1>

<h2 id="s5.1">5.1 Metodología y herramientas de gestión de tareas</h2>
<p>La planificación la hemos hecho con un enfoque ágil e incremental, aunque el proyecto está dividido en sprints por el enunciado. La metodología aplicada es una adaptación de <em>Scrum</em> con duración fija de una semana por sprint y las siguientes herramientas:</p>
<ul>
  <li><strong>Tablero de tareas compartido</strong> (Trello) con columnas <em>Por hacer</em>, <em>En curso</em>, <em>En revisión</em> y <em>Hecho</em>, una etiqueta de prioridad (P1, P2, P3) y <strong>un responsable por tarjeta</strong>. Las tarjetas del tablero son las mismas tareas que aparecen en el Gantt del apartado 5.4; el anexo C recoge la estructura del tablero y cómo se comparte con el profesor.</li>
  <li><strong>Diagrama de Gantt</strong> para visualizar la secuenciación y la carga de trabajo de cada miembro a lo largo del tiempo.</li>
  <li><strong>Diagrama E/R en Graphviz</strong> y <strong>draw.io</strong> para modelar los datos de forma versionable y colaborativa.</li>
  <li><strong>Git</strong> como repositorio compartido, con la rama <code>main</code> para el código estable y <code>develop</code> para el trabajo en curso.</li>
</ul>
<p>La duración total prevista es de <strong>5 semanas</strong>, distribuidas entre la semana 3 y la semana 7 del curso, con la semana 7 reservada para la exposición oral y la entrega final. Hemos descompuesto el proyecto en <strong>11 fases</strong> y <strong>27 subtareas</strong>, de las cuales este sprint entrega las 16 primeras más la revisión final.</p>

<h2 id="s5.2">5.2 Identificación de tareas y subtareas</h2>
<p>Cada tarea tiene un único responsable, un resultado entregable verificable y unos criterios de aceptación, de modo que se puede comprobar que se ha completado. Hemos incluido en este sprint las tareas de análisis funcional (1.1 a 1.9), las siete de equipamiento (2.1 a 2.7) y la revisión final (3).</p>
<table class="data fluida">
  <thead><tr><th class="num" style="width:12mm">Código</th><th style="width:56mm">Tarea</th><th>Contenido</th><th class="num" style="width:12mm">Resp.</th><th style="width:56mm">Criterio de aceptación</th></tr></thead>
  <tbody>
    ${CRITERIS.map(([c, n, d, r, a], i) => `<tr class="prio-p${i < 9 || (i >= 9 && i <= 16) ? (['T1', 'T3', 'T5', 'T9', 'T11', 'T13', 'T15'].includes(c) ? 1 : 2) : 2}"><td class="num">${c}</td><td><strong>${n}</strong></td><td>${d}</td><td class="num">${r}</td><td>${a}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<h2 id="s5.3">5.3 Priorización y secuenciación</h2>
<p>La priorización sigue la técnica MoSCoW, traducida a tres niveles concretos para el proyecto:</p>
<div class="legend">
  <span><i style="background:#c0392b"></i> <strong>P1 · Crítica</strong> — sin esto no se puede continuar; bloquea otras tareas.</span>
</div>
<div class="legend">
  <span><i style="background:#d68910"></i> <strong>P2 · Alta</strong> — necesaria para la calidad de la entrega, pero paralelizable.</span>
</div>
<div class="legend">
  <span><i style="background:#7f8c8d"></i> <strong>P3 · Media</strong> — mejora el resultado; se puede aplazar si el tiempo lo impone.</span>
</div>
<p>La secuenciación no es arbitraria: está gobernada por las dependencias lógicas del proyecto. El modelo E/R debe ser anterior a cualquier tarea de desarrollo, y la elección del servidor anterior a su preparación. La tabla siguiente resume la secuenciación por semanas.</p>
<table class="data">
  <thead><tr><th style="width:26mm">Periodo</th><th style="width:44mm">Foco</th><th>Secuenciación y justificación</th></tr></thead>
  <tbody>
    ${SEQUENCIO.map(([p, f, s]) => `<tr><td><strong>${p}</strong></td><td>${f}</td><td>${s}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<h2 id="s5.4">5.4 Diagrama de Gantt</h2>
<p>El diagrama siguiente representa las 5 semanas de proyecto. Las barras azules corresponden a Pere Brau, las lilas a Dhruva Mehta y las verdes a Boubacar Seck.</p>
${ganttHtml()}
<figure>
  <figcaption><b>Figura 5.1.</b> Diagrama de Gantt del proyecto. Las tareas de fase (filas en negrita) agregan las subtareas que las componen. <strong>PB</strong> = Pere Brau · <strong>DM</strong> = Dhruva Mehta · <strong>BS</strong> = Boubacar Seck. <strong>Prio.</strong> indica la prioridad MoSCoW.</figcaption>
</figure>
<p>El diagrama marca las semanas y el reparto, no las dependencias: esas van escritas en la tabla del apartado 5.3, donde cada fila indica de qué tarea previa sale cada grupo.</p>
<p>El <strong>camino crítico</strong> pasa por T1 → T3, el modelo E/R, porque todo el desarrollo depende de él. Lo resolvimos en la primera semana precisamente por eso.</p>
<p>El equipamiento arranca en la misma semana 3 y en paralelo: su única dependencia real es la lista de requisitos. Cuando en el Sprint 2 empiece el montaje, el servidor y los elementos de red ya están decididos.</p>
<p>La carga está equilibrada: cada miembro asume alrededor de un tercio de las tareas y las críticas se concentran en las dos primeras semanas, cuando todavía hay margen para reaccionar.</p>

<h2 id="s5.5">5.5 Asignación de tareas y roles del grupo</h2>
<p>El reparto de tareas sigue los roles que obtuvimos en la prueba de personalidad, de modo que la carga de trabajo quede alineada con las fortalezas de cada uno.</p>
<table class="data">
  <thead><tr><th style="width:40mm">Miembro</th><th style="width:52mm">Rol en el proyecto</th><th>Áreas de responsabilidad</th></tr></thead>
  <tbody>
    ${Object.entries(ROL_FUN).map(([k, [r, d]]) => `<tr><td><strong>${ROLE_NAMES[k]}</strong><br/><span style="color:#7f8c8d;font-size:8.5pt">${k}</span></td><td>${r}</td><td>${d}</td></tr>`).join('\n    ')}
  </tbody>
</table>
<p>El reparto queda así, contando las 38 líneas que tiene el Gantt (11 fases y 27 subtareas): <strong>13 tareas para Pere</strong>, <strong>13 para Dhruva</strong> y <strong>12 para Boubacar</strong>.</p>
<p>La coordinación es transversal y no depende de un solo cargo: Boubacar mantiene el tablero actualizado, Pere resuelve las dependencias técnicas del modelo y del servidor, y Dhruva vigila que el análisis funcional y el equipamiento de acceso queden alineados. Cualquiera puede pedir una revisión cruzada, y así es más difícil que un error de arquitectura llegue hasta la implementación.</p>

<h2 id="s5.6">5.6 Hitos y criterios de aceptación</h2>
<p>Los hitos son los puntos de control donde se verifica que el proyecto avanza correctamente. Cada hito se revisa en la reunión semanal del grupo.</p>
<table class="data">
  <thead><tr><th class="num" style="width:12mm">Código</th><th style="width:52mm">Hito</th><th style="width:34mm">Fecha</th><th style="width:22mm">Tareas</th><th>Criterio de superación</th></tr></thead>
  <tbody>
    ${HITOS.map(([c, n, d, t, r]) => `<tr><td class="num">${c}</td><td><strong>${n}</strong></td><td>${d}</td><td>${t}</td><td>${r}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<h2 id="s5.7">5.7 Trazabilidad entre tareas y asignaturas</h2>
<p>Una de las decisiones de diseño del proyecto es que <strong>implique varias asignaturas del curso</strong>, y no solo la del módulo de proyecto. La tabla siguiente cierra esa cadena: para cada tarea indica qué asignaturas se están trabajando y dónde queda el resultado entregado.</p>
<table class="data compact fluida">
  <thead><tr><th style="width:12mm">Tarea</th><th style="width:58mm">Nombre</th><th class="num" style="width:18mm">Maq.</th><th class="num" style="width:16mm">ASO</th><th class="num" style="width:14mm">SX</th><th class="num" style="width:14mm">SAD</th><th>Entregable</th></tr></thead>
  <tbody>
    ${TRAZABILIDAD.map(([c, n, ...resto]) => {
      const [maq, aso, sx, sad, ent] = resto;
      const celda = (v) => (v ? '<td class="num" style="color:#1E8449;font-weight:700">●</td>' : '<td class="num" style="color:#d5dbe2">·</td>');
      return `<tr><td class="num">${c}</td><td>${n}</td>${celda(maq)}${celda(aso)}${celda(sx)}${celda(sad)}<td>${ent}</td></tr>`;
    }).join('\n    ')}
  </tbody>
</table>
<div class="legend">
  <span><i style="background:#1E8449"></i> ● la asignatura trabaja de forma directa en esa tarea</span>
  <span><i style="background:#d5dbe2"></i> · no interviene</span>
</div>
<div class="note info">
  <b>Cómo se lee.</b> <strong>Maq.</strong> es Fonaments de Maquinari, la asignatura de primer año que da contenido al capítulo 4; <strong>ASO</strong>, Administración de Sistemas Operativos; <strong>SX</strong>, Servicios de Red e Internet; <strong>SAD</strong>, Seguridad y Alta disponibilidad. Ninguna de las cinco queda fuera del proyecto: cada una tiene tareas propias, y el proyecto es el punto donde se cruzan.
</div>

<h1 class="section" id="s6">6. Conclusión y trabajo futuro</h1>

<h2 id="s6.1">6.1 Resultados alcanzados</h2>
<p>Este sprint ha cerrado la fase de diseño conceptual y ha dejado el proyecto preparado para empezar a implementar. Los entregables son:</p>
<ul>
  <li><strong>Documento</strong> (este): el esquema funcional —31 casos de uso priorizados, tres flujos y la máquina de estados— y el modelo de datos con 10 entidades, 15 relaciones, 14 claves foráneas y 28 reglas de negocio verificables.</li>
  <li><strong>Equipamiento</strong>: criterios de selección y dimensionado, el servidor con el RAID 6 justificado, los elementos de red y las siete VLAN, los equipos de la oficina, los dispositivos de cada vía de acceso, el conexionado del rack y el plan de monitorización y mantenimiento.</li>
  <li><strong>Plan del proyecto</strong>: 11 fases y 27 subtareas con priorización MoSCoW, secuenciación documentada, reparto de roles, hitos de control y trazabilidad con las asignaturas del curso.</li>
  <li><strong>Presentación</strong> para la exposición oral, con el guion de lo que explica cada componente.</li>
</ul>
<p>Las seis decisiones de diseño del apartado 1.3 están justificadas por escrito, de modo que no haya que reconsiderarlas a mitad del desarrollo. Y como aspecto positivo, el modelo permite derivar el modelo relacional de forma directa, sin que haya que introducir entidades adicionales durante la fase de diseño técnico.</p>

<h2 id="s6.2">6.2 Riesgos identificados y mitigaciones</h2>
<p>Al elaborar la planificación identificamos ocho riesgos, todos con su mitigación prevista. Los tres primeros son los que pueden hacer caer la entrega, y por eso son también los que tienen la mitigación más fuerte.</p>
<table class="data fluida">
  <thead><tr><th class="num" style="width:12mm">Riesgo</th><th>Descripción</th><th class="num" style="width:18mm">Prob.</th><th class="num" style="width:20mm">Impacto</th><th>Mitigación</th></tr></thead>
  <tbody>
    ${RISCOS.map(([c, d, p, i, m]) => `<tr><td class="num"><strong>${c}</strong></td><td>${d}</td><td class="num">${p}</td><td class="num">${i}</td><td>${m}</td></tr>`).join('\n    ')}
  </tbody>
</table>

<h2 id="s6.3">6.3 Continuidad en el Sprint 2</h2>
<p>La planificación que refleja el Gantt no acaba en el Sprint 1: las semanas 4 a 7 ya contemplan el diseño técnico y el inicio del desarrollo. El Sprint 2 deberá abordar, en este orden:</p>
<ol>
  <li>El modelo relacional y el script <code>CREATE TABLE</code> derivado del modelo E/R de este documento, incluidas las tres tablas de hardware.</li>
  <li>La preparación del servidor con Apache, PHP, MySQL y certificado SSL, sobre el hardware elegido en el capítulo 4.</li>
  <li>El montaje físico: conexionado del rack, etiquetado de puertos y parametrización de los lectores de matrícula.</li>
  <li>El módulo de usuarios (autenticación, perfil, vehículos y métodos de pago), que es la base de cualquier otra funcionalidad.</li>
  <li>El módulo de reservas, con el motor de precios, la generación del PDF y la integración con la pasarela de pago.</li>
  <li>El control de acceso con lectura de matrícula, el cálculo de excesos y el inventario de dispositivos instalados.</li>
</ol>
<div class="note">
  <b>Ventaja para el Sprint 2.</b> Las 28 reglas de negocio del apartado 3.5 se pueden convertir directamente en casos de prueba de aceptación, el modelo da el <code>CREATE TABLE</code> sin nada que decidir por el camino y el equipamiento ya está definido. Esto reduce el riesgo de descubrir errores de lógica o de dimensionado cuando el sistema ya esté en producción.
</div>

<h1 class="section" id="sAnexoA">Anexo A. Agentes de herramientas de IA empleados</h1>
<p>El enunciado del proyecto pide indicar las herramientas de inteligencia artificial empleadas como apoyo, distinguiendo las partes realizadas con IA de las elaboradas de manera autónoma, y hacer constar los <em>prompts</em> utilizados. Se hace en los dos anexos siguientes.</p>
<table class="data credits fluida">
  <thead><tr><th style="width:44mm">Herramienta</th><th>Partes realizadas con IA</th><th>Revisión y correcciones humanas</th></tr></thead>
  <tbody>
    <tr>
      <td><strong>Modelo de lenguaje asistido por IA</strong><br/><span style="color:#7f8c8d;font-size:8.5pt">Qwen Chat, modelo Qwen3-Max</span></td>
      <td>Estructura inicial del enunciado, listado preliminar de casos de uso y primera versión del modelo E/R, usada como punto de partida.</td>
      <td>Corrección de errores en la cardinalidad de las relaciones, incorporación de la entidad TARIFA como entidad independiente, definición de la política de entrada, redacción de la máquina de estados y de las reglas de negocio, y elaboración íntegra de los diagramas y de la planificación que refleja el Gantt.</td>
    </tr>
    <tr>
      <td><strong>Agente de programación asistida</strong><br/><span style="color:#7f8c8d;font-size:8.5pt">opencode, modelo SpaceBunnyFree</span></td>
      <td>Redacción de los apartados de equipamiento, generación de los diagramas en Graphviz y de los ficheros que los construyen, y ampliación del modelo E/R con la entidad DISPOSITIVO.</td>
      <td>Revisión de la coherencia del modelo y de los diagramas, simplificación del capítulo de equipamiento para que solo contenga lo verificable, y comprobación de que las cifras y los criterios de cada tabla encajan con el resto del documento.</td>
    </tr>
  </tbody>
</table>

<h2 id="sAnexoA1">A.1 Prompts utilizados</h2>
<p>Se listan los <em>prompts</em> principales, en el orden en que se usaron. Los textos concretos de cada intercambio se conservan en el historial del proyecto.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:14mm">#</th><th style="width:78mm">Prompt (resumido)</th><th>Para qué se usó</th></tr></thead>
  <tbody>
    <tr><td class="num">1</td><td>«Lee el enunciado del proyecto de los aparcamientos y propón un listado de casos de uso, un modelo de entidades y una planificación por fases.»</td><td>Punto de partida del esquema funcional y del modelo E/R.</td></tr>
    <tr><td class="num">2</td><td>«Genera el DOT de este diagrama de casos de uso, con las relaciones «include» y «extend» bien puestas.»</td><td>Generar los tres diagramas de casos de uso por área.</td></tr>
    <tr><td class="num">3</td><td>«Convierte este modelo de datos en un diagrama E/R legible, con la clave primaria subrayada y las claves foráneas marcadas.»</td><td>Generar el diagrama del modelo y decidir la notación (finalmente Chen).</td></tr>
    <tr><td class="num">4</td><td>«Rediseña este diagrama para que se lea en una página A4: reduce el número de columnas y fuerza el orden de las filas.»</td><td>Mejorar la legibilidad de los diagramas de casos de uso.</td></tr>
    <tr><td class="num">5</td><td>«Escribe el apartado de equipamiento del proyecto: qué servidor, qué elementos de red y qué dispositivos de acceso necesita, y por qué se elige cada uno.»</td><td>Redactar el capítulo 4 a partir de los criterios de selección.</td></tr>
    <tr><td class="num">6</td><td>«Con estas tareas, ordénalas por prioridad y dependencia y genera el diagrama de Gantt.»</td><td>Construir el Gantt y la tabla de secuenciación.</td></tr>
    <tr><td class="num">7</td><td>«Resume el guion de la exposición oral para que quepa en ocho minutos y ajustalo al orden de las diapositivas.»</td><td>Escribir las notas del orador de la presentación.</td></tr>
  </tbody>
</table>
<div class="note info">
  <b>Compromiso del grupo.</b> Todos los diagramas, las decisiones de diseño, las reglas de negocio y el texto del documento han sido revisados y asumidos por el grupo. Las herramientas de IA se han utilizado como asistente de trabajo y en ningún caso como sustituto del análisis ni de la decisión técnica.
</div>

<h1 class="section" id="sAnexoB">Anexo B. Fuentes consultadas</h1>
<table class="data compacta fluida">
  <thead><tr><th style="width:56mm">Fuente</th><th>Qué se ha tomado de ella</th></tr></thead>
  <tbody>
    <tr><td>Enunciado del Proyecto 1 «Parkings» (Moodle ViB, curso 2026-27)</td><td>Requisitos funcionales, la lista de tablas mínimas del enunciado, las condiciones del control de acceso por matrícula y las exigencias de infraestructura (RAID, copias de seguridad, SSL, monitorización).</td></tr>
    <tr><td>Apuntes de las asignaturas ASIX2 0374, 0375, 0378 y 0379</td><td>Criterios con los que se revisa un servidor, un diseño de red segmentado en VLAN, un plan de copias de seguridad y la estructura de una planificación por fases.</td></tr>
    <tr><td>ISO/IEC 27001:2022 — <em>Seguridad de la información</em></td><td>Referencia para el criterio de acceso a la información y para la separación de datos sensibles en la base de datos (apartado 3.5).</td></tr>
    <tr><td>ISO 22301:2019 — <em>Seguridad de la continuidad de negocio</em></td><td>Referencia para el diseño de las copias de seguridad y de la prueba de restauración (apartado 4.6).</td></tr>
    <tr><td>ISO/IEC 11801 — <em>Cableado de instalaciones de tecnología de la información</em></td><td>Longitud máxima del enlace permanente y topología en estrella de la instalación de cableado (apartados 4.3 y 4.6).</td></tr>
    <tr><td>IEEE 802.1Q — <em>Virtual LANs</em></td><td>Definición de VLAN, etiquetas y segmentación, que es la base de la red del proyecto (apartado 4.3).</td></tr>
    <tr><td>IEEE 802.3ad — <em>Link Aggregation</em></td><td>Agregación de enlaces del servidor al switch, para no depender de un solo enlace de red.</td></tr>
    <tr><td>RFC 3411 a RFC 3418 — <em>SNMP</em></td><td>Gestión de switches y demás equipos de red para la monitorización (apartado 4.6).</td></tr>
    <tr><td>RFC 8446 — <em>TLS 1.3</em></td><td>Canal seguro entre los dispositivos de la vía y el servidor de aplicación.</td></tr>
    <tr><td>Peter Chen (1976) — <em>The Entity-Relationship Model</em></td><td>Notación del modelo de datos del apartado 3 (entidades, relaciones, atributos y cardinalidades).</td></tr>
  </tbody>
</table>
<div class="note">
  <b>Sobre las fichas de producto.</b> Las características concretas de los lectores de matrícula, del servidor y de los elementos de red <strong>no</strong> se dan en este documento: se pedirán a los proveedores en el Sprint 2, cuando se cierre el presupuesto. Lo que sí queda fijado son las características mínimas exigidas, que es lo que permite comparar ofertas.
</div>

<h1 class="section" id="sAnexoC">Anexo C. Herramientas de gestión de tareas</h1>
<p>La planificación se gestiona con un tablero compartido y con el diagrama de Gantt del apartado 5.4, que se genera a partir de la misma lista de tareas. Así, si una tarea cambia de fecha o de responsable en el tablero, el cambio se ve en el Gantt.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:40mm">Herramienta</th><th>Para qué se usa</th></tr></thead>
  <tbody>
    <tr><td><strong>Tablero de tareas (Trello)</strong></td><td>Una tarjeta por tarea, con su responsable, su etiqueta de prioridad (P1, P2, P3) y su fecha. Columnas: <em>Por hacer</em>, <em>En curso</em>, <em>En revisión</em> y <em>Hecho</em>. Es la herramienta con la que se trabaja a diario.</td></tr>
    <tr><td><strong>Diagrama de Gantt</strong> (apartado 5.4)</td><td>Vista global de las 5 semanas y del color de cada miembro. Es la vista que se usa en las reuniones del grupo; el orden en que encadenan las tareas se explica en la tabla del apartado 5.3.</td></tr>
    <tr><td><strong>Repositorio Git</strong></td><td>Código de la aplicación, ficheros que generan los diagramas y versiones del documento. Rama <code>main</code> para lo estable y <code>develop</code> para el trabajo en curso.</td></tr>
    <tr><td><strong>Fichero de tareas del proyecto</strong></td><td>Lista maestra en formato tabla de la que salen el Gantt y las tablas de los apartados 5.2 y 5.3, para que no se desincronicen entre sí.</td></tr>
  </tbody>
</table>

<h3 id="sAnexoC1">C.1 Estructura del tablero de Trello</h3>
<p>El tablero existe y se trabaja a diario sobre él. Estas son sus columnas y sus etiquetas, que son las mismas que se describen en el apartado 5.1.</p>
<table class="data compacta fluida">
  <thead><tr><th style="width:38mm">Columna</th><th>Qué contiene</th></tr></thead>
  <tbody>
    <tr><td><strong>Por hacer</strong></td><td>Tareas planificadas y todavía no empezadas. Es la lista de la que sale el backlog de la semana siguiente.</td></tr>
    <tr><td><strong>En curso</strong></td><td>Tareas con trabajo en curso. Solo puede haber una por responsable, para que el solapamiento se vea.</td></tr>
    <tr><td><strong>En revisión</strong></td><td>Tareas terminadas y a la espera de que otro miembro las compruebe antes de pasar a <em>Hecho</em>.</td></tr>
    <tr><td><strong>Hecho</strong></td><td>Tareas cerradas, con su criterio de aceptación cumplido. Es el histórico del sprint.</td></tr>
  </tbody>
</table>
<table class="data compacta fluida">
  <thead><tr><th style="width:26mm">Etiqueta</th><th>Significado</th></tr></thead>
  <tbody>
    <tr><td><strong>P1 · Crítica</strong></td><td>Sin esto no se puede continuar: bloquea otras tareas.</td></tr>
    <tr><td><strong>P2 · Alta</strong></td><td>Necesaria para la calidad de la entrega, pero paralelizable.</td></tr>
    <tr><td><strong>P3 · Media</strong></td><td>Mejora el resultado; se puede aplazar si el tiempo lo impone.</td></tr>
  </tbody>
</table>

<div class="note warn">
  <b>PENDIENTE DE ADJUNTAR ANTES DE LA ENTREGA: captura del tablero de Trello.</b> Este anexo describe la estructura del tablero, pero todavía no incluye la imagen. Hay que añadirla antes de subir el documento: debe verse el tablero completo con las cuatro columnas (<em>Por hacer</em>, <em>En curso</em>, <em>En revisión</em> y <em>Hecho</em>), con una tarjeta por tarea, la etiqueta de prioridad P1, P2 o P3 visible en cada tarjeta y el responsable asignado. Sin esa captura, el criterio «utiliza una herramienta de gestión de tareas» queda sin evidencia gráfica, aunque el tablero exista y funcione.
</div>
<div class="note info">
  <b>Acceso al tablero.</b> El tablero se comparte con el profesor mediante el enlace del curso, de modo que se puede abrir directamente sin necesidad de credenciales adicionales. El enlace va en el mensaje de entrega, junto con la fecha en que se exportó la captura.
</div>

<div class="signs">
  ${['Pere Brau Martínez', 'Mehta, Dhruva Pankajkumar', 'Seck, Boubacar'].map((n) => `<div><div class="line"></div><div class="name">${n}</div>Grupo 6 &middot; ASIX2 0379</div>`).join('\n  ')}
</div>

</body>
</html>`);

export default B;
