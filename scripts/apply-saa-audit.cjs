'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {matches,displayFor}=require('../saa-plain.js');
const root=path.join(__dirname,'..');
const file=(p)=>path.join(root,p);
const json=(p)=>JSON.parse(fs.readFileSync(p,'utf8'));
const text=(p)=>fs.readFileSync(file(p),'utf8');
const persist=(p,value)=>fs.writeFileSync(file(p),value);
// Early reviewers recorded sparse patches; resolve their numeric concept indexes to
// titles in the original published book before rebuilding any generated indexes.
function normalize(record,manifest,baseBook){
  const conceptTitles=indices=>indices?.map(i=>{
    assert(baseBook?.cards[i]?.title,record.id+' needs original catalog card index '+i);
    return baseBook.cards[i].title;
  });
  if(!record.exact_corrections)return {...record,
    card:record.card||record.newCard,
    conceptTitles:record.conceptTitles||conceptTitles(record.concepts),
    answer:typeof record.answer==='string'?record.answer.split(''):record.answer};

  const {id,position,verdict,key,revision,exact_corrections}=record;
  assert.equal(manifest.entries[id]?.revision,revision,id+' stale editorial baseline');
  const {plain,beginner={}}=exact_corrections;
  return {id,position,status:verdict,answer:[...key],
    plain:{...manifest.entries[id],...plain},
    walk:beginner.walk,card:beginner.card,
    conceptTitles:conceptTitles(beginner.concepts)
  };
}
function prepare(catalog,manifest,records,editorial,baseBook){
  const ordered=[...catalog].sort((a,b)=>a.id.localeCompare(b.id));
  const seen=new Set();
  const entries={...manifest.entries};
  let concepts=editorial.concepts.trimEnd().split(/\r?\n/);
  let priority=editorial.priority.trimEnd().split(/\r?\n/);
  let walk=editorial.walk.trimEnd().split(/\r?\n/);
  const touched=[];
  const official=raw=>{
    try{
      const u=new URL(raw);
      return u.protocol==='https:'&&!u.username&&!u.password&&
        ['aws.amazon.com','docs.aws.amazon.com','awsstatic.com'].includes(u.hostname);
    }catch{return false;}
  };
  for(const record of records){
    const r=normalize(record,manifest,baseBook);
    const q=ordered[r.position-1];
    assert(q?.id===r.id&&!seen.has(r.id),'Wrong or duplicate audit position: '+r.id);
    seen.add(r.id);
    assert.deepEqual(r.answer,q.correct.map(i=>String.fromCharCode(65+i)),r.id+' changed key');
    assert(['pass','fix','inconclusive'].includes(r.status),r.id+' unsupported audit status');
    if(record.sources)assert(record.sources.length&&record.sources.every(official),r.id+' non-AWS evidence');
    if(r.status!=='fix')continue;
    assert(matches(q,r.plain,'saa'),r.id+' stale or invalid copy');
    assert.deepEqual(displayFor(q,r.plain).correct,q.correct,r.id+' changed display key');
    assert(!r.plain.choices || displayFor(q,r.plain).choices===r.plain.choices,r.id+' invalid choice count or text');
    assert(!r.plain.optionReasons || displayFor(q,r.plain).option_reasons===r.plain.optionReasons,r.id+' invalid or unpinned reasons');
    assert(!r.plain.reviewSource||(official(r.plain.reviewSource)&&displayFor(q,r.plain).review_source===r.plain.reviewSource),r.id+' stale or external source');
    entries[r.id]=r.plain;
    const n=r.id.slice(-3);
    if(r.conceptTitles?.length&&!r.card){
      const titles=new Set(r.conceptTitles);
      assert(titles.size===r.conceptTitles.length&&titles.size<=2,r.id+' invalid concept order');
      concepts=concepts.map(line=>{
        if(line.startsWith('#')||!line.trim())return line;
        const fields=line.split('|');
        const ids=fields[4].trim().split(/\s+/);
        const retained=ids.filter(id=>id!==n);
        if(titles.has(fields[0])){
          retained.push(n);
          titles.delete(fields[0]);
        }
        return retained.length?[...fields.slice(0,4),retained.join(' ')].join('|'):null;
      }).filter(line=>line!==null);
      assert.equal(titles.size,0,r.id+' unknown existing concept');
      priority=priority.map(line=>{
        if(line.startsWith('#')||!line.trim())return line;
        const [numbers,...rest]=line.split('|');
        const ids=numbers.trim().split(/\s+/).filter(id=>id!==n);
        return ids.length?[ids.join(' '),...rest].join('|'):null;
      }).filter(line=>line!==null);
      priority.push([n,...r.conceptTitles].join('|'));
    }
    if(r.card){
      const safe=(s)=>typeof s==='string'&&s&&s.trim()===s&&!/[|→\n\r]/.test(s);
      assert([r.card.title,r.card.what,r.card.boundary,...r.card.steps].every(safe),r.id+' malformed card');
      const fields=[r.card.title,r.card.what,r.card.steps.join(' → '),r.card.boundary];
      const indexed=concepts.map(line=>line.startsWith('#')||!line.trim()?line:line.split('|')).map(line=>{
        if(typeof line==='string')return line;
        assert(line.length===5,'Malformed base card');
        const suffixes=line[4].trim().split(/\s+/).filter(id=>id!==n);
        return suffixes.length?[...line.slice(0,4),suffixes.join(' ')].join('|'):null;
      }).filter(line=>line!==null);
      const shared=indexed.findIndex(s=>s.startsWith(fields[0]+'|'));
      if(shared>=0){
        const fieldsBefore=indexed[shared].split('|');
        assert.deepEqual(fieldsBefore.slice(0,4),fields,r.id+' conflicts with existing card');
        indexed[shared]+=' '+n;
      }else indexed.push([...fields,n].join('|'));
      concepts=indexed;
      priority=priority.map(line=>{
        if(line.startsWith('#')||!line.trim())return line;
        const [numbers,...rest]=line.split('|');
        const ids=numbers.trim().split(/\s+/).filter(id=>id!==n);
        return ids.length?[ids.join(' '),...rest].join('|'):null;
      }).filter(line=>line!==null);
    }
    if(r.walk){
      assert(r.walk.length===3&&r.walk.every(s=>typeof s==='string'&&s.trim()===s&&s.length>=6&&s.length<=155&&!/[|→\n\r]/.test(s)),r.id+' malformed walkthrough');
      const next=n+'|'+r.walk.join(' → ');
      const index=walk.findIndex(line=>line.startsWith(n+'|'));
      if(index<0)walk.push(next);else walk[index]=next;
    }
    touched.push(r.id);
  }
  return {manifest:{...manifest,entries},concepts,priority,walk,touched};
}
if(require.main===module){
  const [input,catalog,book]=process.argv.slice(2).filter(arg=>!arg.startsWith('--'));
  assert(input&&catalog,'Usage: node scripts/apply-saa-audit.cjs review.json public-saa.json [--write]');
  const prefix='scripts/editorial/saa-beginner';
  const paths={concepts:prefix+'.txt',priority:prefix+'-priority.txt',walk:prefix+'-walkthroughs.txt'};
  const destination='saa-plain-explanations.json';
  const bundle=json(input), records=Array.isArray(bundle)?bundle:bundle.rows||bundle.entries;
  assert(Array.isArray(records),'Audit JSON must contain an array of records');
  const next=prepare(json(catalog),json(file(destination)),records,Object.fromEntries(Object.entries(paths).map(([k,p])=>[k,text(p)])),json(book||file('saa-beginner.json')));
  if(process.argv.includes('--write')){
    const blob='{"version":1,"entries":{\n'+Object.entries(next.manifest.entries).map(([k,v])=>JSON.stringify(k)+':'+JSON.stringify(v)).join(',\n')+'\n}}\n';
    persist(destination,blob);
    for(const [k,p] of Object.entries(paths))persist(p,next[k].join('\n')+'\n');
  }
  console.log(next.touched.length+' exact reviews: '+next.touched.join(', '));
}
module.exports={prepare};
