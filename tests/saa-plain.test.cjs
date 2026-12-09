'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {fingerprint,isFor}=require('../saa-plain.js');
const {merge}=require('../scripts/prepare-saa-plain.cjs');
const q={id:'saa-v1-047',prompt:'怎样少花钱？',choices:['甲','乙','丙','丁'],correct:[1]};
const copy={id:q.id,correct:q.correct,scene:'公司想为常用的部分打折。',why:'每次都会用到的一小部分先承诺，别把闲时不用的全买了。',trap:'买得多不等于一定省。'};
test('authored copy tied to exact displayed prompt, choice order and key',()=>{
  const manifest=merge([q],{version:1,entries:{}},[copy]);
  const row=manifest.entries[q.id];
  assert.equal(isFor(q,row),true);
  assert.equal(isFor({...q,correct:[0]},row),false);
  assert.equal(isFor({...q,choices:[...q.choices].reverse()},row),false);
  assert.equal(isFor({...q,prompt:'原题版本'},row),false);
  assert.equal(isFor({...q,id:'dva-v1-047'},row),false);
  assert.equal(fingerprint({...q,topic:'UI title not part of the answer'}),row.revision);
});
test('publishing rejects bad keys, duplicate content, or missing paragraphs',()=>{
  const base={version:1,entries:{}};
  assert.throws(()=>merge([q],base,[{...copy,correct:[2]}]),/Answer key/);
  assert.throws(()=>merge([q],base,[{...copy,why:''}]),/Missing/);
  assert.throws(()=>merge([q],base,[copy,copy]),/Duplicate/);
  const other={...q,id:'saa-v1-048'};
  assert.throws(()=>merge([q,other],base,[copy,{...copy,id:other.id}]),/Identical/);
});
