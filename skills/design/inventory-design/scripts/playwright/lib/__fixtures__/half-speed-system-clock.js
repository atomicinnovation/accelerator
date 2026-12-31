const readSystemClock = Date.now;
const slowedAtEpochMs = readSystemClock();

Date.now = () => Math.floor((slowedAtEpochMs + readSystemClock()) / 2);
