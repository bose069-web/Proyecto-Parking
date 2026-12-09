// Compilacion completa del entregable del Sprint 1.
//
//   node build.mjs            -> diagramas + HTML
//   node build.mjs --pdf      -> ademas genera el PDF con Chrome headless
//
// Las rutas son relativas (ver paths.mjs), asi que el proyecto se compila
// desde cualquier ubicacion.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, delimiter, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { BUILD_DIR, ROOT } from './paths.mjs';

const WANT_PDF = process.argv.includes('--pdf');
const PDF_SRC = join(BUILD_DIR, 'sprint1.html');
const PDF_OUT = join(BUILD_DIR, 'sprint1.pdf');
const SLIDES_SRC = join(BUILD_DIR, 'slides.html');
const SLIDES_OUT = join(BUILD_DIR, 'slides.pdf');

// Nombre del ejecutable segun el sistema: en Windows lleva .exe.
const IS_WIN = process.platform === 'win32';
const NAMES = ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'].map((n) => (IS_WIN ? `${n}.exe` : n));

/**
 * Busca el ejecutable de Chrome/Chromium en el sistema.
 *
 * Antes solo se miraban /usr/bin y /usr/local/bin, de modo que en Windows el
 * PDF se omitia en silencio. Ahora se mira, en este orden:
 *   1. las variables de entorno CHROME_PATH / CHROME_BIN (permite forzar uno);
 *   2. las rutas de instalacion habituales de cada sistema operativo;
 *   3. el PATH, con existsSync para no depender de `which`/`where.exe`.
 *
 * @returns {string|null} ruta absoluta, o null si no se encuentra
 */
function findChrome() {
  const candidatos = [];
  for (const v of [process.env.CHROME_PATH, process.env.CHROME_BIN]) if (v) candidatos.push(v);

  if (IS_WIN) {
    for (const base of [process.env['ProgramFiles'], process.env['ProgramFiles(x86)'], process.env['ProgramW6432'], process.env.LOCALAPPDATA]) {
      if (!base) continue;
      candidatos.push(
        join(base, 'Google', 'Chrome', 'Application', 'chrome.exe'),
        join(base, 'Chromium', 'Application', 'chrome.exe'),
      );
    }
  } else if (process.platform === 'darwin') {
    candidatos.push('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Chromium.app/Contents/MacOS/Chromium');
  } else {
    for (const dir of ['/usr/bin', '/usr/local/bin', '/snap/bin', '/opt/google/chrome', '/usr/lib/chromium'])
      for (const n of NAMES) candidatos.push(join(dir, n));
  }

  for (const n of NAMES)
    for (const dir of (process.env.PATH || '').split(delimiter).filter(Boolean))
      candidatos.push(join(dir, n));

  return candidatos.find((p) => p && existsSync(p)) || null;
}

function run(script) {
  console.log(`\n--- ${script}`);
  execFileSync(process.execPath, [join(ROOT, script)], { stdio: 'inherit', cwd: ROOT });
}

console.log('=== 1/4 Diagramas (Graphviz/WASM) ===');
for (const s of ['gen-puml.mjs', 'gen-chen.mjs', 'gen-usos.mjs', 'gen-flujos.mjs', 'gen-infra.mjs', 'gen-gantt.mjs']) run(s);

console.log('\n=== 2/4 Normalizacion de SVG ===');
run('fix-svg.mjs');

console.log('\n=== 3/4 Documento (A4)  ===');
run('build-doc.mjs');

console.log('\n=== 4/4 Presentacion 16:9 ===');
run('build-slides.mjs');

if (WANT_PDF) {
  const chrome = findChrome();
  if (!chrome) {
    console.error('\nNo se encuentra Chrome/Chromium: se omite el PDF (sprint1.html ya esta generado).');
  } else {
    console.log(`\n=== PDF (${chrome}) ===`);
    // file:// con una URL de Node: `file://${src}` deja "F:" como servidor y
    // Chrome no encuentra el fichero en Windows.
    //
    // Cada PDF usa un perfil propio y recien creado. Chrome deja el SingletonLock
    // un instante despues de terminar: reutilizar el mismo directorio para los
    // dos PDF hace que el segundo falle con "profile in use".
    const perfiles = [];
    const dormir = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);

    /**
     * Espera a que Chrome termine de escribir el fichero.
     *
     * Imprescindible: chrome.exe devuelve el control ANTES de escribir el PDF
     * (el trabajo real sigue en un proceso hijo). Si se comprueba el fichero
     * justo despues de la llamada, sale "no existe" y el PDF se pierde sin
     * avisar. Se espera a que el tamaño se estabilice.
     */
    const esperar = (fichero, ms = 120000) => {
      const t0 = Date.now();
      let anterior = -1, estable = 0;
      while (Date.now() - t0 < ms) {
        if (existsSync(fichero)) {
          const tam = statSync(fichero).size;
          if (tam > 0 && tam === anterior) {
            if (++estable >= 2) return true;
          } else {
            estable = 0;
          }
          anterior = tam;
        }
        dormir(200);
      }
      return false;
    };

    const pdf = (src, out) => {
      for (let intento = 1; intento <= 3; intento++) {
        const perfil = join(tmpdir(), `chrome-pdf-sprint1-${basename(out, '.pdf')}-${Date.now()}`);
        mkdirSync(perfil, { recursive: true });
        perfiles.push(perfil);
        // No se fia del codigo de salida de Chrome: se borra el PDF anterior y
        // se espera a que aparezca el nuevo. No se puede comparar la fecha: el
        // disco del proyecto es exFAT y su marca de tiempo solo tiene
        // granularidad de 2 segundos.
        rmSync(out, { force: true });
        execFileSync(chrome, [
          '--headless=new',
          '--disable-gpu',
          '--no-sandbox',
          '--no-pdf-header-footer',
          `--user-data-dir=${perfil}`,
          `--print-to-pdf=${out}`,
          pathToFileURL(src).href,
        ], { stdio: 'inherit' });
        if (esperar(out)) return;
        console.warn(`  (Chrome no escribio ${basename(out)} en el intento ${intento}; se reintenta)`);
      }
      throw new Error(`No se ha podido generar ${basename(out)}: Chrome no lo escribe.`);
    };

    try {
      pdf(PDF_SRC, PDF_OUT);
      console.log('sprint1.pdf generado');

      if (existsSync(SLIDES_SRC)) {
        pdf(SLIDES_SRC, SLIDES_OUT);
        console.log('slides.pdf generado');
      }
    } finally {
      // Chrome deja el perfil abierto un instante: se reintenta y, si aun asi no
      // se puede, no se interrumpe la compilacion.
      for (const perfil of perfiles) {
        for (let i = 0; i < 3; i++) {
          try { rmSync(perfil, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); break; }
          catch { execFileSync(process.platform === 'win32' ? 'cmd' : 'rm', process.platform === 'win32'
            ? ['/c', 'rmdir', '/s', '/q', perfil] : ['-rf', perfil], { stdio: 'ignore' }); }
        }
      }
    }
  }
}

console.log('\nCompilacion finalizada. Entregables en Projecte1-Sprint1/: sprint1.html, slides.html' + (WANT_PDF ? ', sprint1.pdf, slides.pdf' : ''));
