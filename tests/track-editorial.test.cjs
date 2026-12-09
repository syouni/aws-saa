'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {prepare,migration}=require('../scripts/prepare-track-editorial.cjs');
const coverage=require('../track-coverage.js');
const course=require('../track-dva.json');
const old={...course.questions[0],exam_style_reviewed:false,option_reasons:null,review_source:null};
const replacement={...old,id:'dva-v1-641',replaces:old.id,prompt:'某应用只想让第一次处理中止交付，怎样保留幂等性？',
  choices:['使用事务','更改分区','重复发送','删掉保护'],correct:[0],explanation:'用事务保护已有记录。',
  option_reasons:['事务包含条件。','只影响分布。','可能触发二次处理。','这反而移除了保护。'],
  review_source:'https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html'};

test('replacement is atomic, leaves old question in archive and does not mutate inputs',()=>{
  const result=prepare('dva',[old],[replacement],[]);
  assert.deepEqual(result.archive,[old]);
  assert.equal(result.active.length,1);
  assert.equal(result.active[0].exam_style_reviewed,true);
  assert.equal(result.active[0].id,replacement.id);
  assert.equal(old.exam_style_reviewed,false);
  assert.match(migration('dva',result),/for update/);
  assert.doesNotMatch(migration('dva',result),/delete from/i);
});
test('checks preserve original key and option order, prohibit ID reuse, repeated palettes and invalid sources',()=>{
  const edited={...replacement,id:old.id,replaces:null,domain:old.domain,prompt:old.prompt,choices:old.choices,correct:old.correct};
  const r=prepare('dva',[old],[edited],[]);
  assert.equal(r.archive.length,0);
  assert.deepEqual(r.active[0].correct,old.correct);
  assert.throws(()=>prepare('dva',[old],[{...edited,correct:[(old.correct[0]+1)%4]}]),/historical correct/);
  assert.throws(()=>prepare('dva',[old],[{...replacement,choices:[...old.choices].reverse()}]),/Reused/);
  assert.throws(()=>prepare('dva',[old],[replacement],[{...old,id:replacement.id}]),/Previously used/);
  assert.throws(()=>prepare('dva',[old],[{...replacement,review_source:'https://docs.aws.amazon.com.invalid/test'}]),/source/);
  assert.throws(()=>prepare('dva',[old],[{...replacement,option_reasons:['只写一项']}]),/rationale/);
});
test('accepts empty tasks but requires the complete current blueprint with track-scoped IDs',()=>{
  const domains=course.domains.map((d,i)=>({id:d.id,tasks:Array.from({length:3},(_,j)=>({
    id:(i+1)+'.'+(j+1),title:'官方任务',skills:'相关技能',ids:i===0&&j===0?[old.id]:[]
  }))}));
  const fixture={slug:'dva',domains};
  assert.equal(coverage.validate(fixture,'dva',course.domains).flatMap(d=>d.tasks).length,12);
  fixture.domains[0].tasks[0].ids=['dop-v1-001'];
  assert.throws(()=>coverage.validate(fixture,'dva',course.domains),/task/);
  fixture.domains[0].tasks.shift();
  assert.throws(()=>coverage.validate(fixture,'dva',course.domains),/task/);
});
