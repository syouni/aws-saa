'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {draw} = require('../practice-sampler.js');
const {readFileSync} = require('node:fs');
const {runInNewContext} = require('node:vm');
function seeded(seed) {
  return () => {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    return (seed >>> 0) / 0x100000000;
  };
}
const question = id => ({id, correct: [0]});
const ids = result => result.map(q => q.id);
const attempts = (id, outcomes) => outcomes.map((correct, i) => ({
  question_id:id, selected:correct ? [0] : [1], attempt_id:id + '-' + i,
  answered_at:new Date(i * 1000).toISOString()
}));

test('browser global and CommonJS expose the same behavior', () => {
  const context = {window: {}};
  runInNewContext(readFileSync(require.resolve('../practice-sampler.js'), 'utf8'), context);
  const bank = [question('x'), question('y')];
  const sample = context.window.StudyPracticeSampler.draw(bank, [], 1, seeded(6));
  assert.deepEqual(Array.from(sample, q => q.id), ids(draw(bank, [], 1, seeded(6))));
});
test('20 unique eligible questions, varied order, no input mutation', () => {
  const bank = Object.freeze(Array.from({length: 40}, (_, i) => Object.freeze(question('q-' + i))));
  const history = Object.freeze(attempts('ineligible', [false, false]));
  const first = ids(draw(bank, history, undefined, seeded(92714)));
  const next = ids(draw(bank, history, undefined, seeded(654821)));
  assert.equal(first.length, 20);
  assert.equal(new Set(first).size, 20);
  assert.ok(first.every(id => bank.some(q => q.id === id)));
  assert.notDeepEqual(first, next);
  assert.notDeepEqual(first, ids(bank.slice(0, 20)));
});
test('undersized pool, duplicate IDs, short rounds and empty pools', () => {
  const bank = [question('a'), question('b'), question('a')];
  assert.deepEqual(new Set(ids(draw(bank, [], 20, seeded(481)))), new Set(['a', 'b']));
  assert.equal(draw(bank, [], 1, seeded(481)).length, 1);
  assert.equal(draw(bank, [], 0, seeded(481)).length, 0);
  assert.deepEqual(draw([], [], 20, seeded(481)), []);
});
test('bias favors repeated and recent mistakes while keeping new and mastered in rotation', () => {
  const bank = ['fresh', 'rare', 'mastered', 'recent-misses', 'older-misses'].map(question);
  const history = [
    ...attempts('rare', [true]), ...attempts('mastered', [true,true,true,true,true,true]),
    ...attempts('recent-misses', [true,true,true,false,false,false]),
    ...attempts('older-misses', [false,false,false,true,true,true]),
  ].reverse();
  const frequencies = new Map(bank.map(q => [q.id, 0]));
  const random = seeded(77351);
  for (let i = 0; i < 12000; i++) {
    const [q] = draw(bank, history, 1, random);
    frequencies.set(q.id, frequencies.get(q.id) + 1);
  }
  const f = key => frequencies.get(key);
  assert.ok(f('recent-misses') > f('older-misses') * 1.28, JSON.stringify([...frequencies]));
  assert.ok(f('older-misses') > f('fresh') * 1.02);
  assert.ok(f('fresh') > f('rare') * 1.25);
  assert.ok(f('rare') > f('mastered') * 1.20);
  assert.ok(f('mastered') >= 600);
});
test('multi-select follows set semantics; duplicate attempts do not inflate weight', () => {
  const bank = [{id:'a', correct:[1,3]}, question('b')];
  const correct = {question_id:'a', selected:[3,1], attempt_id:'unique'};
  const duplicated = [correct, correct, {...correct, selected:[], attempt_id:'empty'}];
  for (let seed = 7000; seed < 7010; seed++) {
    assert.deepEqual(ids(draw(bank, duplicated, 1, seeded(seed))), ids(draw(bank, [correct], 1, seeded(seed))));
  }
});
