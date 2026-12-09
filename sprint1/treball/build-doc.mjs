import { writeFileSync, mkdirSync, copyFileSync } from 'node:fs';
import { join } from 'node:path';
import { ASSETS_DIR, BUILD_DIR, svgPath } from './paths.mjs';
import part1 from './doc-part1.mjs';
import part2 from './doc-part2.mjs';
import part3 from './doc-part3.mjs';
import part4 from './doc-part4.mjs';
import part5 from './doc-part5.mjs';
import hardware from './doc-part-hw.mjs';
import part6 from './doc-part6.mjs';

mkdirSync(ASSETS_DIR, { recursive: true });

// copia los SVG a assets/
for (const f of ['casos_us', 'casos_us_cliente', 'casos_us_admin', 'casos_us_acceso',
  'casos_us_h', 'casos_us_cliente_h', 'casos_us_admin_h', 'casos_us_acceso_h',
  'er_chen', 'er_chen_s', 'er_dispositivo',
  'flux_reserva', 'flux_entrada', 'flux_sortida', 'flux_reserva_h', 'flux_entrada_h', 'flux_sortida_h',
  'infra_red', 'infra_red_h', 'infra_par_h', 'infra_via', 'infra_rack']) {
  copyFileSync(svgPath(f), join(ASSETS_DIR, `${f}.svg`));
}

const html = [...part1, ...part2, ...part3, ...part4, ...part5, ...hardware, ...part6].join('\n');
const full = html.replace('</body>', '</body>').replace('<body>', '<body>\n');

writeFileSync(join(BUILD_DIR, 'sprint1.html'), full);
console.log(`sprint1.html: ${full.length} chars, ${full.split('\n').length} líneas`);
