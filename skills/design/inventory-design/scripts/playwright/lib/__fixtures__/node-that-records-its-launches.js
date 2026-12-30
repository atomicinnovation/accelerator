import { chmodSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

export function nodeThatRecordsItsLaunches(directory) {
  const log = resolve(directory, 'node-launches');
  const node = resolve(directory, 'node');
  writeFileSync(node, `#!/bin/sh\necho "$1" >> '${log}'\nexec '${process.execPath}' "$@"\n`);
  chmodSync(node, 0o755);
  return {
    node,
    firstArguments: () => (existsSync(log) ? readFileSync(log, 'utf8').trimEnd().split('\n') : []),
  };
}
