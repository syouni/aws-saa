'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const DOMAIN_QUOTAS = [20, 17, 15, 13];
const EARLY = 6;
const LATE = 4;
const EXPECTED_SCENARIOS = 473;
const EXPECTED_LENGTH = 65;
const SEED = 0x20261209;

function randomGenerator(seed) {
  let state = seed >>> 0;
  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return (state >>> 0) / 0x100000000;
  };
}

function shuffle(items, random) {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

// Version 1 uses the originally fixed 473-item pool, not later practice-only additions.
const isPlanScenario = row => row.category === 'scenario' && row.is_published !== false
  && !/^saa-v1-5(?:5[2-9]|6[0-5])$/.test(row.id);

function generate(rows) {
  const catalog = rows.filter(isPlanScenario);
  assert.equal(catalog.length, EXPECTED_SCENARIOS, 'Use the 473-item active scenario snapshot');
  const ids = new Set();
  const groups = DOMAIN_QUOTAS.map(() => []);
  for (const {id, domain} of catalog) {
    assert.match(id, /^saa-v1-\d{3}$/);
    assert.ok(Number.isInteger(domain) && domain >= 1 && domain <= 4, 'Invalid domain');
    assert.ok(!ids.has(id), 'Duplicate source ID: ' + id);
    ids.add(id);
    groups[domain - 1].push(id);
  }
  const random = randomGenerator(SEED);
  // Sorting before seeded randomization makes this independent of input order.
  groups.forEach(group => shuffle(group.sort(), random));
  const early = Array.from({length: EARLY}, () => []);
  const late = Array.from({length: LATE}, () => []);
  const supply = Array.from({length: EARLY}, () => DOMAIN_QUOTAS.map(() => []));
  const need = Array.from({length: LATE}, () => [...DOMAIN_QUOTAS]);
  const sharedByEarly = Array(EARLY).fill(0);
  const positions = Array.from({length: EARLY}, (_, i) => i);

  for (let domain = 0; domain < DOMAIN_QUOTAS.length; domain++) {
    const quota = DOMAIN_QUOTAS[domain];
    assert.ok(groups[domain].length >= EARLY * quota);
    assert.ok(groups[domain].length <= (EARLY + LATE) * quota);
    for (let n = 0; n < EARLY; n++) {
      supply[n][domain] = groups[domain].splice(0, quota);
      early[n].push(...supply[n][domain]);
    }
    // Rotate the first receiver so extra fresh items are distributed, not front-loaded.
    for (let i = 0; i < groups[domain].length; i++) {
      const receiver = (domain + i) % LATE;
      late[receiver].push(groups[domain][i]);
      need[receiver][domain]--;
    }
  }

  for (let n = 0; n < LATE; n++) {
    const shared = Array(EARLY).fill(0);
    const sharedInDomain = Array.from({length: EARLY}, () => DOMAIN_QUOTAS.map(() => 0));
    const tieOrder = shuffle([...positions], random);
    while (need[n].some(count => count > 0)) {
      // Round-robin domains to interleave allocation before pair budgets fill.
      for (let domain = 0; domain < DOMAIN_QUOTAS.length; domain++) {
        if (need[n][domain] <= 0) continue;
        const available = tieOrder.filter(earlyIndex => supply[earlyIndex][domain].length);
        available.sort((a, b) =>
          shared[a] - shared[b] ||
          sharedInDomain[a][domain] - sharedInDomain[b][domain] ||
          sharedByEarly[a] - sharedByEarly[b]
        );
        assert.ok(available.length, 'Not enough early domain questions to share');
        const source = available[0];
        late[n].push(supply[source][domain].pop());
        need[n][domain]--;
        shared[source]++;
        sharedInDomain[source][domain]++;
        sharedByEarly[source]++;
      }
    }
  }

  const papers = [...early, ...late].map((selected, index) => ({
    id: index + 1,
    ids: shuffle(selected, random)
  }));
  return {version: 1, papers};
}

function verify(plan, rows) {
  assert.equal(plan.version, 1);
  assert.equal(plan.papers.length, EARLY + LATE);
  const source = new Map(rows.filter(isPlanScenario).map(q => [q.id, q.domain]));
  assert.equal(source.size, EXPECTED_SCENARIOS);
  const all = new Map();
  const overlaps = [];
  const setPerPaper = plan.papers.map(({id, ids}, index) => {
    assert.equal(id, index + 1);
    assert.equal(ids.length, EXPECTED_LENGTH);
    assert.equal(new Set(ids).size, ids.length);
    const counts = DOMAIN_QUOTAS.map(() => 0);
    for (const q of ids) {
      assert.ok(source.has(q), 'Not an active scenario: ' + q);
      counts[source.get(q) - 1]++;
      all.set(q, (all.get(q) || 0) + 1);
    }
    assert.deepEqual(counts, DOMAIN_QUOTAS);
    return new Set(ids);
  });
  for (let a = 0; a < setPerPaper.length; a++) {
    for (let b = a + 1; b < setPerPaper.length; b++) {
      const overlap = [...setPerPaper[a]].filter(q => setPerPaper[b].has(q)).length;
      if (a < EARLY && b < EARLY || a >= EARLY && b >= EARLY) assert.equal(overlap, 0);
      else {
        assert.ok(overlap === 7 || overlap === 8, 'Unbalanced cross-group overlap');
        overlaps.push(overlap);
      }
    }
  }
  assert.equal(all.size, EXPECTED_SCENARIOS);
  for (const n of all.values()) assert.ok(n === 1 || n === 2);
  assert.equal([...all.values()].filter(n => n === 2).length, 177);
  return {papers: plan.papers.length, unique: all.size, repeated: 177, maxOverlap: Math.max(...overlaps)};
}

if (require.main === module) {
  const path = process.argv[2];
  if (!path) throw new Error('Usage: node scripts/generate-mock-paper-plan.cjs <catalog.json>');
  const source = JSON.parse(fs.readFileSync(path, 'utf8'));
  const plan = generate(source);
  verify(plan, source);
  process.stdout.write(JSON.stringify(plan, null, 2) + '\n');
}

module.exports = {generate, verify};
