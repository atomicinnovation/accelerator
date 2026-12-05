'use strict';

const fs = require('node:fs');
const path = require('node:path');
const ReviewPace = require(path.join(__dirname, '..', 'assets', 'review-pace.js'));
const ReviewCoverage = require(path.join(__dirname, '..', 'assets', 'review-coverage.js'));

const USAGE = 'usage: profile_review.js <content.json> <records.json> [--json]';
const UNREADABLE = 2;
const LISTED_GESTURE_LINES = 500;
const MAIN_KINDS = 3;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function layerPlacer(content) {
  const known = new Map((content.files || []).map(file => [file.path, file.layer]));
  const ruled = (content.layers || []).filter(layer => !layer.fallback);
  const fallback = (content.layers || []).find(layer => layer.fallback);
  return filePath => known.get(filePath)
    || (ruled.find(layer => (layer.match || []).some(rule => new RegExp(rule).test(filePath))) || {}).id
    || (fallback ? fallback.id : 'unplaced');
}

function claimLookup(content) {
  const byTarget = new Map(ReviewCoverage.readingClaimsIn(content).map(claim => [claim.by.target, claim]));
  return target => byTarget.get(target);
}

function planningRateOf(files) {
  const lines = files.reduce((sum, file) => sum + file.add + file.del, 0);
  const hours = ReviewPace.hoursLeft(files, () => 0, {});
  return hours ? lines / hours : null;
}

function reportOf(content, records) {
  const profiled = ReviewPace.profile(records, { claimOf: claimLookup(content), layerOf: layerPlacer(content) });
  const layers = content.layers || [];
  const rank = id => { const at = layers.findIndex(layer => layer.id === id); return at < 0 ? layers.length : at; };
  const byLayer = Object.fromEntries(Object.entries(profiled.byLayer)
    .sort(([a], [b]) => rank(a) - rank(b) || (a < b ? -1 : 1))
    .map(([id, tally]) => [id, {
      label: (layers.find(layer => layer.id === id) || { label: id }).label,
      ...tally,
      planningRate: planningRateOf((content.files || []).filter(file => file.layer === id)),
    }]));
  return {
    pr: content.pr || {},
    records: records.length,
    sittings: profiled.sittings,
    activeMs: profiled.activeMs,
    byLayer,
    totals: profiled.totals,
    bulkCutoff: ReviewPace.BULK_LINES_PER_HOUR,
    sensitivity: profiled.sensitivity,
    confirmedGestures: profiled.gestures
      .filter(gesture => gesture.reading === 'confirmed' && (gesture.records > 1 || gesture.lines > LISTED_GESTURE_LINES))
      .map(({ at, records: saved, lines, kinds }) => ({ at, records: saved, lines, kinds })),
  };
}

const counted = n => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const two = n => String(n).padStart(2, '0');

function duration(ms) {
  const minutes = Math.round(ms / 60000);
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours} h ${minutes % 60} min` : `${minutes} min`;
}

function day(iso) {
  const at = new Date(iso);
  return `${at.getUTCDate()} ${MONTHS[at.getUTCMonth()]}`;
}
const clock = iso => { const at = new Date(iso); return `${two(at.getUTCHours())}:${two(at.getUTCMinutes())}`; };
const clockToSecond = iso => `${clock(iso)}:${two(new Date(iso).getUTCSeconds())}`;
const mainKinds = kinds => Object.entries(kinds).slice(0, MAIN_KINDS).map(([kind, n]) => `${kind} ${n}`).join(', ');
const pace = linesPerHour => (linesPerHour === null ? 'not enough yet' : counted(linesPerHour));
const row = cells => `| ${cells.join(' | ')} |`;
const header = (...cells) => [row(cells), row(cells.map(() => '---'))];

function summary(report) {
  const { totals } = report;
  return [
    '## Summary',
    '',
    ...header('Measure', 'Value'),
    row(['Records', counted(report.records)]),
    row(['Sittings', counted(report.sittings.length)]),
    row(['Active time', duration(report.activeMs)]),
    row(['Lines first read', counted(totals.read)]),
    row(['Read at a measurable pace', counted(totals.paced)]),
    row(['Confirmed in bulk', counted(totals.confirmed)]),
    row(['Read but untimed', counted(totals.untimed)]),
    row(['Pace over every layer', pace(totals.linesPerHour) + (totals.linesPerHour === null ? '' : ' lines an hour')]),
  ];
}

function sittingsTable(report) {
  return [
    '## Sittings',
    '',
    'A sitting ends where saves stop for more than 45 minutes. Its active time runs from its first save to its last, so reading done before the first save of a sitting is not counted.',
    '',
    ...header('#', 'Start', 'End', 'Duration', 'Saves', 'Main kinds'),
    ...report.sittings.map((sitting, i) => row([
      i + 1,
      `${day(sitting.from)} ${clock(sitting.from)}`,
      day(sitting.to) === day(sitting.from) ? clock(sitting.to) : `${day(sitting.to)} ${clock(sitting.to)}`,
      duration(sitting.activeMs),
      sitting.saves,
      mainKinds(sitting.kinds),
    ])),
  ];
}

function paceTable(report) {
  const tallyRow = (label, tally, planningRate) => row([
    label, counted(tally.read), counted(tally.paced), (tally.pacedMs / 3600000).toFixed(2), pace(tally.linesPerHour),
    counted(tally.confirmed), counted(tally.untimed), planningRate === null ? '—' : counted(planningRate),
  ]);
  return [
    '## Pace by layer',
    '',
    `Each changed line counts once, for the first verdict that claims it. A verdict's time runs from the previous verdict that read lines in the same sitting. A verdict is confirmed in bulk, and left out of the pace, when it was given together with others, when it is on a bulk passage, or when it read faster than ${counted(report.bulkCutoff)} lines an hour. The first verdict of a sitting has no measurable time, so its lines are read but untimed. A layer has a pace once it has ${ReviewPace.MIN_PACED_LINES} paced lines over ${ReviewPace.MIN_PACED_MINUTES} minutes. The planning rate is the one the page uses for the layer's files until it has a pace.`,
    '',
    ...header('Layer', 'Lines read', 'Paced lines', 'Paced hours', 'Lines an hour', 'Confirmed', 'Untimed', 'Planning rate'),
    ...Object.values(report.byLayer).map(tally => tallyRow(tally.label, tally, tally.planningRate)),
    tallyRow('**Every layer**', report.totals, null),
  ];
}

function sensitivityTable(report) {
  const cutoffText = cutoff => (cutoff === null || cutoff === Infinity ? 'No cutoff' : `${counted(cutoff)} lines an hour`)
    + (cutoff === report.bulkCutoff ? ' (in use)' : '');
  return [
    '## Bulk cutoff sensitivity',
    '',
    'How the pace over every layer moves with the speed above which a verdict counts as confirmed in bulk. Verdicts given together, or on a bulk passage, are confirmed at every cutoff.',
    '',
    ...header('Bulk cutoff', 'Paced lines', 'Paced hours', 'Lines an hour'),
    ...report.sensitivity.map(each => row([
      cutoffText(each.cutoff), counted(each.pacedLines), each.pacedHours.toFixed(2),
      each.linesPerHour === null ? '—' : counted(each.linesPerHour),
    ])),
  ];
}

function confirmedTable(report) {
  const listed = report.confirmedGestures;
  return [
    '## Confirmed gestures',
    '',
    `Each confirmed gesture that saved more than one record at once, or first read more than ${LISTED_GESTURE_LINES} lines. Times are UTC.`,
    '',
    ...(listed.length
      ? [
        ...header('Saved', 'Records', 'Lines', 'Kinds'),
        ...listed.map(gesture => row([
          `${day(gesture.at)} ${clockToSecond(gesture.at)}`, gesture.records, counted(gesture.lines), mainKinds(gesture.kinds),
        ])),
      ]
      : ['None.']),
  ];
}

function markdownOf(report) {
  const { number, head } = report.pr;
  const title = `# Review profile${number ? `: PR ${number}` : ''}${head ? ` at ${head.slice(0, 7)}` : ''}`;
  return [title, '', ...[summary, sittingsTable, paceTable, sensitivityTable, confirmedTable]
    .flatMap(section => [...section(report), ''])].join('\n');
}

class Unreadable extends Error {}

function readJson(file, what) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Unreadable(`cannot read ${what} from ${file}: ${error.message}`);
  }
}

function readRecords(file) {
  const exported = readJson(file, 'records');
  if (!exported || typeof exported !== 'object') throw new Unreadable(`cannot read records from ${file}: neither a list nor a map of records`);
  return ReviewPace.recordsOf(exported);
}

function main(argv) {
  const asJson = argv.includes('--json');
  const files = argv.filter(arg => arg !== '--json');
  if (files.length !== 2 || files.some(arg => arg.startsWith('--'))) {
    process.stderr.write(`${USAGE}\n`);
    return UNREADABLE;
  }
  try {
    const report = reportOf(readJson(files[0], 'content'), readRecords(files[1]));
    process.stdout.write(asJson ? `${JSON.stringify(report, null, 2)}\n` : markdownOf(report));
    return 0;
  } catch (error) {
    if (!(error instanceof Unreadable)) throw error;
    process.stderr.write(`profile_review.js: ${error.message}\n`);
    return UNREADABLE;
  }
}

if (require.main === module) process.exitCode = main(process.argv.slice(2));
module.exports = { layerPlacer, claimLookup, reportOf, markdownOf };
