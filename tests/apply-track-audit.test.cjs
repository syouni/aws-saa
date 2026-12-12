'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const {prepare} = require('../scripts/apply-track-audit.cjs');
const {displayFor, fingerprint, reviewFingerprint} = require('../saa-plain.js');

const oldSource = 'https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html';
const reviewedSource = 'https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-inventory.html';
const supplement = 'https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3';

function fixture(track) {
  const catalog = Array.from({length: 500}, (_, i) => ({
    id: track + '-v1-' + String(i + 1).padStart(3, '0'),
    track, domain: 'example', prompt: '原题 ' + i, explanation: '原专业解释 ' + i,
    choices: i === 0 ? ['甲', '乙', '丙', '丁', '戊'] : ['甲', '乙', '丙', '丁'],
    correct: i === 0 ? [1, 3] : [1],
    option_reasons: i === 0 ? ['甲的理由', '乙的理由', '丙的理由', '丁的理由', '戊的理由'] : ['甲的理由', '乙的理由', '丙的理由', '丁的理由'],
    review_source: oldSource,
  }));
  const q = catalog[0], pass = catalog[1];
  const originalExample = {title: '保留的例子', roles: '程序负责检查', steps: ['收到旧任务', '检查请求', '返回结果'], limit: '别覆盖原数据'};
  const manifest = {version: 1, track, entries: Object.fromEntries(catalog.map((question) => [
    question.id, {revision: fingerprint(question), scene: '看题目', why: '根据条件判断', trap: '区分同名功能'},
  ]))};
  Object.assign(manifest.entries[q.id], {prompt: '学员看到的旧题', choices: ['旧甲', '旧乙', '旧丙', '旧丁', '旧戊']});
  manifest.entries[pass.id].example = originalExample;
  const source = '# 教学例子\n002|保留的例子|程序负责检查|收到旧任务 → 检查请求 → 返回结果|别覆盖原数据\n';
  const evidence = (question, position) => ({
    id: question.id, position, status: 'pass', answer: [...question.correct],
    canonicalRevision: fingerprint(question), canonicalReviewRevision: reviewFingerprint(question),
    displayRevision: fingerprint(displayFor(question, manifest.entries[question.id], track)),
    condition: '需要补齐关键限制条件',
    sources: [reviewedSource],
    evidence: question.choices.map((_, i) => '逐项评估选项 ' + i),
  });
  const example = {title: '改好的例子', roles: '对象清单把信息记下来', steps: ['读入对象', '收集元数据', '交付清单'], limit: '不会改写原对象'};
  const record = {
    ...evidence(q, 1), status: 'fix', answer: ['B', 'D'], issue: '选项语句缺失具体边界',
    plain: {prompt: '可读的新题', choices: ['新甲', '新乙', '新丙', '新丁', '新戊'], trap: '不要替代原题评分',
      professional: {previous: q.explanation, text: '新版专业、可引用的解释'},
      optionReasons: ['新理由甲', '新理由乙', '新理由丙', '新理由丁', '新理由戊'], reviewSource: reviewedSource,
    },
    example,
    upstreamSources: [supplement],
  };
  const records = [record, evidence(pass, 2)];
  return {track, q, catalog, manifest, source, records};
}

test('track waves isolate authoring and exact display to selected IDs across 500 × 3 canonical rows', () => {
  for (const track of ['dva', 'sap', 'dop']) {
    const {q, catalog, manifest, source, records} = fixture(track);
    const before = structuredClone({catalog, manifest, records});
    const after = prepare(track, catalog, manifest, source, records, 1, 2);
    assert.deepEqual(after.counts, {fix: 1, pass: 1, inconclusive: 0});
    assert.equal(after.alternatives, 9);
    assert.deepEqual(after.touched, [q.id]);
    assert.equal(after.source, source + '001|改好的例子|对象清单把信息记下来|读入对象 → 收集元数据 → 交付清单|不会改写原对象\n');
    assert.deepEqual({catalog, manifest, records}, before);
    const row = after.manifest.entries[q.id];
    assert.deepEqual(row.example, records[0].example);
    const visible = displayFor(q, row, track);
    assert.deepEqual(visible.choices, records[0].plain.choices);
    assert.deepEqual(visible.option_reasons, records[0].plain.optionReasons);
    assert.equal(visible.explanation, records[0].plain.professional.text);
    assert.equal(visible.review_source, reviewedSource);
    assert.strictEqual(visible.correct, q.correct);
    for (const candidate of catalog.slice(1)) {
      const id = candidate.id;
      assert.deepEqual(after.manifest.entries[id], manifest.entries[id]);
      assert.deepEqual(displayFor(candidate, after.manifest.entries[id], track), displayFor(candidate, manifest.entries[id], track));
    }
  }
});

test('shields old snapshots even when only original reasons or only original choice order changed', () => {
  const {q, track, catalog, manifest, source, records} = fixture('dop');
  const row = prepare(track, catalog, manifest, source, records, 1, 2).manifest.entries[q.id];
  for (const historic of [
    {...q, explanation: '历史专业解释'},
    {...q, option_reasons: q.option_reasons.map((v) => v + '（历史）')},
    {...q, choices: q.choices.slice().reverse()},
    {...q, correct: [0, 2]},
    {...q, review_source: 'https://docs.aws.amazon.com/AmazonS3/latest/userguide/different.html'},
  ]) assert.strictEqual(displayFor(historic, row, track), historic);
  assert.strictEqual(displayFor(q, row, 'sap'), q);
});

test('rejects partial ranges, stale display/canonical technical revisions and grading changes', () => {
  const {q, track, catalog, manifest, source, records} = fixture('sap');
  const run = (data = records, input = catalog, previous = manifest, file = source) => prepare(track, input, previous, file, data, 1, 2);
  const change = (delta) => [{...records[0], ...delta}, records[1]];
  assert.throws(() => run(records.slice(0, 1)), /Incomplete audited range/);
  assert.throws(() => run(records, catalog.slice(0, 499)), /complete 500-question public snapshot/);
  assert.throws(() => run([records[1], records[0]]), /Wrong audited ordinal/);
  assert.throws(() => run(change({answer: ['B', 'E']})), /canonical answer changed/);
  assert.throws(() => run(change({canonicalReviewRevision: 'ffffffff'})), /stale canonical technical/);
  assert.throws(() => run(change({canonicalRevision: 'ffffffff'})), /stale canonical question/);
  assert.throws(() => run(change({displayRevision: undefined})), /superseded or unrecorded/);
  assert.throws(() => run(change({displayedProfessional: '过时的展示解析'})), /audited technical display was superseded/);
  assert.throws(() => run(change({displayReviewRevision: 'ffffffff'})), /audited technical display fingerprint was superseded/);
  assert.throws(() => run(change({optionOrder: [...q.choices].reverse()})), /audited option text or ordering was superseded/);
  assert.throws(() => run(records, catalog, {...manifest, entries: {...manifest.entries,
    [q.id]: {...manifest.entries[q.id], choices: manifest.entries[q.id].choices.slice().reverse()},
  }}), /superseded or unrecorded/);
  assert.throws(() => run(change({plain: {...records[0].plain, correct: [1]}})), /presentation-only/);
  assert.throws(() => run(change({plain: {...records[0].plain, optionReasons: ['不充足']}})), /distinct rationale/);
  assert.throws(() => run(change({evidence: []})), /independently assessed alternatives/);
  assert.throws(() => run(records, catalog, manifest, source.replace('保留的例子', '不一致的例子')), /committed source/);
});

test('separates supplemental authorities from links displayed as AWS documentation', () => {
  const {track, catalog, manifest, source, records} = fixture('dva');
  const run = (delta) => prepare(track, catalog, manifest, source, [{...records[0], ...delta}, records[1]], 1, 2);
  assert.throws(() => run({sources: [supplement]}), /reviewed AWS primary links/);
  assert.throws(() => run({upstreamSources: ['javascript:alert(1)']}), /separate HTTPS/);
  assert.throws(() => run({plain: {...records[0].plain, reviewSource: supplement}}), /reviewed AWS links/);
  assert.throws(() => run({example: {...records[0].example, limit: '界限|错误'}}), /invalid authored/);
});

test('a prior example remains as authored when polishing unrelated text for the same question', () => {
  const {track, catalog, manifest, source, records} = fixture('dop');
  const patch = {...records[1], status: 'fix', issue: '一句话读不懂', plain: {why: '更清楚的步骤'}};
  const after = prepare(track, catalog, manifest, source, [patch], 2, 2);
  assert.equal(after.source, source);
  assert.deepEqual(after.manifest.entries[patch.id].example, manifest.entries[patch.id].example);
  assert.equal(after.manifest.entries[patch.id].why, '更清楚的步骤');
});
