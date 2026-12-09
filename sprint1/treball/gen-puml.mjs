// Genera la version PlantUML del modelo E/R a partir de la misma fuente de
// datos que el diagrama Graphviz (er-model.mjs), para que ambos diagramas
// no puedan divergir.
import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, diagram } from './paths.mjs';
import { ER } from './er-model.mjs';

const L = [];
L.push('@startuml');
L.push('hide circle');
L.push('skinparam linetype ortho');
L.push('skinparam shadowing false');
L.push('skinparam defaultFontName "DejaVu Sans"');
L.push('skinparam nodesep 40');
L.push('skinparam ranksep 50');
L.push('skinparam entity {');
L.push('  BackgroundColor #F5F7FA');
L.push('  BorderColor #2C3E50');
L.push('  FontColor #1A2332');
L.push('}');

for (const e of ER.entities) {
  L.push('');
  L.push(`entity "${e.name}" as ${e.name} {`);
  for (const [n, t, flags, def] of e.attrs) {
    const marks = [...String(flags || '').split(/\s+/).filter(Boolean), ...(def ? [def] : [])];
    const key = marks.includes('PK') ? '* ' : '';
    const stereo = marks.length ? ` <<${marks.join(',')}>>` : '';
    L.push(`  ${key}${n} : ${t}${stereo}`);
  }
  L.push('}');
}

L.push('');
for (const [from, to, label, cf, ct, style] of ER.relations) {
  const arrow = style === 'dashed' ? '..>' : '--';
  L.push(`${from} "${cf}" ${arrow} "${ct}" ${to} : "${label}"`);
}

L.push('');
L.push('@enduml');

mkdirSync(DIAGRAMS_DIR, { recursive: true });
const out = L.join('\n');
writeFileSync(diagram('er', 'puml'), out);
console.log(`er.puml: ${out.length} chars, ${ER.entities.length} entidades, ${ER.relations.length} relaciones`);
