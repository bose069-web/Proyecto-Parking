// Rutas del proyecto: todo es relativo a este directorio, de modo que el
// proyecto se pueda compilar desde cualquier ubicacion y sin rutas absolutas.
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

// ROOT = treball/ (las fuentes del generador). Los entregables se escriben un
// nivel por encima, en la raiz de Projecte1-Sprint1/, para que se vean al
// abrir la carpeta y sean los ficheros que se suben al campus.
export const ROOT = dirname(fileURLToPath(import.meta.url));
export const DIAGRAMS_DIR = join(ROOT, 'diagrams');
export const OUT_DIR = join(ROOT, 'out');
export const BUILD_DIR = join(ROOT, '..');
export const ASSETS_DIR = join(BUILD_DIR, 'assets');

export const diagram = (name, ext) => join(DIAGRAMS_DIR, `${name}.${ext}`);
export const svgPath = (name) => join(OUT_DIR, `${name}.svg`);
