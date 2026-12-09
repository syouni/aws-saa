'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {isSaa,fingerprint,validCopy,isFor}=require('../saa-plain.js');
const fields=['scene','why','trap'];
function merge(catalog,previous,rows){
  assert.equal(previous.version,1);
  assert.ok(Array.isArray(rows));
  const questions=new Map(catalog.map(q=>[q.id,q]));
  assert.equal(questions.size,catalog.length);
  const out=Object.create(null);
  const why=new Set();
  for(const [id,v] of Object.entries(previous.entries)){
    const q=questions.get(id);
    if(q&&isFor(q,v)){out[id]=v;why.add(v.why);}
    else if(q)throw Error('Review existing copy after change to '+id);
  }
  for(const copy of rows){
    const q=questions.get(copy?.id);
    assert.ok(isSaa(copy)&&q,'Unknown or not active SAA question: '+copy?.id);
    assert.deepEqual(copy.correct,q.correct,'Answer key does not match current question '+q.id);
    assert.ok(validCopy(copy),'Missing or too long copy: '+q.id);
    assert.ok(!Object.hasOwn(out,q.id),'Duplicate explanation for '+q.id);
    assert.ok(!why.has(copy.why),'Identical reasoning reused for '+q.id);
    why.add(copy.why);
    out[q.id]={revision:fingerprint(q),...Object.fromEntries(fields.map(f=>[f,copy[f]]))};
  }
  return {version:1,entries:Object.fromEntries(Object.entries(out).sort(([a],[b])=>a.localeCompare(b)))};
}
if(require.main===module){
  const [catalog,previous,...sources]=process.argv.slice(2);
  assert.ok(catalog&&previous&&sources.length,'Usage: node scripts/prepare-saa-plain.cjs catalog.json previous.json editorial.json [...]');
  const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
  const next=merge(read(catalog),read(previous),sources.flatMap(read));
  process.stdout.write('{"version":1,"entries":{\n'+Object.entries(next.entries).map(([k,v])=>JSON.stringify(k)+':'+JSON.stringify(v)).join(',\n')+'\n}}\n');
}
module.exports={merge};
