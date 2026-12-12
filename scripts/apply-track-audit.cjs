'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {
  courseOf, displayFor, fingerprint, reviewFingerprint, matches, validExample,
} = require('../saa-plain.js');
const {merge: compileExamples} = require('./prepare-track-examples.cjs');

const TRACKS = ['dva', 'sap', 'dop'];
const AWS_HOSTS = new Set(['docs.aws.amazon.com', 'aws.amazon.com', 'awsstatic.com']);
const EDITABLE = new Set([
  'revision', 'reviewRevision', 'scene', 'why', 'trap', 'prompt', 'choices',
  'professional', 'optionReasons', 'reviewSource', 'example',
]);
const letters = 'ABCDE';
const nonempty = (v) => typeof v === 'string' && v.trim() === v && v.length > 0;
const exact = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function httpsURL(raw) {
  if (!nonempty(raw)) return null;
  try {
    const u = new URL(raw);
    return u.protocol === 'https:' && !u.username && !u.password && !u.port && u.pathname !== '/' ? u : null;
  } catch {
    return null;
  }
}

const officialAWS = (raw) => AWS_HOSTS.has(httpsURL(raw)?.hostname);

function observedOptionOrder(q) {
  return {prompt: q.prompt, choices: q.choices, correct: q.correct};
}

function validateEvidence(record, q, status) {
  const {id, sources, upstreamSources = []} = record;
  assert(Array.isArray(sources) && sources.length > 0 && sources.every(officialAWS),
    id + ': sources must be reviewed AWS primary links');
  assert(Array.isArray(upstreamSources) && upstreamSources.every((x) => httpsURL(x) && !officialAWS(x)),
    id + ': supplemental primary links must be separate HTTPS references');
  assert(nonempty(record.condition ?? record.deciding_constraint), id + ': missing deciding condition');
  const evidence = record.evidence ?? record.option_notes;
  const reasons = Array.isArray(evidence) ? evidence : q.choices.map((_, i) => evidence?.[letters[i]]);
  assert.equal(reasons.length, q.choices.length, id + ': incomplete independently assessed alternatives');
  assert(reasons.every((why) => nonempty(why) && why.length >= 6), id + ': missing reason for an alternative');
  if (status === 'fix') assert(nonempty(record.issue), id + ': missing reviewed defect');
}

function prepare(track, catalog, manifest, exampleSource, records, start, end) {
  assert(TRACKS.includes(track), 'Expected dva, sap or dop');
  assert(Array.isArray(catalog) && catalog.length === 500, 'Require the complete 500-question public snapshot');
  assert(Number.isInteger(start) && Number.isInteger(end) && start > 0 && start <= end && end <= 500,
    'Invalid inclusive audited range');
  assert(Array.isArray(records) && records.length === end - start + 1, 'Incomplete audited range');

  const canonical = [...catalog].sort((a, b) => a.id.localeCompare(b.id));
  const ids = canonical.map((q) => q.id);
  assert.equal(new Set(ids).size, 500, 'Duplicate canonical question');
  for (const q of canonical) {
    assert(courseOf(q) === track && (!Object.hasOwn(q, 'track') || q.track === track) &&
      q.is_published !== false && nonempty(q.domain) && nonempty(q.prompt) && nonempty(q.explanation),
      q.id + ': canonical track/scenario mismatch');
    assert(Array.isArray(q.correct) && [1, 2].includes(q.correct.length) &&
      Array.isArray(q.choices) && q.choices.length === q.correct.length + 3 &&
      new Set(q.choices).size === q.choices.length && q.choices.every(nonempty) &&
      q.correct.every((i, j) => Number.isInteger(i) && i >= 0 && i < q.choices.length && (j === 0 || q.correct[j - 1] < i)),
      q.id + ': canonical answer or alternatives invalid');
    assert(Object.hasOwn(q, 'option_reasons') &&
      (q.option_reasons === null || (Array.isArray(q.option_reasons) &&
        q.option_reasons.length === q.choices.length && q.option_reasons.every(nonempty))) &&
      Object.hasOwn(q, 'review_source') && (q.review_source === null || officialAWS(q.review_source)),
      q.id + ': technical snapshot incomplete or no longer canonical');
  }
  // Existing example source must reproduce the committed display before any edit.
  assert.deepEqual(compileExamples(track, catalog, manifest, exampleSource), manifest,
    'Base examples must match their committed source');

  const base = manifest.entries;
  const edited = {...base};
  const exampleLines = exampleSource.trimEnd().split(/\r?\n/);
  const counts = {fix: 0, pass: 0, inconclusive: 0};
  const touched = new Set();
  let alternatives = 0;

  for (const [offset, record] of records.entries()) {
    const position = start + offset, q = canonical[position - 1], id = q.id;
    assert(record?.id === id && record.position === position, 'Wrong audited ordinal/ID: ' + id);
    const status = record.status ?? record.verdict;
    assert(Object.hasOwn(counts, status), id + ': invalid review verdict');
    counts[status]++;
    alternatives += q.choices.length;

    const before = base[id];
    const actual = displayFor(q, before, track);
    assert.equal(record.canonicalRevision ?? record.revision, fingerprint(q), id + ': stale canonical question');
    assert.equal(record.canonicalReviewRevision ?? record.reviewRevision, reviewFingerprint(q),
      id + ': stale canonical technical review');
    if (record.displayed !== undefined) {
      assert.deepEqual(record.displayed, observedOptionOrder(actual), id + ': audited display was superseded');
    }
    if (record.displayRevision !== undefined || record.displayed === undefined) {
      assert.equal(record.displayRevision, fingerprint(actual), id + ': audited display was superseded or unrecorded');
    }
    if (Object.hasOwn(record, 'displayReviewRevision')) assert.equal(record.displayReviewRevision,
      reviewFingerprint(actual), id + ': audited technical display fingerprint was superseded');
    if (Object.hasOwn(record, 'optionOrder')) assert.deepEqual(record.optionOrder, actual.choices,
      id + ': audited option text or ordering was superseded');
    for (const [field, visible] of [['displayedProfessional', 'explanation'],
      ['displayedOptionReasons', 'option_reasons'], ['displayedReviewSource', 'review_source']]) {
      if (Object.hasOwn(record, field)) assert.deepEqual(record[field], actual[visible],
        id + ': audited technical display was superseded: ' + field);
    }
    const answer = record.answer ?? record.key;
    const reviewed = Array.isArray(answer) ? answer : typeof answer === 'string' ? [...answer] : [];
    const canonKey = reviewed.every(Number.isInteger) ? q.correct : q.correct.map((i) => letters[i]);
    assert.deepEqual(reviewed, canonKey, id + ': canonical answer changed');
    validateEvidence(record, q, status);

    if (status !== 'fix') {
      assert(record.plain == null && record.example == null, id + ': non-fix supplied edits');
      continue;
    }
    const draft = record.plain ?? {};
    assert(draft && typeof draft === 'object' && !Array.isArray(draft) &&
      Object.keys(draft).every((key) => EDITABLE.has(key)), id + ': presentation-only fields required');

    // Once edited, even copy-only changes are applied to the exact canonical
    // technical revision, so wrong historical snapshots retain their own copy.
    const candidate = {...before, ...draft, revision: fingerprint(q), reviewRevision: reviewFingerprint(q)};
    if (Object.hasOwn(draft, 'revision')) assert.equal(draft.revision, candidate.revision, id + ': stale overlay revision');
    if (Object.hasOwn(draft, 'reviewRevision')) assert.equal(draft.reviewRevision, candidate.reviewRevision, id + ': stale technical overlay revision');
    if (Object.hasOwn(draft, 'professional')) assert(
      draft.professional && Object.keys(draft.professional).length === 2 &&
      draft.professional.previous === q.explanation && nonempty(draft.professional.text),
      id + ': professional rewrite is not anchored to the original explanation');
    if (Object.hasOwn(draft, 'optionReasons')) assert(Array.isArray(draft.optionReasons) &&
      new Set(draft.optionReasons).size === q.choices.length, id + ': provide one distinct rationale per alternative');
    if (Object.hasOwn(draft, 'reviewSource')) assert(officialAWS(draft.reviewSource) &&
      (draft.reviewSource === before.reviewSource || record.sources.includes(draft.reviewSource)),
      id + ': edited source is not among the reviewed AWS links');

    if (record.example !== undefined && draft.example !== undefined) assert.deepEqual(record.example, draft.example,
      id + ': two conflicting worked examples');
    const example = record.example ?? draft.example;
    if (example !== undefined) {
      assert(validExample(example) && Object.keys(example).length === 4 &&
        [example.title, example.roles, ...example.steps, example.limit].every((s) => !/[|→\r\n]/.test(s)),
        id + ': invalid authored input → action → output example');
      const n = id.slice(-3);
      const line = [n, example.title, example.roles, example.steps.join(' → '), example.limit].join('|');
      const at = exampleLines.findIndex((old) => old.startsWith(n + '|'));
      if (at === -1) exampleLines.push(line); else exampleLines[at] = line;
      candidate.example = example;
    }

    assert(matches(q, candidate, track), id + ': invalid plain notes or wrong exact revision');
    const result = displayFor(q, candidate, track);
    assert.strictEqual(result.correct, q.correct, id + ': grade must continue to use canonical array');
    for (const [field, visible] of [['prompt', 'prompt'], ['choices', 'choices'],
      ['optionReasons', 'option_reasons'], ['reviewSource', 'review_source']]) {
      if (Object.hasOwn(draft, field)) assert.strictEqual(result[visible], draft[field],
        id + ': requested display field ignored: ' + field);
    }
    if (Object.hasOwn(draft, 'professional')) assert.equal(result.explanation, draft.professional.text,
      id + ': professional rewrite was ignored');

    const {revision: _priorRev, reviewRevision: _priorReview, ...priorCopy} = before;
    const {revision: _nextRev, reviewRevision: _nextReview, ...nextCopy} = candidate;
    assert(!exact(priorCopy, nextCopy), id + ': fix has no authored display change');
    const stale = {...q, explanation: q.explanation + '\n[historical version]'};
    assert.strictEqual(displayFor(stale, candidate, track), stale, id + ': historical original was overwritten');
    edited[id] = candidate;
    touched.add(id);
  }

  const source = exampleLines.join('\n') + '\n';
  const next = compileExamples(track, catalog, {...manifest, entries: edited}, source);
  for (const q of canonical) {
    const id = q.id;
    if (touched.has(id)) {
      assert.deepEqual(next.entries[id].example, edited[id].example, id + ': worked example would not render as authored');
    } else {
      assert.deepEqual(next.entries[id], base[id], id + ': out-of-scope display changed');
      assert.deepEqual(displayFor(q, next.entries[id], track), displayFor(q, base[id], track),
        id + ': out-of-scope rendered grade or wording changed');
    }
  }
  return {manifest: next, source, touched: [...touched], counts, alternatives};
}

function serialize(track, manifest) {
  return '{"version":1,"track":' + JSON.stringify(track) + ',"entries":{\n' +
    Object.entries(manifest.entries).map(([id, row]) => JSON.stringify(id) + ':' + JSON.stringify(row)).join(',\n') + '\n}}\n';
}

if (require.main === module) {
  const args = process.argv.slice(2);
  const write = args.includes('--write');
  const [track, catalogPath, lo, hi, ...inputs] = args.filter((a) => a !== '--write');
  assert(TRACKS.includes(track) && catalogPath && inputs.length,
    'Usage: node scripts/apply-track-audit.cjs <dva|sap|dop> <public-catalog.json> <start> <end> <ledger.json> [...] [--write]');
  const root = path.join(__dirname, '..');
  const bankPath = path.join(root, track + '-plain-explanations.json');
  const sourcePath = path.join(root, 'scripts/editorial', track + '-examples.txt');
  const read = (p) => JSON.parse(fs.readFileSync(p, 'utf8'));
  const records = inputs.flatMap((p) => {
    const file = read(p), rows = Array.isArray(file) ? file : file.rows ?? file.entries;
    assert(Array.isArray(rows) && rows.length > 0, 'Invalid audited ledger: ' + p);
    return rows;
  });
  const result = prepare(track, read(catalogPath), read(bankPath), fs.readFileSync(sourcePath, 'utf8'),
    records, Number(lo), Number(hi));
  if (write && result.touched.length) {
    fs.writeFileSync(bankPath, serialize(track, result.manifest));
    fs.writeFileSync(sourcePath, result.source);
  }
  console.log(JSON.stringify({track, range: [Number(lo), Number(hi)], changed: result.touched,
    alternatives: result.alternatives, ...result.counts, wrote: write && result.touched.length > 0}));
}
module.exports = {prepare};
