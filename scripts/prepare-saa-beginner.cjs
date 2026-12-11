'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const {fingerprint}=require('../saa-plain.js');
const root=path.resolve(__dirname,'..');
const lines=p=>fs.readFileSync(path.join(root,p),'utf8').split(/\r?\n/).map(s=>s.trim()).filter(s=>s&&!s.startsWith('#'));
const pieces=value=>value.split('→').map(s=>s.trim());
const makeId=n=>{assert.match(n,/^\d{3}$/);return 'saa-v1-'+n;};
const count=(s,min,max)=>typeof s==='string'&&s.trim()===s&&s.length>=min&&s.length<=max;
const old=JSON.parse(fs.readFileSync(path.join(root,'saa-plain-explanations.json'))).entries;
const editorial=Object.keys(old).sort();
const catalog=process.argv[2]&&JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
assert(catalog?.length,'Pass a JSON capture of the current public SAA catalog.');
const ids=new Set();
for(const q of catalog){
  assert(!ids.has(q.id),q.id);
  assert.equal(fingerprint(q),old[q.id]?.revision,`${q.id}: edit does not match canonical question`);
  ids.add(q.id);
}
assert.deepEqual([...ids].sort(),editorial,'All current SAA questions must be covered.');
const cards=[];
const lookup=new Map();
for(const [i,line] of lines('scripts/editorial/saa-beginner.txt').entries()){
  const [title,what,how,boundary,questions,...other]=line.split('|').map(s=>s.trim());
  assert.equal(other.length,0,title);
  const steps=pieces(how);
  assert(count(title,3,42)&&count(what,15,210)&&count(boundary,12,200)&&
    steps.length>=2&&steps.length<=5&&steps.every(s=>count(s,6,155)),title);
  const keys=questions.split(/\s+/).map(makeId);
  assert.equal(keys.length,new Set(keys).size,title);
  assert(!cards.some(c=>c.title===title),title);
  cards.push({title,what,steps,boundary});
  for(const id of keys){
    assert(ids.has(id),id);
    if(!lookup.has(id))lookup.set(id,[]);
    lookup.get(id).push({i,n:keys.length});
  }
}
assert.equal(lookup.size,ids.size,'A published question must not lack a concept card');
const routes=new Map();
for(const line of lines('scripts/editorial/saa-beginner-walkthroughs.txt')){
  const [n,how,...other]=line.split('|');
  const id=makeId(n),steps=pieces(how);
  assert(!routes.has(id)&&ids.has(id)&&!other.length&&steps.length===3&&steps.every(s=>count(s,6,155)),id);
  routes.set(id,steps);
}
const pinned=new Map();
for(const line of lines('scripts/editorial/saa-beginner-priority.txt')){
  const [ns,...titles]=line.split('|').map(s=>s.trim());
  for(const n of ns.split(/\s+/)){
    const id=makeId(n);
    assert(ids.has(id)&&!pinned.has(id)&&titles.length<=2,id);
    const indexes=titles.map(t=>cards.findIndex(c=>c.title===t));
    assert(indexes.every(index=>lookup.get(id).some(x=>x.i===index)),`${id} invalid priority: ${line}`);
    pinned.set(id,indexes);
  }
}
const fallback=new Set(['存储','费用','AWS','应用']);
function secondary(a,b){
  const words=s=>s.match(/[A-Za-z][A-Za-z0-9]+/g)??[];
  if(a===b)return false;
  if(a.startsWith(b.split('：')[0])||b.startsWith(a.split('：')[0]))return false;
  return !words(a).filter(x=>!fallback.has(x)).some(x=>words(b).includes(x));
}
const entries=Object.fromEntries(editorial.map(id=>{
  const ranked=lookup.get(id).sort((a,b)=>a.n-b.n||b.i-a.i).map(x=>x.i);
  const ordered=[...new Set([...(pinned.get(id)??[]),...ranked])];
  const main=ordered[0];
  const extra=pinned.get(id)?.[1]??ordered.find((i,index)=>index>0&&secondary(cards[main].title,cards[i].title));
  return [id,{revision:old[id].revision,concepts:extra===undefined?[main]:[main,extra],...(routes.has(id)?{walk:routes.get(id)}:{})}];
}));
const raw=JSON.stringify({version:1,track:'saa',cards,entries});
const token=crypto.createHash('sha256').update(raw).digest('hex').slice(0,12);
const renderer=path.join(root,'saa-beginner.js');
if(process.argv.includes('--write')){
  fs.writeFileSync(path.join(root,'saa-beginner.json'),raw+'\n');
  fs.writeFileSync(renderer,fs.readFileSync(renderer,'utf8').replace(/const revision='[a-z0-9]+';/,`const revision='${token}';`));
}else{
  assert.equal(fs.readFileSync(path.join(root,'saa-beginner.json'),'utf8'),raw+'\n','Stale lesson file');
  assert(fs.readFileSync(renderer,'utf8').includes(`const revision='${token}';`),'Stale browser revision');
}
console.log(`${ids.size} current questions, ${cards.length} concept cards, ${routes.size} bespoke walkthroughs (${token})`);
