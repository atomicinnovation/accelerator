import { removeRequestPhases, writeRequestPhases, REQUEST_PHASES_FILE } from './state.js';

export function requestPhaseRecorder({ stateDir, now = Date.now, warn = () => {} }) {
  let latest = null;
  let warned = false;

  function swallowingFailure(touchRecord) {
    try {
      touchRecord();
    } catch (error) {
      if (warned) return;
      warned = true;
      warn(
        `inventory-design: could not keep ${REQUEST_PHASES_FILE}: ${error?.message ?? String(error)}`
      );
    }
  }

  function received(command, requestId) {
    const record = { request_id: requestId, command, received_at_ms: now() };
    let acquisitionIsAbandoned = false;
    const request = {
      playwrightLoadBegan: () => stampAcquisition('playwright_load_began_at_ms'),
      browserLaunchBegan: () => stampAcquisition('browser_launch_began_at_ms'),
      browserLaunched: () => stampAcquisition('browser_launched_at_ms'),
      pageReady: () => stampAcquisition('page_ready_at_ms'),
      acquisitionAbandoned: () => {
        acquisitionIsAbandoned = true;
      },
      responseSent: () => stamp('response_sent_at_ms'),
    };

    function stampAcquisition(phase) {
      if (!acquisitionIsAbandoned) stamp(phase);
    }

    function stamp(phase) {
      if (latest !== request) return;
      record[phase] = now();
      swallowingFailure(() => writeRequestPhases(stateDir, record));
    }

    latest = request;
    swallowingFailure(() => writeRequestPhases(stateDir, record));
    return request;
  }

  return {
    received,
    forgetPredecessor: () => swallowingFailure(() => removeRequestPhases(stateDir)),
  };
}
