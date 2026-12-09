'use strict';
const {find}=require('../qa-glossary.js');
const {readFileSync}=require('node:fs');
const {runInNewContext}=require('node:vm');
const test=require('node:test');
const assert=require('node:assert/strict');
const names=s=>find(s).map(x=>x.term);

test('browser and CommonJS find standard AWS abbreviations',()=>{
  const c={window:{}};
  runInNewContext(readFileSync(require.resolve('../qa-glossary.js'),'utf8'),c);
  const text='题里提到 AWS、EC2，选项使用 S3，答案解释 API 和 IAM。';
  const got=find(text);
  assert.deepEqual(got.map(x=>x.term),['AWS','EC2','S3','API','IAM']);
  assert.equal(got[0].full,'Amazon Web Services');
  assert.equal(got[0].zh,'亚马逊云科技');
  assert.deepEqual(Array.from(c.window.StudyQaGlossary.find(text),x=>x.term),got.map(x=>x.term));
});
test('whole token matching, known lower case and compound abbreviations',()=>{
  assert.deepEqual(names('SSE-KMS/SSE-C、CI/CD、IMDSv2。S3，aws ec2 s3:GetObject；TCP/UDP。'),
    ['SSE-KMS','SSE-C','CI/CD','IMDSv2','S3','AWS','EC2','TCP','UDP']);
  assert.deepEqual(names('SAA-C03、DVA-C03，ADOT 与 IdP，AZs；HTTP/2'),['SAA-C03','DVA-C03','ADOT','IdP','AZ','HTTP']);
  assert.deepEqual(names('StackSet JSONify HTTPX OpenAPI FARGATE_SPOT RuntimeID NodeJS GiB GiB/s 32 GB'),['GB']);
});
test('no duplicates but distinguish RAM meanings using local context',()=>{
  const rows=find('用 AWS RAM 共享子网，计算机配有 32 GB RAM。AWS RAM 共享多个子网。');
  assert.deepEqual(rows.filter(r=>r.term==='RAM').map(r=>r.full),['AWS Resource Access Manager','Random Access Memory']);
  assert.deepEqual(names('单独的 RAM 不确定，不瞎猜 DS 或 CA。'),[]);
  assert.deepEqual(names('DNSSEC 配 DS 记录。\n公司 CA 签发 X.509 证书。'),['DNSSEC','DS','CA']);
});
test('no unsupported guesses; result is safe for an optional term block',()=>{
  assert.deepEqual(find(null),[]);
  assert.deepEqual(find('CloudFront Lambda Aurora Fargate'),[]);
  assert.deepEqual(names('S3 的 IA 存储层、DAX 加速缓存；Redis OSS'),['S3','IA','DAX','OSS']);
});
