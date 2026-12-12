'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {select}=require('../saa-beginner.js');
const {isFor,fingerprint,reviewFingerprint,displayFor}=require('../saa-plain.js');
const plain=require('../saa-plain-explanations.json').entries;
const book=require('../saa-beginner.json');

test('each approved active SAA explanation has valid beginner foundations and revision',()=>{
  assert.equal(book.version,1);
  assert.equal(book.track,'saa');
  assert.deepEqual(Object.keys(book.entries).sort(),Object.keys(plain).sort());
  assert.equal(Object.keys(book.entries).length,513);
  assert.equal(new Set(book.cards.map(c=>c.title)).size,book.cards.length);
  const source=require('node:fs').readFileSync(require.resolve('../scripts/editorial/saa-beginner-walkthroughs.txt'),'utf8');
  const authored=source.split(/\r?\n/).filter(line=>/^\d{3}\|/.test(line));
  assert.equal(authored.length,513,'Every active question has a concrete worked example');
  assert.equal(Object.values(book.entries).filter(v=>v.walk).length,authored.length);
  for(const line of authored){
    const [n,walk]=line.split('|');
    assert.deepEqual(book.entries['saa-v1-'+n].walk,walk.split('→').map(step=>step.trim()),n);
  }
  for(const [id,row] of Object.entries(plain)){
    const custom=select({id},row,book);
    assert(custom?.cards.length,id);
  }
});

test('exact-question check preserves old versions, options, keys and offline question support',()=>{
  global.window={};require('../practice-bank.js');
  for(const [i,q] of window.BANK.entries()){
    const actual={id:q[6]?.id||'saa-v1-'+String(i+1).padStart(3,'0'),prompt:q[2],choices:q[3],correct:q[4],
      explanation:q[5],option_reasons:q[6]?.option_reasons,review_source:q[6]?.review_source};
    const original=JSON.stringify(actual);
    const row=plain[actual.id];
    assert.equal(fingerprint(actual),row.revision,actual.id);
    const current=row.reviewRevision===undefined||reviewFingerprint(actual)===row.reviewRevision;
    assert.equal(isFor(actual,row),current,actual.id);
    if(current)assert(select(actual,row,book));
    else assert.strictEqual(displayFor(actual,row),actual,actual.id+' must keep the fallback wording');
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

test('screenshot example teaches Spot only; actual Spark questions teach the engine and workload',()=>{
  const lesson=n=>{
    const id='saa-v1-'+n;
    return select({id},plain[id],book);
  };
  const spot=lesson(638);
  assert.match(spot.cards[0].title,/Spot.*按需/);
  assert.doesNotMatch(JSON.stringify(spot),/EMR|Spark|AWS Batch/);
  assert.match(spot.walk.join(' '),/25 分钟.*Spot 不保证/);
  assert.match(lesson(930).walk.join(' '),/20＋20＋20＋10.*70/);
  assert.match(lesson(953).cards[0].what,/Spark 是处理数据的软件.*EMR 是 AWS/);
  assert.match(lesson(953).cards[0].steps.join(' '),/S3.*Spark.*S3/);
  assert.match(lesson(927).cards[0].title,/AWS Batch/);
  assert.match(lesson(515).cards[0].title,/小消息打包/);
  assert.match(lesson(608).walk.join(' '),/40 条连接.*20 个.*10 个位置/);
  assert.match(lesson(940).cards[0].steps.join(' '),/CloudFront 用 OAC.*S3/);
  assert.match(lesson('030').cards[0].title,/私有内容和签名/);
});

test('reviewed lessons open with the service that solves the stated problem',()=>{
  const lesson=n=>{
    const id='saa-v1-'+n;
    return select({id},plain[id],book);
  };
  for(const [id,concept,detail] of [
    ['057',/JWT 授权器/,/reports:read.*不能读取报表/],
    ['517',/S3 网关端点/,/上网仍走原来的路/],
    ['787',/S3 CORS/,/签名/],
    ['749',/CloudFront 看图/,/限定文件位置/],
    ['539',/Athena.*Quick Sight/,/东京店.*折线图.*图表随之更新/],
    ['806',/Athena 查旧日志/,/Athena 表指向原桶.*不必将半年的文件再导入/],
    ['764',/有状态检查/,/去程和回程.*同一条连接固定经过同一可用区内的检查端点/],
  ]){
    const entry=lesson(id);
    assert.equal(entry.cards.length,1,id);
    assert.match(entry.cards[0].title,concept);
    assert.match(entry.walk.join(' '),detail);
  }
  assert.match(lesson('764').cards[0].what,/Network Firewall.*有状态/);
});

test('async lessons distinguish acceptance, storage, execution and replay',()=>{
  const card=n=>{
    const id='saa-v1-'+n,lesson=select({id},plain[id],book);
    assert.equal(lesson.cards.length,1);
    return lesson.cards[0];
  };
  assert.match(card(534).what,/SQS.*Polly.*S3/);
  assert.match(card(534).boundary,/入队成功.*还没生成音频/);
  assert.match(card(625).steps[2],/密钥策略/);
  assert.match(card(681).boundary,/死信队列.*原事件.*完整执行记录/);
  assert.match(card(709).boundary,/每批.*并发/);
  assert.match(card(833).steps[1],/主路径被判故障.*新事件交给大阪总线/);
  assert.match(card(833).boundary,/事件复制是另一项功能/);
});
