'use strict';

const fs = require('node:fs');
const path = require('node:path');
const ReviewPace = require(path.join(__dirname, '..', 'assets', 'review-pace.js'));
const ReviewCoverage = require(path.join(__dirname, '..', 'assets', 'review-coverage.js'));
const ReviewActivity = require(path.join(__dirname, '..', 'assets', 'review-activity.js'));
const TargetRenames = require(path.join(__dirname, '..', 'assets', 'target-renames.js'));

const USAGE = 'usage: profile_review.js <content.json> <records.json> [--activity <activity.json>] [--json]';
const UNREADABLE = 2;
const LISTED_GESTURE_LINES = 500;
const MAIN_KINDS = 3;
const LISTED_UNMARKED = 50;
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

const byLongest = totals => Object.fromEntries(Object.entries(totals)
  .sort(([a, aMs], [b, bMs]) => bMs - aMs || (a < b ? -1 : 1)));

const passagesIn = chapter => chapter.passages || chapter.stops || [];
const namesPassage = (item, passage) => [`passage:${passage.id}`, `stop:${passage.id}`].includes(item);

function labelIn(content, item) {
  const passage = (content.chapters || []).flatMap(passagesIn).find(each => namesPassage(item, each));
  const chapter = (content.chapters || []).find(each => `chapter:${each.id}` === item);
  return (passage && passage.title) || (chapter && chapter.title) || null;
}

function activitySittings(sittings, spans) {
  const within = (sitting, span) => {
    const from = Date.parse(span.from);
    return from >= Date.parse(sitting.from) - ReviewPace.SITTING_GAP_MS && from <= Date.parse(sitting.to) + ReviewPace.SITTING_GAP_MS;
  };
  const owner = span => sittings.findIndex(sitting => within(sitting, span));
  const activeIn = at => spans.filter(span => owner(span) === at).reduce((ms, span) => ms + span.activeMs, 0);
  return {
    bySitting: sittings.map((sitting, at) => ({ from: sitting.from, savedMs: sitting.activeMs, activeMs: activeIn(at) })),
    outsideSittingsMs: activeIn(-1),
  };
}

function activityOf(content, records, sittings, documents) {
  const dwell = ReviewActivity.dwell(documents);
  const renames = content.targetRenames || {};
  const recordOf = item => records.find(record => record.target === item || record.target === renames[item]);
  return {
    activeMs: dwell.activeMs,
    ...activitySittings(sittings, dwell.spans),
    byRoute: byLongest(dwell.byRoute),
    byItem: byLongest(dwell.byItem),
    openedNotMarked: ReviewActivity.openedNotMarked(dwell.byItem, records, renames).slice(0, LISTED_UNMARKED)
      .map(each => ({ ...each, label: (recordOf(each.item) || {}).label || labelIn(content, each.item) })),
  };
}

function reportOf(content, exportedRecords, activity = []) {
  const records = TargetRenames.asGiven(exportedRecords, content.targetRenames);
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
    ...(activity.length ? { activity: activityOf(content, records, profiled.sittings, activity) } : {}),
  };
}

const counted = n => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const two = n => String(n).padStart(2, '0');

const { duration } = ReviewPace;
const dwellTime = ms => (ms < 60000 ? `${Math.round(ms / 1000)} s` : duration(ms));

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

function activityTimeTable({ sittings, activity }) {
  return [
    '## Active time from activity',
    '',
    'The time the page was open, in view and in use, recorded as the reviewer worked, beside the time between each sitting\'s first save and its last. Activity is placed in the sitting whose saves it falls within 45 minutes of.',
    '',
    ...header('#', 'Start', 'From saves', 'From activity'),
    ...activity.bySitting.map((sitting, i) => row([
      i + 1, `${day(sitting.from)} ${clock(sitting.from)}`, duration(sitting.savedMs), dwellTime(sitting.activeMs),
    ])),
    ...(activity.outsideSittingsMs ? [row(['—', 'Outside any sitting', '—', dwellTime(activity.outsideSittingsMs)])] : []),
    row(['', '**In all**', duration(sittings.reduce((ms, sitting) => ms + sitting.activeMs, 0)), dwellTime(activity.activeMs)]),
  ];
}

function dwellTable({ activity }) {
  return [
    '## Dwell by view',
    '',
    ...header('View', 'Time'),
    ...Object.entries(activity.byRoute).map(([route, ms]) => row([route, dwellTime(ms)])),
  ];
}

function unmarkedTable({ activity }) {
  const listed = activity.openedNotMarked;
  return [
    '## Opened but not marked',
    '',
    `Items that take a verdict, opened and given neither a verdict nor a line read, longest first, up to ${LISTED_UNMARKED}.`,
    '',
    ...(listed.length
      ? [...header('Item', 'Time', 'What it is'), ...listed.map(each => row([each.item, dwellTime(each.activeMs), each.label || '—']))]
      : ['None.']),
  ];
}

function markdownOf(report) {
  const { number, head } = report.pr;
  const title = `# Review profile${number ? `: PR ${number}` : ''}${head ? ` at ${head.slice(0, 7)}` : ''}`;
  const sections = [summary, sittingsTable, paceTable, sensitivityTable, confirmedTable,
    ...(report.activity ? [activityTimeTable, dwellTable, unmarkedTable] : [])];
  return [title, '', ...sections.flatMap(section => [...section(report), ''])].join('\n');
}

class Unreadable extends Error {}

function readJson(file, what) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'));
  } catch (error) {
    throw new Unreadable(`cannot read ${what} from ${file}: ${error.message}`);
  }
}

const copiedFromThePage = exported => !Array.isArray(exported) && Array.isArray(exported.reviews);

function readRecords(file) {
  const exported = readJson(file, 'records');
  if (!exported || typeof exported !== 'object') throw new Unreadable(`cannot read records from ${file}: neither a list nor a map of records`);
  return copiedFromThePage(exported)
    ? { records: ReviewPace.recordsOf(exported.reviews), activity: exported.activity || [] }
    : { records: ReviewPace.recordsOf(exported), activity: [] };
}

function readActivity(file) {
  const documents = readJson(file, 'activity');
  if (!Array.isArray(documents)) throw new Unreadable(`cannot read activity from ${file}: not a list of activity documents`);
  return documents;
}

function argumentsOf(argv) {
  const asJson = argv.includes('--json');
  const rest = argv.filter(arg => arg !== '--json');
  const at = rest.indexOf('--activity');
  const activityFile = at < 0 ? null : rest[at + 1];
  const files = at < 0 ? rest : rest.filter((_, i) => i !== at && i !== at + 1);
  const understood = files.length === 2 && !files.some(arg => arg.startsWith('--')) && (at < 0 || !!activityFile);
  return understood ? { asJson, files, activityFile } : null;
}

function main(argv) {
  const given = argumentsOf(argv);
  if (!given) {
    process.stderr.write(`${USAGE}\n`);
    return UNREADABLE;
  }
  const { asJson, files, activityFile } = given;
  try {
    const { records, activity } = readRecords(files[1]);
    const report = reportOf(readJson(files[0], 'content'), records, activityFile ? readActivity(activityFile) : activity);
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
