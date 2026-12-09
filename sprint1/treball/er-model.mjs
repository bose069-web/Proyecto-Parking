// Modelo E/R en estructura de datos -> genera DOT
export const ER = {
  entities: [
    { name: 'CLIENTE', x: 0, fill: '#F7F9FC', attrs: [
      ['id_cliente', 'INT', 'PK NN'],
      ['nombre', 'VARCHAR(50)', 'NN'],
      ['apellidos', 'VARCHAR(100)', 'NN'],
      ['email', 'VARCHAR(120)', 'UQ'],
      ['password_hash', 'VARCHAR(255)', 'NN'],
      ['documento_ident', 'VARCHAR(20)', 'UQ'],
      ['telefono', 'VARCHAR(15)', ''],
      ['fecha_registro', 'DATETIME', 'NN'],
      ['estado', 'ENUM(activo, inactivo)', 'NN'],
    ]},
    { name: 'VEHICULO', x: 0, fill: '#F7F9FC', attrs: [
      ['id_vehiculo', 'INT', 'PK NN'],
      ['id_cliente', 'INT', 'NN FK'],
      ['matricula', 'VARCHAR(9)', 'UQ'],
      ['marca', 'VARCHAR(50)', ''],
      ['modelo', 'VARCHAR(50)', ''],
      ['color', 'VARCHAR(30)', ''],
      ['tipo_vehiculo', 'ENUM(coche, moto, adaptado, carga)', ''],
      ['activo', 'BOOLEAN', 'NN'],
    ]},
    { name: 'PARKING', x: 2, fill: '#F7F9FC', attrs: [
      ['id_parking', 'INT', 'PK NN'],
      ['nombre', 'VARCHAR(80)', 'NN'],
      ['direccion', 'VARCHAR(150)', ''],
      ['ciudad', 'VARCHAR(50)', 'NN'],
      ['horario', 'VARCHAR(80)', ''],
      ['num_total_plazas', 'INT', ''],
      ['latitud', 'DECIMAL(10,7)', ''],
      ['longitud', 'DECIMAL(10,7)', ''],
      ['estado', 'ENUM(operativo, mantenimiento)', 'NN'],
    ]},
    { name: 'PLAZA', x: 2, fill: '#F7F9FC', attrs: [
      ['id_plaza', 'INT', 'PK NN'],
      ['id_parking', 'INT', 'NN FK'],
      ['codigo_plaza', 'VARCHAR(10)', 'NN'],
      ['planta', 'INT', ''],
      ['tipo_plaza', 'ENUM(estandar, adaptada, electrica, carga, moto)', ''],
      ['estado', 'ENUM(libre, ocupada, reservada, fuera_servicio)', 'NN'],
    ]},
    { name: 'RESERVA', x: 1, fill: '#E8F1FB', attrs: [
      ['id_reserva', 'INT', 'PK NN'],
      ['id_cliente', 'INT', 'NN FK'],
      ['id_vehiculo', 'INT', 'NN FK'],
      ['id_parking', 'INT', 'NN FK'],
      ['id_plaza', 'INT', 'NN FK'],
      ['id_metodo_pago', 'INT', 'NN FK'],
      ['codigo_reserva', 'VARCHAR(12)', 'UQ'],
      ['fecha_hora_entrada_prevista', 'DATETIME', 'NN'],
      ['fecha_hora_salida_prevista', 'DATETIME', 'NN'],
      ['fecha_hora_entrada_real', 'DATETIME', ''],
      ['fecha_hora_salida_real', 'DATETIME', ''],
      ['estado', 'ENUM(pendiente, activa, cancelada, finalizada, expirada, con_exceso)', 'NN'],
      ['importe_base', 'DECIMAL(8,2)', ''],
      ['importe_gestion', 'DECIMAL(8,2)', ''],
      ['importe_total', 'DECIMAL(8,2)', ''],
      ['importe_exceso', 'DECIMAL(8,2)', 'NN', 'DEF 0'],
      ['fecha_creacion', 'DATETIME', 'NN'],
    ]},
    { name: 'METODO_PAGO', x: 3, fill: '#F7F9FC', attrs: [
      ['id_metodo_pago', 'INT', 'PK NN'],
      ['id_cliente', 'INT', 'NN FK'],
      ['tipo', 'ENUM(tarjeta, transferencia, paypal, bitcoin)', 'NN'],
      ['descripcion', 'VARCHAR(60)', ''],
      ['token', 'VARCHAR(255)', ''],
      ['por_defecto', 'BOOLEAN', 'NN'],
      ['activo', 'BOOLEAN', 'NN'],
    ]},
    { name: 'PAGO', x: 3, fill: '#F7F9FC', attrs: [
      ['id_pago', 'INT', 'PK NN'],
      ['id_reserva', 'INT', 'NN FK'],
      ['importe', 'DECIMAL(8,2)', 'NN'],
      ['fecha_hora', 'DATETIME', 'NN'],
      ['estado', 'ENUM(pendiente, confirmado, fallido, reembolsado)', 'NN'],
      ['tipo_pago', 'ENUM(reserva, exceso, penalizacion)', 'NN'],
      ['referencia_externa', 'VARCHAR(64)', ''],
    ]},
    { name: 'REGISTRO_ACCESO', x: 0, fill: '#F7F9FC', attrs: [
      ['id_registro_acceso', 'INT', 'PK NN'],
      ['id_reserva', 'INT', 'FK'],
      ['id_vehiculo', 'INT', 'FK'],
      ['id_dispositivo', 'INT', 'FK'],
      ['tipo_movimiento', 'ENUM(entrada, salida)', 'NN'],      ['fecha_hora', 'DATETIME', 'NN'],
      ['matricula_leida', 'VARCHAR(9)', 'NN'],
      ['autorizado', 'BOOLEAN', 'NN'],
      ['motivo_denegacion', 'VARCHAR(120)', ''],
      ['observaciones', 'VARCHAR(255)', ''],
    ]},
    { name: 'TARIFA', x: 2, fill: '#F7F9FC', attrs: [
      ['id_tarifa', 'INT', 'PK NN'],
      ['id_parking', 'INT', 'NN FK'],
      ['descripcion', 'VARCHAR(80)', ''],
      ['precio_hora', 'DECIMAL(8,2)', 'NN'],
      ['porcentaje_gestion', 'DECIMAL(5,2)', 'NN'],
      ['fecha_inicio_vigencia', 'DATE', 'NN'],
      ['fecha_fin_vigencia', 'DATE', ''],
    ]},
    // --- Equipamiento instalado en los aparcamientos. Se modela solo el
    // inventario basico: que equipo hay, donde y en que estado, que es lo
    // que necesita el enunciat (saber que camara leyo una matricula).
    { name: 'DISPOSITIVO', x: 3, fill: '#EAF4F0', attrs: [
      ['id_dispositivo', 'INT', 'PK NN'],
      ['id_parking', 'INT', 'NN FK'],
      ['tipo', 'ENUM(lector_matricula, controlador_barrera, terminal_pago, switch)', 'NN'],
      ['marca', 'VARCHAR(50)', 'NN'],
      ['modelo', 'VARCHAR(50)', 'NN'],
      ['num_serie', 'VARCHAR(60)', 'UQ'],
      ['ubicacion', 'VARCHAR(80)', ''],
      ['estado', 'ENUM(instalado, averiado, fuera_servicio)', 'NN'],
    ]},
  ],
  // [from, to, label, cardinality_from, cardinality_to, style]
  relations: [
    ['CLIENTE', 'VEHICULO', 'tiene', '1', '0..*', 'solid'],
    ['CLIENTE', 'RESERVA', 'realiza', '1', '0..*', 'solid'],
    ['CLIENTE', 'METODO_PAGO', 'registra', '1', '0..*', 'solid'],
    ['VEHICULO', 'RESERVA', 'participa en', '1', '0..*', 'solid'],
    ['VEHICULO', 'REGISTRO_ACCESO', 'genera', '1', '0..*', 'solid'],
    ['PARKING', 'PLAZA', 'contiene', '1', '0..*', 'solid'],
    ['PARKING', 'RESERVA', 'recibe', '1', '0..*', 'solid'],
    ['PARKING', 'TARIFA', 'aplica', '1', '0..*', 'solid'],
    ['RESERVA', 'PLAZA', 'asignada a', '0..1', '1', 'solid'],
    ['RESERVA', 'PAGO', 'genera', '1', '0..*', 'solid'],
    ['RESERVA', 'REGISTRO_ACCESO', 'registra', '1', '0..*', 'solid'],
    ['RESERVA', 'METODO_PAGO', 'paga con', '0..1', '1', 'solid'],
    ['TARIFA', 'RESERVA', 'precio calculado con', '1', '0..*', 'dashed'],
    ['PARKING', 'DISPOSITIVO', 'instala en', '1', '0..*', 'solid'],
    ['DISPOSITIVO', 'REGISTRO_ACCESO', 'realiza la lectura', '0..1', '1', 'solid'],
  ],
  ranks: [['CLIENTE', 'VEHICULO', 'REGISTRO_ACCESO'], ['PARKING', 'PLAZA', 'TARIFA'], ['METODO_PAGO', 'PAGO'], ['PARKING', 'DISPOSITIVO']],
  // Subconjunto minimo para explicar en un solo esquema de donde sale la
  // matricula de cada registro de acceso (apartado 3.2 del documento).
  sub: {
    er_dispositivo: {
      entidades: ['PARKING', 'DISPOSITIVO', 'REGISTRO_ACCESO', 'VEHICULO'],
      relaciones: [
        ['PARKING', 'DISPOSITIVO', 'instala en'],
        ['DISPOSITIVO', 'REGISTRO_ACCESO', 'realiza la lectura'],
        ['VEHICULO', 'REGISTRO_ACCESO', 'genera'],
      ],
    },
  },
};

/** Recorta el modelo a un subconjunto de entidades y relaciones (ver ER.sub). */
export function submodelo(er, sub) {
  if (!sub) return er;
  const claves = new Set(sub.relaciones.map(([f, t, l]) => `${f}|${t}|${l}`));
  return {
    ...er,
    entities: er.entities.filter((e) => sub.entidades.includes(e.name)),
    relations: er.relations.filter(([f, t, l]) => claves.has(`${f}|${t}|${l}`)),
    ranks: (er.ranks || []).map((r) => r.filter((n) => sub.entidades.includes(n))).filter((r) => r.length > 1),
    sub: undefined,
  };
}

export function toDot(er, opts = {}) {
  const { rankdir = 'LR', fontsize = 10, nodesep = 0.6, ranksep = 1.4, atributos = true, splines = 'ortho' } = opts;
  const L = [];
  L.push(`digraph ER {`);
  L.push(`  graph [rankdir=${rankdir}, splines=${splines}, nodesep=${nodesep}, ranksep=${ranksep}, fontname="DejaVu Sans", fontsize=${fontsize + 1}, bgcolor=transparent];`);
  L.push(`  node [shape=plaintext, fontname="DejaVu Sans", fontsize=${fontsize}, margin=0, penwidth=1.2];`);
  L.push(`  edge [fontname="DejaVu Sans", fontsize=${fontsize - 1}, color="#40566E", fontcolor="#40566E", arrowsize=0.7, penwidth=1.1];`);

  for (const e of er.entities) {
    // Label HTML-like con TABLE: el shape "record" no dibuja las filas
    // de forma fiable en esta build de Graphviz (WASM).
    // Cada atributo es [nombre, tipo, marcas, valor_por_defecto_opcional],
    // donde las marcas son una lista separada por espacios (PK, UQ, NN, FK).
    const escHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    // Version reducida para la presentacion: solo el nombre de la entidad y
    // las relaciones. Con los atributos de las 9 tablas el diagrama no se lee
    // proyectado; el detalle esta en el documento.
    if (!atributos) {
      const simple = [
        '<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="8" COLOR="#2C3E50" BGCOLOR="#FFFFFF">',
        `  <TR><TD BGCOLOR="${e.fill === '#E8F1FB' ? '#DCE9F8' : '#EAEFF5'}"><FONT COLOR="#1A2332" POINT-SIZE="${fontsize + 3}"><B>${e.name}</B></FONT></TD></TR>`,
        '</TABLE>',
      ].join('\n  ');
      L.push(`  ${e.name} [label=<\n  ${simple}\n  >, fillcolor="${e.fill}"];`);
      continue;
    }

    const rows = e.attrs
      .map((a) => {
        const marks = [...String(a[2] || '').split(/\s+/).filter(Boolean), ...(a[3] ? [a[3]] : [])];
        const key = marks.includes('PK') || marks.includes('UQ');
        const markHtml = marks.length
          ? `<TD ALIGN="LEFT" WIDTH="52"><FONT COLOR="${key ? '#B03A2E' : '#7F8C8D'}" POINT-SIZE="9">${marks.join(' ')}</FONT></TD>`
          : '';
        return `    <TR><TD ALIGN="LEFT">${escHtml(`${a[0]}: ${a[1]}`)}</TD>${markHtml}</TR>`;
      })
      .join('\n');
    const label = [
      '<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5" COLOR="#2C3E50" BGCOLOR="#FFFFFF">',
      `  <TR><TD COLSPAN="2" BGCOLOR="${e.fill === '#E8F1FB' ? '#DCE9F8' : '#EAEFF5'}"><FONT COLOR="#1A2332" POINT-SIZE="12"><B>${e.name}</B></FONT></TD></TR>`,
      rows,
      '</TABLE>',
    ].join('\n  ');
    L.push(`  ${e.name} [label=<\n  ${label}\n  >, fillcolor="${e.fill}"];`);
  }

  for (const [from, to, lab, cf, ct, style] of er.relations) {
    const dashes = style === 'dashed' ? ', style=dashed, color="#8E9AAF"' : '';
    L.push(`  ${from} -> ${to} [label="${lab}  ${cf} : ${ct}", fontcolor="#40566E"${dashes}];`);
  }

  for (const r of er.ranks) L.push(`  { rank=same; ${r.join('; ')}; }`);
  L.push('}');
  return L.join('\n');
}
