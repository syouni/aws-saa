'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {prepare}=require('../scripts/apply-saa-audit.cjs');
const {fingerprint,reviewFingerprint}=require('../saa-plain.js');
const editorial={concepts:'原卡|说明|第一步 → 第二步|边界|028 029\n',priority:'028 029|原卡\n',walk:'028|原示例\n'};
const q={id:'saa-v1-028',prompt:'原题',choices:['甲','乙','丙','丁'],correct:[1],explanation:'原理由',
  option_reasons:['甲理由','乙理由','丙理由','丁理由'],review_source:'https://docs.aws.amazon.com/'};
const row={revision:fingerprint(q),reviewRevision:reviewFingerprint(q),scene:'问题',why:'原因',trap:'坑'};
const manifest={version:1,entries:{[q.id]:row}};
const record={id:q.id,position:1,status:'fix',answer:['B'],plain:{...row,prompt:'更明确的题干'},
  card:{title:'新卡',what:'说明',steps:['第一步','第二步'],boundary:'边界'},walk:['这里是第一步说明','这里是第二步说明','这里是第三步说明']};
test('sequential review applies an exact overlay and leaves other concept assignments alone',()=>{
  const after=prepare([q],manifest,[record],editorial);
  assert.equal(after.manifest.entries[q.id].prompt,'更明确的题干');
  assert.deepEqual(after.concepts,['原卡|说明|第一步 → 第二步|边界|029','新卡|说明|第一步 → 第二步|边界|028']);
  assert.deepEqual(after.priority,['029|原卡']);
  assert.deepEqual(after.walk,['028|这里是第一步说明 → 这里是第二步说明 → 这里是第三步说明']);
  assert.equal(manifest.entries[q.id].prompt,undefined);
  assert.throws(()=>prepare([q],manifest,[{...record,position:2}],editorial),/Wrong or duplicate/);
  assert.throws(()=>prepare([q],manifest,[{...record,answer:['A']}],editorial),/changed key/);
  assert.throws(()=>prepare([{...q,explanation:'新版原解'}],manifest,[record],editorial),/stale/);
});

test('sparse editorial patches preserve existing overlay fields and resolve reviewed card order',()=>{
  const book={cards:[{title:'原卡'},{title:'第二张'}]};
  const patches={id:q.id,position:1,verdict:'fix',key:'B',revision:row.revision,
    exact_corrections:{plain:{trap:'新白话误区'},
      beginner:{concepts:[1],walk:['这里是第一步说明','这里是第二步说明','这里是第三步说明']}}};
  const before={...editorial,concepts:editorial.concepts+'第二张|内容|第一步 → 第二步|边界|030\n'};
  const after=prepare([q],manifest,[patches],before,book);
  assert.equal(after.manifest.entries[q.id].trap,'新白话误区');
  assert.equal(after.manifest.entries[q.id].why,row.why);
  assert.deepEqual(after.concepts,['原卡|说明|第一步 → 第二步|边界|029','第二张|内容|第一步 → 第二步|边界|030 028']);
  assert.deepEqual(after.priority,['029|原卡','028|第二张']);
  assert.throws(()=>prepare([q],manifest,[patches],before),/needs original catalog card index/);
  assert.throws(()=>prepare([q],manifest,[{...patches,revision:'stale'}],before,book),/stale editorial baseline/);
});
