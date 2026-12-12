'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {courseOf,matches,displayFor,reviewFingerprint}=require('../saa-plain.js');
const {select}=require('../saa-beginner.js');
const book=require('../saa-beginner.json');
const fixtures=require('./qa-review-fixtures.json');
const plain=Object.fromEntries(['saa','dva','sap','dop'].map(course=>[course,require('../'+course+'-plain-explanations.json').entries]));
const questions=new Map(fixtures.map(q=>[q.id,q]));
const get=(track,n)=>{const q=questions.get(track+'-v1-'+n);return displayFor(q,plain[track][q.id],track);};

test('review view changes only copy and hits exact canonical and technical revisions',()=>{
  assert.equal(fixtures.length,10);
  for(const q of fixtures){
    const before=structuredClone(q);
    const course=courseOf(q), row=plain[course][q.id];
    assert(matches(q,row,course),q.id);
    assert.equal(row.reviewRevision,reviewFingerprint(q),q.id);
    const view=displayFor(q,row,course);
    assert.equal(view.id,q.id);
    assert.strictEqual(view.correct,q.correct);
    assert.equal(view.choices.length,q.choices.length);
    assert.equal(view.option_reasons.length,q.choices.length);
    assert.deepEqual(q,before);
    for(const snapshot of [{...q,prompt:'历史题干'}, {...q,choices:[...q.choices].reverse()},
      {...q,correct:[(q.correct[0]+1)%q.choices.length]}, {...q,explanation:'历史专业解说'},
      {...q,option_reasons:['同一题干但不同理由']}, {...q,review_source:'https://docs.aws.amazon.com/other'}]){
      assert.strictEqual(displayFor(snapshot,row,course),snapshot,q.id);
    }
  }
});

test('DMS preserves the destination; ALB and Aurora teach the actually relevant service',()=>{
  const q=get('saa','504');
  assert.match(q.choices[2],/停止并删除关联迁移任务，再删除专用复制实例/);
  assert.match(q.option_reasons[2],/DMS 资源与目标数据库独立/);
  assert.match(q.explanation,/必须停止并删除/);
  assert.match(q.review_source,/CHAP_ReplicationInstance\.Deleting/);
  for(const [n,title,walk] of [
    ['504',/AWS DMS/,/新 RDS 不需要|不需要动新库/],
    ['507',/Aurora Serverless v2/,/仍|暂停|关闭/],
    ['520',/估算 AWS 成本/,/150 GB/],
    ['524',/ALB 怎样计费/,/(?:最高的|按) 8 个 LCU|按复算.*8 个 LCU/],
  ]){
    const id='saa-v1-'+n, entry=select({id},plain.saa[id],book);
    assert.equal(entry.cards.length,1,id);
    assert.match(entry.cards[0].title,title,id);
    assert.match(entry.walk.join(' '),walk,id);
  }
  assert(Math.max(...get('saa','081').choices.map(c=>c.length)) - Math.min(...get('saa','081').choices.map(c=>c.length))<=9);
});

test('non-SAA review distinguishes routes, evidence, recovery, old instances and JSON types',()=>{
  const image=get('dva','566');
  assert.match(image.choices[2],/S3 网关端点关联到任务子网的路由表/);
  assert.match(image.choices[2],/允许读取 ECR 存放镜像层的对象/);
  assert.match(image.option_reasons[2],/端点策略允许读取实际镜像层/);
  assert.match(image.explanation,/starport-layer-bucket.*s3:GetObject/);
  const audit=get('sap','569');
  assert.match(audit.prompt,/已经?在.*启用 Audit Manager/);
  assert.match(audit.prompt,/收集自动证据.*人工证明/);
  assert.match(audit.prompt,/收集完不代表已通过审核/);
  assert.match(audit.explanation,/2026-04-30.*已有组织/);
  assert.match(get('sap','707').prompt,/Pilot Light/);
  assert.match(get('dop','008').choices[1],/Retain/);
  assert.match(get('dop','008').option_reasons[3],/拍完会删除旧实例/);
  assert.match(get('dop','924').choices[3],/statusCode 是数字，body 是字符串/);
});
