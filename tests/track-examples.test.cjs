'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {merge}=require('../scripts/prepare-track-examples.cjs');
const {fingerprint,validExample}=require('../saa-plain.js');
const q={id:'dva-v1-680',correct:[0],prompt:'题干',choices:['甲','乙','丙','丁']};
const row={revision:fingerprint(q),scene:'问题',why:'原因',trap:'误区'};
const bank={track:'dva',version:1,entries:{[q.id]:row}};
const notes='680|实际例子|函数做转换|收订单 → 处理订单 → 返回结果|不要公开';
test('worked examples are attached to exact questions, without rewriting the original notes',()=>{
  const generated=merge('dva',[q],bank,notes);
  assert(validExample(generated.entries[q.id].example));
  const {example,...original}=generated.entries[q.id];
  assert.deepEqual(original,row);
  assert.deepEqual(example.steps,['收订单','处理订单','返回结果']);
  assert.equal(bank.entries[q.id].example,undefined);
  assert.throws(()=>merge('dva',[{...q,correct:[1]}],bank,notes),/Stale question or answer/);
  assert.throws(()=>merge('dva',[q],bank,notes+'\n'+notes),/Invalid example/);
  assert.throws(()=>merge('dva',[q],bank,notes.replace('680','999')),/Invalid example/);
  assert.equal(validExample({...example,steps:['Input','Different']}),false);
});
test('published worked examples cover the chosen scopes without dropping other explanations',()=>{
  for(const [slug,count,id,pattern] of [['dva',18,998,/SNS.*SQS/],['sap',19,954,/PrivateLink.*私有入口/],['dop',24,992,/Fargate.*Step Functions/]]){
    const {entries}=require('../'+slug+'-plain-explanations.json');
    assert.equal(Object.keys(entries).length,500);
    assert.equal(Object.values(entries).filter(q=>q.example).length,count);
    assert(Object.values(entries).filter(q=>q.example).every(q=>validExample(q.example)));
    assert.match(entries[slug+'-v1-'+id].example.roles,pattern);
  }
});
