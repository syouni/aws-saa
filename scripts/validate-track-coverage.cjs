'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {validate:validateCoverage}=require('../track-coverage.js');
const {validate:validateQuestion,tracks}=require('./prepare-track-editorial.cjs');

function verify(slug, manifest, course, rows) {
  assert.ok(Object.hasOwn(tracks,slug)&&course.slug===slug,'Wrong exam');
  const topics=validateCoverage(manifest,slug,course.domains);
  const byID=new Map(rows.map(q=>[q.id,q]));
  assert.equal(byID.size,rows.length,'Duplicate published IDs');
  const represented=new Set();
  for(const domain of topics){
    for(const task of domain.tasks){
      for(const id of task.ids){
        const q=byID.get(id);
        assert.ok(q&&q.domain===domain.id&&q.exam_style_reviewed&&q.is_published!==false,
          'Guide '+task.id+' points to a retired, wrong-domain or unreviewed question: '+id);
        validateQuestion(q,slug,true);
        represented.add(id);
      }
    }
  }
  const tasks=topics.flatMap(d=>d.tasks);
  return {slug,tasks:tasks.length,withRepresentative:tasks.filter(t=>t.ids.length).length,
    representativeQuestions:represented.size,active:rows.length,reviewed:rows.filter(q=>q.exam_style_reviewed).length};
}

if(require.main===module){
  const [slug,catalog]=process.argv.slice(2);
  assert.ok(catalog&&Object.hasOwn(tracks,slug),'Usage: node scripts/validate-track-coverage.cjs <dva|sap|dop> <active.json>');
  const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
  const file=p=>path.resolve(__dirname,'..',p);
  console.log(verify(slug,read(file('qa-coverage-'+slug+'.json')),read(file('track-'+slug+'.json')),read(catalog)));
}
module.exports={verify};
