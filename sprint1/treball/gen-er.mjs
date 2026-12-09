import { ER } from './er-model.mjs';
// El diagrama E/R que va al documento y a las diapositivas lo genera
// gen-chen.mjs (notacion Chen). Aqui solo se mantiene la version PlantUML,
// que sirve como segunda fuente para revisar el modelo.
import { writeFileSync, mkdirSync } from 'node:fs';
import { DIAGRAMS_DIR, diagram } from './paths.mjs';

mkdirSync(DIAGRAMS_DIR, { recursive: true });

