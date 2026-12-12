'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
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
  for(const [slug,id,pattern] of [["dva",998,/SNS.*SQS/],["sap",954,/PrivateLink.*私有入口/],["dop",992,/Fargate.*Step Functions/]]){
    const source=fs.readFileSync(path.join(__dirname,"../scripts/editorial/"+slug+"-examples.txt"),"utf8");
    const count=source.split(/\r?\n/).filter(line=>/^\d{3}\|/.test(line)).length;
    const {entries}=require('../'+slug+'-plain-explanations.json');
    assert.equal(Object.keys(entries).length,500);
    assert.equal(Object.values(entries).filter(q=>q.example).length,count);
    assert(Object.values(entries).filter(q=>q.example).every(q=>validExample(q.example)));
    assert.match(entries[slug+'-v1-'+id].example.roles,pattern);
  }
});

test('new queue examples distinguish duplicate delivery from duplicate side effects',()=>{
  const dva=require('../dva-plain-explanations.json').entries;
  const sap=require('../sap-plain-explanations.json').entries;
  const dop=require('../dop-plain-explanations.json').entries;
  assert.match(dva['dva-v1-923'].example.steps.join(' '),/FIFO.*sequencer/);
  assert.match(sap['sap-v1-991'].example.steps.join(' '),/同一事务.*事件 ID.*不扣第二次/);
  assert.match(dop['dop-v1-733'].example.steps[2],/投递失败队列.*处理失败队列/);
});
