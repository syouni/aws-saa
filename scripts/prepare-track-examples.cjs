'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {matches,validExample}=require('../saa-plain.js');
const courses=['dva','sap','dop'];
const root=path.join(__dirname,'..');
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
function merge(course,catalog,previous,source){
  assert(courses.includes(course)&&previous?.version===1&&previous.track===course);
  const canonical=new Map(catalog.map(q=>[q.id,q]));
  assert.equal(catalog.length,canonical.size,'Duplicate question ID in '+course);
  assert.equal(Object.keys(previous.entries).length,canonical.size,'Catalog coverage does not match '+course);
  for(const [id,row] of Object.entries(previous.entries))
    assert(matches(canonical.get(id),row,course),'Stale question or answer: '+id);
  const examples=new Map();
  for(const raw of source.split(/\r?\n/)){
    const line=raw.trim();
    if(!line||line.startsWith('#'))continue;
    const [n,title,roles,flow,limit,...extra]=line.split('|').map(s=>s.trim());
    assert(/^\d{3}$/.test(n)&&!extra.length,raw);
    const id=course+'-v1-'+n;
    const example={title,roles,steps:flow?.split('→').map(s=>s.trim()),limit};
    assert(canonical.has(id)&&!examples.has(id)&&validExample(example),'Invalid example: '+id);
    examples.set(id,example);
  }
  const entries=Object.fromEntries(Object.entries(previous.entries).map(([id,{example,...row}])=>
    [id,examples.has(id)?{...row,example:examples.get(id)}:row]));
  return {...previous,entries};
}
if(require.main===module){
  const dir=process.argv[2], write=process.argv.includes('--write');
  assert(dir,'Pass a directory containing fresh <track>-catalog.json files.');
  for(const course of courses){
    const manifest=path.join(root,course+'-plain-explanations.json');
    const exampleFile=path.join(root,'scripts/editorial',course+'-examples.txt');
    const next=merge(course,read(path.join(dir,course+'-catalog.json')),read(manifest),fs.readFileSync(exampleFile,'utf8'));
    const out='{"version":1,"track":'+JSON.stringify(course)+',"entries":{\n'+Object.entries(next.entries)
      .map(([k,v])=>JSON.stringify(k)+':'+JSON.stringify(v)).join(',\n')+'\n}}\n';
    if(write)fs.writeFileSync(manifest,out);
    else assert.deepEqual(read(manifest),next,'Examples need rebuilding: '+course);
    console.log(course,Object.keys(next.entries).length,'exact matches;',Object.values(next.entries).filter(q=>q.example).length,'worked examples');
  }
}
module.exports={merge};
