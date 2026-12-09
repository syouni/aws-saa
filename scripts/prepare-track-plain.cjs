'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {courseOf,fingerprint,validCopy,matches}=require('../saa-plain.js');
const fields=['scene','why','trap'];
function merge(course,catalog,previous,copies){
  assert.ok(['dva','sap','dop'].includes(course),'Unknown course');
  assert.ok(previous?.version===1&&previous.track===course&&previous.entries&&
    !Array.isArray(previous.entries),'Previous manifest course/version does not match');
  assert.ok(Array.isArray(catalog)&&Array.isArray(copies));
  const questions=new Map(catalog.map(q=>[q.id,q]));
  assert.equal(questions.size,catalog.length,'Duplicate question ID');
  assert.ok(catalog.every(q=>courseOf(q)===course),'Question belongs to another course');
  const out=Object.create(null), reasons=new Set();
  for(const [id,row] of Object.entries(previous.entries)){
    const q=questions.get(id);
    // Previously published retired copy is safe to keep: the exact snapshot check
    // still runs on display, and the identifier is never reissued.
    assert.ok(courseOf({id})===course&&validCopy(row)&&/^[0-9a-f]{8}$/.test(row.revision),
      'Invalid previous explanation: '+id);
    if(q)assert.ok(matches(q,row,course),'Previously published copy no longer matches '+id);
    assert.ok(!reasons.has(row.why),'Repeated explanation: '+id);
    out[id]=row; reasons.add(row.why);
  }
  for(const copy of copies){
    const id=copy?.id,q=questions.get(id);
    assert.ok(q&&courseOf(copy)===course,'Unknown active question: '+id);
    assert.deepEqual(copy.correct,q.correct,'Answer key does not match: '+id);
    assert.ok(validCopy(copy),'Missing or overly long explanation: '+id);
    assert.ok(!Object.hasOwn(out,id),'Two explanations for '+id);
    assert.ok(!reasons.has(copy.why),'Repeated explanation: '+id);
    out[id]={revision:fingerprint(q),...Object.fromEntries(fields.map(f=>[f,copy[f]]))};
    reasons.add(copy.why);
  }
  return {version:1,track:course,entries:Object.fromEntries(Object.entries(out).sort(([a],[b])=>a.localeCompare(b)))};
}
if(require.main===module){
  const [course,catalog,previous,...files]=process.argv.slice(2);
  assert.ok(course&&catalog&&previous&&files.length,'Usage: node scripts/prepare-track-plain.cjs dva|sap|dop catalog.json previous.json authors.json [...]');
  const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
  const bank=merge(course,read(catalog),previous==='-'?{version:1,track:course,entries:{}}:read(previous),files.flatMap(read));
  process.stdout.write('{"version":1,"track":'+JSON.stringify(course)+',"entries":{\n'+
    Object.entries(bank.entries).map(([k,v])=>JSON.stringify(k)+':'+JSON.stringify(v)).join(',\n')+'\n}}\n');
}
module.exports={merge};
