(function (root) {
  'use strict';

  const SITTING_GAP_MS = 45 * 60 * 1000;
  const BULK_LINES_PER_HOUR = 3000;
  const MIN_PACED_LINES = 100;
  const MIN_PACED_MINUTES = 10;
  const PROSE_WORDS_PER_MINUTE = 200;
  const SECONDS_PER_FIGURE = 45;
  const PLANNING_RATES = { high: 200, medium: 400, low: 1000, skim: 5000 };
  const SENSITIVITY_CUTOFFS = [1500, 3000, 5000, Infinity];
  const HOUR_MS = 3600 * 1000;
  const MINUTE_MS = 60 * 1000;
  const CONFIRMING_KINDS = new Set(['bulk']);
  const UNPLACED = 'unplaced';

  const recordsOf = exported => (Array.isArray(exported)
    ? exported.map(entry => (entry && entry.data) || entry)
    : Object.values(exported || {})).filter(record => record && record.target && record.updatedAt);

  const savedAt = record => Date.parse(record.updatedAt);
  const kindOf = record => record.kind || record.target.split(':', 1)[0];

  function inSavedOrder(records) {
    return [...records].sort((a, b) => savedAt(a) - savedAt(b) || (a.target < b.target ? -1 : a.target > b.target ? 1 : 0));
  }

  function expanded(spanText) {
    const [side, range] = spanText.split(':');
    const [first, last = first] = range.split('-').map(Number);
    const lines = [];
    for (let line = first; line <= last; line++) lines.push(`${side}:${line}`);
    return lines;
  }

  const SPAN = /^(.*?):(\d+)(?:-(\d+))?$/;
  const FILE_TARGETS = new Set(['file', 'lines']);

  function pathOf(record, claim) {
    const prefix = record.target.split(':', 1)[0];
    if (FILE_TARGETS.has(prefix)) return record.target.slice(prefix.length + 1);
    const placed = SPAN.exec(record.where || '');
    if (placed) return placed[1];
    return claim ? claim.path : null;
  }

  const keyOf = (filePath, line) => `${filePath}|${line}`;
  const pathOfKey = key => key.slice(0, key.lastIndexOf('|'));
  const keyed = (filePath, spans) => (spans || []).flatMap(each => expanded(each).map(line => keyOf(filePath, line)));
  const readsByFile = claimed => claimed.length > 0 && typeof claimed[0] === 'object';

  function linesRead(record, claimOf) {
    if (!record.status) return [];
    const claimed = record.claimed || [];
    if (readsByFile(claimed)) return claimed.flatMap(each => keyed(each.path, each.lines));
    const filePath = pathOf(record, claimOf(record.target));
    return filePath ? keyed(filePath, claimed.length ? claimed : record.lines) : [];
  }

  function sittings(records, gapMs = SITTING_GAP_MS) {
    const found = [];
    for (const record of inSavedOrder(records)) {
      const last = found[found.length - 1];
      if (last && savedAt(record) - last.toMs <= gapMs) last.records.push(record);
      else found.push({ fromMs: savedAt(record), records: [record] });
      found[found.length - 1].toMs = savedAt(record);
    }
    return found.map(({ fromMs, toMs, records: saved }) => ({
      from: new Date(fromMs).toISOString(),
      to: new Date(toMs).toISOString(),
      activeMs: toMs - fromMs,
      saves: saved.length,
      kinds: kindCounts(saved),
    }));
  }

  function kindCounts(records) {
    const counts = {};
    records.forEach(record => { counts[kindOf(record)] = (counts[kindOf(record)] || 0) + 1; });
    return Object.fromEntries(Object.entries(counts).sort(([a, m], [b, n]) => n - m || (a < b ? -1 : 1)));
  }

  function savedTogether(records) {
    const together = [];
    for (const record of inSavedOrder(records)) {
      const last = together[together.length - 1];
      if (last && savedAt(last[0]) === savedAt(record)) last.push(record);
      else together.push([record]);
    }
    return together;
  }

  const confirmsWhateverItsPace = (records, claimOf) => records.length > 1
    || records.some(record => CONFIRMING_KINDS.has(record.kind) || !!((claimOf(record.target) || {}).by || {}).confirms);

  const rateOf = gesture => gesture.lines * HOUR_MS / gesture.intervalMs;

  function readingOf(gesture, cutoff) {
    if (!gesture.lines) return null;
    if (gesture.confirms) return 'confirmed';
    if (!gesture.intervalMs) return 'untimed';
    return rateOf(gesture) > cutoff ? 'confirmed' : 'paced';
  }

  function gestures(records, { claimOf, layerOf, cutoff = BULK_LINES_PER_HOUR, echoed = new Set() }) {
    const firstRead = new Set();
    const found = [];
    let sittingFrom = null, lastSave = null, lastReading = null;
    for (const together of savedTogether(records)) {
      const at = savedAt(together[0]);
      if (lastSave === null || at - lastSave > SITTING_GAP_MS) { sittingFrom = at; lastReading = null; }
      lastSave = at;
      const byLayer = {};
      let lines = 0;
      for (const key of together.flatMap(record => linesRead(record, claimOf))) {
        if (firstRead.has(key) || echoed.has(key)) continue;
        firstRead.add(key);
        const layer = layerOf(pathOfKey(key)) || UNPLACED;
        byLayer[layer] = (byLayer[layer] || 0) + 1;
        lines++;
      }
      const intervalMs = lines ? at - (lastReading ?? sittingFrom) : 0;
      if (lines) lastReading = at;
      const gesture = {
        at: new Date(at).toISOString(),
        records: together.length,
        targets: together.map(record => record.target),
        kinds: kindCounts(together),
        lines, byLayer, intervalMs,
        confirms: lines > 0 && confirmsWhateverItsPace(together, claimOf),
      };
      gesture.reading = readingOf(gesture, cutoff);
      found.push(gesture);
    }
    return found;
  }

  const emptyTally = () => ({ read: 0, paced: 0, pacedMs: 0, confirmed: 0, untimed: 0, linesPerHour: null });
  const measured = tally => tally.paced >= MIN_PACED_LINES && tally.pacedMs >= MIN_PACED_MINUTES * MINUTE_MS;

  function tallied(found) {
    const byLayer = {}, totals = emptyTally();
    for (const gesture of found.filter(each => each.reading)) {
      for (const [layer, lines] of Object.entries(gesture.byLayer)) {
        const tally = byLayer[layer] || (byLayer[layer] = emptyTally());
        for (const each of [tally, totals]) {
          each.read += lines;
          each[gesture.reading] += lines;
          if (gesture.reading === 'paced') each.pacedMs += gesture.intervalMs * lines / gesture.lines;
        }
      }
    }
    for (const tally of [...Object.values(byLayer), totals]) {
      tally.linesPerHour = measured(tally) ? tally.paced * HOUR_MS / tally.pacedMs : null;
    }
    return { byLayer, totals };
  }

  function sensitivityOf(found) {
    const reading = found.filter(gesture => gesture.lines);
    return SENSITIVITY_CUTOFFS.map(cutoff => {
      const paced = reading.filter(gesture => readingOf(gesture, cutoff) === 'paced');
      const pacedLines = paced.reduce((sum, gesture) => sum + gesture.lines, 0);
      const pacedMs = paced.reduce((sum, gesture) => sum + gesture.intervalMs, 0);
      return { cutoff, pacedLines, pacedHours: pacedMs / HOUR_MS, linesPerHour: pacedMs ? pacedLines * HOUR_MS / pacedMs : null };
    });
  }

  function profile(records, options) {
    const found = gestures(records, options);
    const sat = sittings(records);
    return {
      sittings: sat,
      activeMs: sat.reduce((sum, sitting) => sum + sitting.activeMs, 0),
      ...tallied(found),
      sensitivity: sensitivityOf(found),
      gestures: found,
    };
  }

  function paceByLayer(profiled) {
    return Object.fromEntries(Object.entries(profiled.byLayer)
      .filter(([, tally]) => tally.linesPerHour !== null)
      .map(([layer, tally]) => [layer, tally.linesPerHour]));
  }

  const planningRate = risk => PLANNING_RATES[risk] || PLANNING_RATES.skim;

  function plannedHours(file) {
    const total = file.add + file.del;
    const inlineTests = file.layer === 'prod' ? Math.min(total, file.testLines || 0) : 0;
    return (total - inlineTests) / planningRate(file.risk) + inlineTests / PLANNING_RATES.low;
  }

  function hoursLeft(files, shareReadOf, pace, echoedIn = () => 0) {
    return files.reduce((sum, file) => {
      const read = { ...file, add: file.add + file.del - echoedIn(file.path), del: 0 };
      const hours = pace[file.layer] ? read.add / pace[file.layer] : plannedHours(read);
      return sum + hours * (1 - shareReadOf(file.path));
    }, 0);
  }

  function pathMinutes(size, pace) {
    const { words = 0, figures = 0, minutes = 0, lines = [] } = size || {};
    return words / PROSE_WORDS_PER_MINUTE + figures * SECONDS_PER_FIGURE / 60 + minutes
      + lines.reduce((sum, { layer, risk, n }) => sum + 60 * n / (pace[layer] || planningRate(risk)), 0);
  }

  const counted = n => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const plural = (n, noun) => `${counted(n)} ${noun}${n === 1 ? '' : 's'}`;
  const PACE_SHOWN_TO = 10;

  function duration(ms) {
    const minutes = Math.round(ms / MINUTE_MS);
    const hours = Math.floor(minutes / 60);
    if (!hours) return `${minutes} min`;
    return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  }

  const listed = labels => (labels.length ? labels.join(', ') : null);

  const paceText = linesPerHour => (linesPerHour
    ? `${counted(Math.round(linesPerHour / PACE_SHOWN_TO) * PACE_SHOWN_TO)} lines an hour`
    : 'not enough yet');

  function describe(profiled, pace, layers) {
    const { confirmed } = profiled.totals;
    return {
      activeText: profiled.sittings.length
        ? `${duration(profiled.activeMs)} over ${plural(profiled.sittings.length, 'sitting')}`
        : 'nothing recorded yet',
      paceRows: layers.map(({ id, label }) => ({ layer: id, label, text: paceText(pace[id]) })),
      confirmedText: confirmed
        ? `${plural(confirmed, 'line')} confirmed in bulk, not counted in your pace`
        : null,
      pacedLayers: listed(layers.filter(layer => pace[layer.id]).map(layer => layer.label)),
      plannedLayers: listed(layers.filter(layer => !pace[layer.id]).map(layer => layer.label)),
    };
  }

  const QUARTERS = ['', '¼', '½', '¾'];

  function pathTimeText(minutes) {
    const whole = Math.max(1, Math.round(minutes));
    if (whole < 60) return `about ${plural(whole, 'minute')}`;
    const quarters = Math.round(minutes / 15);
    const hours = Math.floor(quarters / 4);
    return `about ${hours}${QUARTERS[quarters % 4]} ${quarters === 4 ? 'hour' : 'hours'}`;
  }

  const ReviewPace = {
    recordsOf, sittings, gestures, profile, paceByLayer, hoursLeft, pathMinutes, pathTimeText, describe, duration,
    SITTING_GAP_MS, BULK_LINES_PER_HOUR, MIN_PACED_LINES, MIN_PACED_MINUTES,
    PROSE_WORDS_PER_MINUTE, SECONDS_PER_FIGURE, PLANNING_RATES, SENSITIVITY_CUTOFFS,
  };
  if (typeof module === 'object' && module.exports) module.exports = ReviewPace;
  else root.ReviewPace = ReviewPace;
})(typeof window !== 'undefined' ? window : globalThis);
