import { describeColdStart } from './request-phase-diagnosis.js';
import { DaemonSupervisionFailure, superviseDaemons } from './supervised-daemon.js';

const WARM_UP_TOKEN = 'browserwarmupbrowserwarmupbrows0';
const REPORT_PREFIX = 'design-automation: Chromium warm-up';
const FIRST_PAGE = { protocol: 1, command: 'navigate', url: 'about:blank' };

export async function warmUpBrowser({ resolveRuntime, deadlineMs }) {
  let coldStart = null;
  await superviseDaemons(
    {
      token: WARM_UP_TOKEN,
      deadlineMs,
      tmpPrefix: 'browser-warm-up-',
      resolveRuntime,
      baseEnv: () => ({ ACCELERATOR_PLAYWRIGHT_IDLE_MS: '20000' }),
      onColdStart: paid => {
        coldStart = paid;
      },
    },
    async daemons => {
      const daemon = await daemons.startDaemon();
      const answer = await daemon.send(FIRST_PAGE);
      if (!coldStart) {
        throw new DaemonSupervisionFailure(
          `the warm-up's first page reported no cold start: ${JSON.stringify(answer)}`
        );
      }
    }
  );
  return coldStart;
}

export function warmUpReport({ coldStart, failure }) {
  if (failure) {
    return { line: `${REPORT_PREFIX} failed: ${failure.message}`, exitCode: 1 };
  }
  return { line: `${REPORT_PREFIX}: ${describeColdStart(coldStart)}`, exitCode: 0 };
}
