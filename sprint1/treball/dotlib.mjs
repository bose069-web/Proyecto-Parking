// Helpers para construir diagramas en DOT con labels HTML-like
// (necesario porque Graphviz WASM no dibuja bien los labels "record").

export const esc = (s) =>
  String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

/** cabecera de un digraph con estilos por defecto */
export function digraphHead({ rankdir = 'TB', nodesep = 0.4, ranksep = 0.6, font = 'DejaVu Sans', fontsize = 10, bgcolor = 'transparent' } = {}) {
  return [
    'digraph G {',
    `  graph [rankdir=${rankdir}, nodesep=${nodesep}, ranksep=${ranksep}, fontname="${font}", fontsize=${fontsize + 1}, bgcolor=${bgcolor}, splines=ortho];`,
    `  node [fontname="${font}", fontsize=${fontsize}, margin="0.16,0.10"];`,
    `  edge [fontname="${font}", fontsize=${fontsize - 1}, color="#4A5D73", fontcolor="#4A5D73", arrowsize=0.7, penwidth=1.1];`,
  ];
}

/** etiqueta de caja simple */
export function box(title, { fill = '#E8F1FB', border = '#2C3E50', bold = true, color = '#1A2332', font = 11 } = {}) {
  return `<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="6" COLOR="${border}" BGCOLOR="${fill}">
    <TR><TD><FONT COLOR="${color}" POINT-SIZE="${font}">${bold ? `<B>${title}</B>` : title}</FONT></TD></TR>
  </TABLE>`;
}

/** etiqueta de elipse (actor o caso de uso) */
export function oval(title, { fill = '#FFFFFF', border = '#2C3E50', color = '#1A2332', font = 10 } = {}) {
  return `<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="8" COLOR="${border}" BGCOLOR="${fill}" STYLE="ROUNDED">
    <TR><TD><FONT COLOR="${color}" POINT-SIZE="${font}">${title}</FONT></TD></TR>
  </TABLE>`;
}

/** etiqueta de nota/comentario */
export function note(title, { fill = '#FDF3E3', border = '#B9770E', color = '#7E5109', font = 9 } = {}) {
  return `<TABLE BORDER="1" CELLBORDER="1" CELLSPACING="0" CELLPADDING="6" COLOR="${border}" BGCOLOR="${fill}">
    <TR><TD><FONT COLOR="${color}" POINT-SIZE="${font}">${title}</FONT></TD></TR>
  </TABLE>`;
}

/** etiqueta de bloque de decisión con dos salidas */
export function decision(title, { fill = '#FEF9E7', border = '#B9770E' } = {}) {
  return `<TABLE BORDER="1" CELLBORDER="1" CELLSPACING="0" CELLPADDING="8" COLOR="${border}" BGCOLOR="${fill}">
    <TR><TD><FONT COLOR="#7E5109" POINT-SIZE="10">${title}</FONT></TD></TR>
  </TABLE>`;
}

/**
 * Etiqueta de equipo: nombre destacado y linea pequena con la caracteristica
 * tecnica (modelo, puertos, alimentacion...). Es la forma que usan los tres
 * diagramas de infraestructura de hardware.
 */
export function equipo(title, detail = '', { fill = '#FFFFFF', border = '#2C3E50', color = '#1A2332', sub = '#5D6D7E', font = 10, bold = true, shape = 'ROUNDED' } = {}) {
  const detailRow = detail
    ? `<TR><TD ALIGN="CENTER" BALIGN="CENTER" CELLPADDING="2"><FONT COLOR="${sub}" POINT-SIZE="${font - 2}">${detail}</FONT></TD></TR>`
    : '';
  return `<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="6" COLOR="${border}" BGCOLOR="${fill}" STYLE="${shape}">
    <TR><TD ALIGN="CENTER"><FONT COLOR="${color}" POINT-SIZE="${font}">${bold ? `<B>${title}</B>` : title}</FONT></TD></TR>
    ${detailRow}
  </TABLE>`;
}

/** Cabecera de un subgrafo (zona fisica: CPD, parking, oficina). */
export function zona(titulo, color, { sub = '', font = 12, subfont = 9 } = {}) {
  // Titulo y detalle apilados, no en paralelo: en paralelo el ancho del
  // cluster lo marca la cabecera y el diagrama se vuelve inservible de ancho.
  const subRow = sub
    ? `<TR><TD ALIGN="LEFT"><FONT COLOR="#5D6D7E" POINT-SIZE="${subfont}">${sub}</FONT></TD></TR>`
    : '';
  return `label=<<TABLE BORDER="0" CELLBORDER="0" CELLPADDING="5"><TR><TD ALIGN="LEFT"><FONT COLOR="${color}" POINT-SIZE="${font}"><B>${titulo}</B></FONT></TD></TR>${subRow}</TABLE>>;`;
}

/** Leyenda en una fila (para la parte inferior de los diagramas). */
export function leyenda(items, { font = 9 } = {}) {
  const celdas = items
    .map(([color, texto]) => `<TD ALIGN="LEFT" CELLPADDING="4"><FONT COLOR="#1A2332" POINT-SIZE="${font}"><FONT COLOR="${color}">&#9632;</FONT> ${texto}</FONT></TD>`)
    .join('');
  return `<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4" COLOR="#B8C2CC" BGCOLOR="#FBFCFD"><TR>${celdas}</TR></TABLE>`;
}

export const P = {
  start: { fill: '#D5F0DC', border: '#1E8449' },
  proc: { fill: '#E8F1FB', border: '#2C3E50' },
  io: { fill: '#D6EAF8', border: '#2C3E50' },
  cond: { fill: '#FEF9E7', border: '#B9770E' },
  deny: { fill: '#FADBD8', border: '#943126' },
  sub: { fill: '#E5D4EC', border: '#6C3483' },
  db: { fill: '#D5DBDB', border: '#566573' },
};
