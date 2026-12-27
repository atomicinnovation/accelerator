import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { REQUEST_PHASES_FILE } from '../state.js';

export function occupyRecordWithDirectory(stateDir) {
  mkdirSync(resolve(stateDir, REQUEST_PHASES_FILE));
  writeFileSync(resolve(stateDir, REQUEST_PHASES_FILE, 'occupant'), '');
}
