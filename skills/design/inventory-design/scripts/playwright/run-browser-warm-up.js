#!/usr/bin/env node

import { warmUpBrowser, warmUpReport } from './browser-warm-up.js';
import { requireNode, requireRuntime } from './runtime-preflight.js';

const WARM_UP_DEADLINE_MS = 120000;

const outcome = await warmUpBrowser({
  resolveNode: requireNode,
  resolveRuntime: requireRuntime,
  deadlineMs: WARM_UP_DEADLINE_MS,
}).then(
  coldStart => ({ coldStart }),
  failure => ({ failure })
);
const { line, exitCode } = warmUpReport(outcome);
console.log(line);
process.exitCode = exitCode;
