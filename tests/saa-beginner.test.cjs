'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {select}=require('../saa-beginner.js');
const {isFor}=require('../saa-plain.js');
const plain=require('../saa-plain-explanations.json').entries;
const book=require('../saa-beginner.json');

test('each approved active SAA explanation has valid beginner foundations and revision',()=>{
  assert.equal(book.version,1);
  assert.equal(book.track,'saa');
  assert.deepEqual(Object.keys(book.entries).sort(),Object.keys(plain).sort());
  assert.equal(Object.keys(book.entries).length,513);
  assert.equal(new Set(book.cards.map(c=>c.title)).size,book.cards.length);
  assert.equal(Object.values(book.entries).filter(v=>v.walk).length,87);
  for(const [id,row] of Object.entries(plain)){
    const custom=select({id},row,book);
    assert(custom?.cards.length,id);
  }
});

test('exact-question check preserves old versions, options, keys and offline question support',()=>{
  global.window={};require('../practice-bank.js');
  for(const [i,q] of window.BANK.entries()){
    const actual={id:q[6]?.id||'saa-v1-'+String(i+1).padStart(3,'0'),prompt:q[2],choices:q[3],correct:q[4]};
    const original=JSON.stringify(actual);
    const row=plain[actual.id];
    assert(isFor(actual,row));
    assert(select(actual,row,book));
    assert.equal(JSON.stringify(actual),original);
    assert.equal(select(actual,{...row,revision:'different'},book),null);
    assert(!isFor({...actual,choices:[...actual.choices].reverse()},row));
  }
  delete global.window;
});

test('browser loads safe text-only data and refuses invalid or cross-course notes',()=>{
  const q={id:'saa-v1-029'};
  const row=plain[q.id];
  assert.match(select(q,row,book).cards[0].title,/S3 网关端点/);
  assert.equal(select({id:'dva-v1-029'},row,book),null);
  assert.equal(select(q,row,null),null);
  const invalid=structuredClone(book);
  const i=invalid.entries[q.id].concepts[0];
  invalid.cards[i].steps=['missing detail'];
  assert.equal(select(q,row,invalid),null);
});
