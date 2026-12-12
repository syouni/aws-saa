/* Crosswalk of current AWS exam tasks; only vetted published IDs are mapped. */
(function(root){
  'use strict';
  const specs = Object.freeze({
    dva:{code:'DVA-C03',path:'developer-associate-03',domains:4,tasks:12},
    sap:{code:'SAP-C03',path:'solutions-architect-professional-03',domains:5,tasks:21},
    dop:{code:'DOP-C02',path:'devops-engineer-professional-02',domains:6,tasks:19}
  });
  function validate(raw,slug,courseDomains){
    if(!Object.hasOwn(specs,slug)||raw?.slug!==slug||!Array.isArray(raw.domains)||
        raw.domains.length!==courseDomains.length||raw.domains.length!==specs[slug].domains) throw Error('Invalid guide');
    const safeID=new RegExp('^'+slug+'-v1-[0-9]{3}$');
    const nonempty=s=>typeof s==='string'&&s.trim().length>0;
    let count=0;
    const domains=raw.domains.map((d,i)=>{
      if(d?.id!==courseDomains[i].id||!Array.isArray(d.tasks)||!d.tasks.length)throw Error('Invalid guide domain');
      const tasks=d.tasks.map((t,j)=>{
        if(t?.id!==String(i+1)+'.'+String(j+1)||!nonempty(t.title)||!nonempty(t.skills)||
           !Array.isArray(t.ids)||!t.ids.every(id=>typeof id==='string'&&safeID.test(id))||
           new Set(t.ids).size!==t.ids.length)throw Error('Invalid guide task');
        count++;
        return {id:t.id,title:t.title,skills:t.skills,ids:[...t.ids]};
      });
      return {id:d.id,title:courseDomains[i].title,weight:courseDomains[i].weight,tasks};
    });
    if(count!==specs[slug].tasks)throw Error('Incomplete AWS task list');
    return domains;
  }
  async function preload(slug){
    if(!Object.hasOwn(specs,slug))throw Error('Invalid exam');
    const r=await fetch('./qa-coverage-'+slug+'.json?v=7',{signal:AbortSignal.timeout(5000)});
    if(!r.ok)throw Error('Guide unavailable');
    return r.json();
  }
  const domainsByCourse=new Map();
  async function load(slug,courseDomains,pending){
    if(!Object.hasOwn(specs,slug))throw Error('Invalid exam');
    if(!domainsByCourse.has(slug)){
      // A caller may begin the same download sooner; still validate against the course domains.
      domainsByCourse.set(slug,(pending??preload(slug)).then(raw=>validate(raw,slug,courseDomains)));
    }
    try{return await domainsByCourse.get(slug);}
    catch(e){domainsByCourse.delete(slug);throw e;}
  }
  const guideURL=slug=>Object.hasOwn(specs,slug)
    ? 'https://docs.aws.amazon.com/aws-certification/latest/'+specs[slug].path+'.html' : '';
  root.StudyTrackCoverage=Object.freeze({specs,validate,preload,load,guideURL});
  if(typeof module!=='undefined')module.exports=root.StudyTrackCoverage;
})(typeof window==='undefined'?globalThis:window);
