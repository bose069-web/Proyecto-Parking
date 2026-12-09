// Normaliza los SVG generados: elimina width/height fijos en pt
// para que el CSS del documento controle el escalado.
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { OUT_DIR } from './paths.mjs';

const dir = OUT_DIR;
let n = 0;
for (const f of readdirSync(dir).filter((x) => x.endsWith('.svg'))) {
  const p = join(dir, f);
  const before = readFileSync(p, 'utf8');
  const after = before
    .replace(/\swidth="\d+(\.\d+)?pt"/, '')
    .replace(/\sheight="\d+(\.\d+)?pt"/, '')
    .replace(/<svg /, '<svg preserveAspectRatio="xMidYMid meet" ');
  if (before !== after) {
    writeFileSync(p, after);
    n++;
  }
}
console.log(`${n} SVG normalizados`);
