import { chmodSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

function linesOf(log) {
  return existsSync(log) ? readFileSync(log, 'utf8').split('\n').slice(0, -1) : [];
}

export function nodeThatRecordsItsLaunches(directory) {
  const log = resolve(directory, 'node-launches');
  const optionsLog = resolve(directory, 'node-options');
  const node = resolve(directory, 'node');
  writeFileSync(node, `#!/bin/sh\necho "$1" >> '${log}'\necho "$NODE_OPTIONS" >> '${optionsLog}'\nexec '${process.execPath}' "$@"\n`);
  chmodSync(node, 0o755);
  return {
    node,
    firstArguments: () => linesOf(log),
    nodeOptions: () => linesOf(optionsLog),
  };
}
