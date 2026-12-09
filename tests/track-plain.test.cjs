'use strict';
const {test}=require('node:test');
const a=require('node:assert/strict');
const {merge}=require('../scripts/prepare-track-plain.cjs');
const {courseOf,matches,isFor}=require('../saa-plain.js');
const q={id:'dva-v1-001',correct:[2],prompt:'外部读锁？',choices:['一','二','三','四']};
const copy={id:q.id,correct:[2],scene:'门上的锁只能由家里的人开。',why:'把能开门的钥匙只交给现在负责的人。',trap:'知道门牌号不代表有钥匙。'};
const base={version:1,track:'dva',entries:{}};
test('plain copy is bound to the track and exact displayed alternatives and key',()=>{
  const m=merge('dva',[q],base,[copy]),row=m.entries[q.id];
  a.equal(courseOf(q),'dva'); a.equal(courseOf({id:'x-v1-001'}),null);
  a.equal(matches(q,row,'dva'),true);
  a.equal(isFor(q,row),false);
  a.equal(matches(q,row,'sap'),false);
  a.equal(matches({...q,prompt:'不同'},row,'dva'),false);
  a.equal(matches({...q,choices:[...q.choices].reverse()},row,'dva'),false);
  a.equal(matches({...q,correct:[0]},row,'dva'),false);
});
test('release refuses stale answers, duplicates and wrong-track manifests; retains copy for exact archived snapshots',()=>{
  a.throws(()=>merge('dva',[q],base,[{...copy,correct:[1]}]),/Answer key/);
  a.throws(()=>merge('dva',[q],base,[copy,copy]),/Two explanations/);
  a.throws(()=>merge('dva',[q],{...base,track:'sap'},[copy]),/version/);
  const m=merge('dva',[q],base,[copy]);
  a.deepEqual(merge('dva',[],m,[]),m);
  a.throws(()=>merge('dva',[{...q,correct:[3]}],m,[]),/no longer matches/);
});
