const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { runInNewContext } = require('node:vm');

const tracks = ['saa', 'dva', 'sap', 'dop'];

function readConfig() {
  // Reuse the same public project configuration as the browser.
  const source = readFileSync(join(__dirname, '..', 'practice-config.js'), 'utf8');
  const window = {};
  runInNewContext(source, { window }, { timeout: 500 });
  return window.SAA_SUPABASE;
}

async function checkCatalog(config = readConfig(), fetcher = fetch) {
  if (!/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(config?.url) ||
      !/^sb_publishable_[A-Za-z0-9_-]+$/.test(config?.publishableKey)) {
    throw new Error('The browser configuration must contain a hosted Supabase URL and a publishable key.');
  }

  return Promise.all(tracks.map(async track => {
    const table = track === 'saa' ? 'saa_catalog_questions' : 'study_cert_questions';
    const endpoint = new URL('/rest/v1/' + table, config.url);
    endpoint.search = new URLSearchParams({ select: 'id', limit: '1', is_published: 'eq.true' });
    if (track !== 'saa') endpoint.searchParams.set('track', 'eq.' + track);
    try {
      const response = await fetcher(endpoint, {
        method: 'GET',
        headers: { apikey: config.publishableKey, Accept: 'application/json' },
        redirect: 'error',
        signal: AbortSignal.timeout(12_000)
      });
      if (!response.ok) {
        return { track, error: response.status === 540 ? 'Supabase project is paused (HTTP 540)' : 'HTTP ' + response.status };
      }
      const rows = await response.json();
      if (!Array.isArray(rows) || rows.length !== 1 ||
          !new RegExp('^' + track + '-v1-[0-9]{3}$').test(rows[0]?.id)) {
        return { track, error: 'No valid published question returned' };
      }
      return { track, ok: true };
    } catch {
      return { track, error: 'Network, timeout or unreadable response' };
    }
  }));
}

async function main() {
  const results = await checkCatalog();
  for (const result of results) {
    const message = result.track.toUpperCase() + ': ' + (result.error ?? 'public catalog reachable');
    if (result.error) console.error(message);
    else console.log(message);
  }
  if (results.some(result => result.error)) process.exitCode = 1;
}

if (require.main === module) {
  main().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
  });
}

module.exports = { checkCatalog };
