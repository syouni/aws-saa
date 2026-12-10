const test = require('node:test');
const assert = require('node:assert/strict');
const { checkCatalog } = require('../scripts/catalog-health.cjs');

const config = {
  url: 'https://catalogfixture.supabase.co',
  publishableKey: 'sb_publishable_test_fixture'
};

test('asks for a single published question ID, with no login or writes', async () => {
  let requests = 0;
  const results = await checkCatalog(config, async (url, options) => {
    requests += 1;
    assert.equal(url.origin, config.url);
    const track = url.searchParams.get('track')?.slice(3) ?? 'saa';
    assert.equal(url.pathname, track === 'saa' ? '/rest/v1/saa_catalog_questions' : '/rest/v1/study_cert_questions');
    assert.equal(url.searchParams.get('is_published'), 'eq.true');
    assert.equal(url.searchParams.get('select'), 'id');
    assert.equal(url.searchParams.get('limit'), '1');
    assert.equal(options.method, 'GET');
    assert.equal(options.headers.apikey, config.publishableKey);
    assert.equal(options.headers.Authorization, undefined);
    assert.equal(options.body, undefined);
    assert.equal(options.redirect, 'error');
    return Response.json([{ id: track + '-v1-001' }]);
  });
  assert.equal(requests, 4);
  assert.deepEqual(results, ['saa', 'dva', 'sap', 'dop'].map(track => ({ track, ok: true })));
});

test('reports a paused project, wrong track, empty catalog and timeout separately', async () => {
  const results = await checkCatalog(config, async url => {
    switch (url.searchParams.get('track')) {
      case 'eq.dva': return Response.json([{ id: 'sap-v1-001' }]);
      case 'eq.sap': return Response.json([]);
      case 'eq.dop': throw new Error('test network timeout');
      default: return new Response(null, { status: 540 });
    }
  });
  assert.match(results[0].error, /paused.*540/);
  assert.match(results[1].error, /No valid published question/);
  assert.match(results[2].error, /No valid published question/);
  assert.match(results[3].error, /timeout/);
});

test('rejects an administrative key or an unexpected destination before any request', async () => {
  let requests = 0;
  const fetcher = async () => { requests += 1; };
  await assert.rejects(checkCatalog({ ...config, publishableKey: 'sb_secret_test' }, fetcher), /publishable key/);
  await assert.rejects(checkCatalog({ ...config, url: 'https://other.example' }, fetcher), /hosted Supabase URL/);
  assert.equal(requests, 0);
});
