'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {fingerprint,courseOf,matches,validCopy,displayFor}=require('../saa-plain.js');
const allowed=new Set(['id','scene','why','trap','prompt','choices','explanation','issue']);
const tidy=(s,n)=>typeof s==='string'&&s.length>0&&s.length<=n&&s.trim()===s;
// These strings are rendered as text, so Markdown backticks are only editing punctuation.
const plainDisplay=s=>s.replace(/\x60([^\x60\n]+)\x60/g,'$1');

function build(catalog, previous, edits, course='saa') {
  assert.ok(['saa','dva','sap','dop'].includes(course),'Unknown course');
  assert.equal(previous.version,1);
  if(course!=='saa')assert.equal(previous.track,course,'Baseline manifest course mismatch');
  assert.ok(Array.isArray(catalog)&&Array.isArray(edits));
  const known=new Map(catalog.map(q=>[q.id,q]));
  assert.equal(known.size,catalog.length,'Duplicate baseline IDs');
  assert.ok(catalog.every(q=>courseOf(q)===course),'Catalog includes a different course');
  assert.ok(Object.keys(previous.entries).every(id=>courseOf({id})===course),'Manifest includes a different course');
  const entries={...previous.entries}, seen=new Set(), issues=[];
  let displayChanges=0;
  for(const e of edits){
    assert.ok(e&&Object.keys(e).every(k=>allowed.has(k)),'Unexpected editorial fields');
    const q=known.get(e.id);
    assert.ok(q&&Array.isArray(q.choices)&&Array.isArray(q.correct),'Unknown question '+e.id);
    assert.ok(!seen.has(e.id),'Duplicate editorial result '+e.id);
    seen.add(e.id);
    assert.ok(matches(q,entries[e.id],course),'Unverified or stale baseline for '+e.id);
    assert.ok(validCopy(e),'Missing or overlong plain text for '+e.id);
    if(e.issue){
      assert.ok(tidy(e.issue,1600),'Invalid issue '+e.id);
      issues.push({id:e.id,note:e.issue});
      continue;
    }
    const row={revision:fingerprint(q),scene:plainDisplay(e.scene),why:plainDisplay(e.why),trap:plainDisplay(e.trap)};
    if(e.prompt!==undefined){
      assert.ok(tidy(e.prompt,1800),'Invalid revised question '+q.id);
      if(plainDisplay(e.prompt)!==q.prompt)row.prompt=plainDisplay(e.prompt);
    }
    if(e.choices!==undefined){
      assert.ok(Array.isArray(e.choices)&&e.choices.length===q.choices.length&&
        e.choices.every(x=>tidy(x,900))&&new Set(e.choices).size===q.choices.length,'Invalid revised choices '+q.id);
      const choices=e.choices.map(plainDisplay);
      assert.equal(new Set(choices).size,q.choices.length,'Duplicate displayed choices '+q.id);
      if(choices.some((x,i)=>x!==q.choices[i]))row.choices=choices;
    }
    if(e.explanation!==undefined){
      assert.ok(tidy(e.explanation,3000)&&tidy(q.explanation,3000),'Invalid professional correction '+q.id);
      if(e.explanation!==q.explanation)row.professional={previous:q.explanation,text:plainDisplay(e.explanation)};
    }
    const shown=displayFor(q,row,course);
    assert.deepEqual(shown.correct,q.correct);
    assert.equal(shown.id,q.id);
    assert.equal(shown.choices.length,q.choices.length);
    if(shown!==q)displayChanges++;
    entries[e.id]=row;
  }
  assert.equal(new Set(Object.values(entries).map(r=>r.why)).size,Object.keys(entries).length,'Reused plain explanation');
  return {version:1,...(course==='saa'?{}:{track:course}),entries,stats:{read:edits.length,applied:edits.length-issues.length,displayChanges,issues}};
}

if(require.main===module){
  const args=process.argv.slice(2);
  const course=args[0]?.startsWith('--track=')?args.shift().slice(8):'saa';
  const [catalog,previous,...editFiles]=args;
  assert.ok(catalog&&previous&&editFiles.length,'Usage: node scripts/prepare-saa-zh.cjs [--track=dva|sap|dop] catalog.json previous.json part1.jsonl [...]');
  const read=f=>fs.readFileSync(f,'utf8');
  const rows=editFiles.flatMap(f=>read(f).split('\n').filter(Boolean).map(line=>JSON.parse(line)));
  const {entries,stats}=build(JSON.parse(read(catalog)),JSON.parse(read(previous)),rows,course);
  console.error(JSON.stringify(stats,null,2));
  process.stdout.write('{"version":1,'+(course==='saa'?'':'"track":'+JSON.stringify(course)+',')+'"entries":{\n'+Object.entries(entries).sort(([a],[b])=>a.localeCompare(b))
    .map(([id,row])=>JSON.stringify(id)+':'+JSON.stringify(row)).join(',\n')+'\n}}\n');
}
module.exports={build};
