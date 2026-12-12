'use strict';
(async function(){
  const node=(tag,text,clazz)=>{
    const el=document.createElement(tag);
    if(text)el.textContent=text;
    if(clazz)el.className=clazz;
    return el;
  };
  const by=id=>document.getElementById(id);
  const slug=new URLSearchParams(location.search).get('course');
  const service=window.StudyTrackCoverage;
  const exam=Object.hasOwn(service.specs,slug)?service.specs[slug]:null;
  if(!exam){
    by('coverage-status').textContent='没有找到这门考试，请从课程首页进入。';
    return;
  }
  const practice='./track-practice.html?course='+slug;
  by('coverage-exam').textContent=exam.code+' · 公开考纲';
  document.title=exam.code+' 考纲与练习覆盖 · 学习实验室';
  by('coverage-practice').href=practice;by('coverage-practice').hidden=false;
  by('coverage-official').href=service.guideURL(slug);by('coverage-official').hidden=false;
  try{
    const r=await fetch('./track-'+slug+'.json?v=5',{signal:AbortSignal.timeout(5000)});
    if(!r.ok)throw Error('Course unavailable');
    const track=await r.json();
    if(track.slug!==slug||!Array.isArray(track.domains))throw Error('Invalid course');
    const ds=await service.load(slug,track.domains);
    const tasks=ds.flatMap(d=>d.tasks);
    by('coverage-status').textContent=tasks.filter(t=>t.ids.length).length+' / '+tasks.length+' 项任务有已复核代表题。';
    for(const d of ds){
      const section=node('section',null,'domain');
      const heading=node('h2',d.title);
      heading.append(node('span',d.weight+'%','weight'));
      section.append(heading);
      for(const t of d.tasks){
        const a=node('article',null,'task');
        const taskKey='guide-'+t.id.replace('.','-');
        const title=node('h3',t.id+' '+t.title);title.id=taskKey+'-title';
        a.id=taskKey;a.tabIndex=-1;a.setAttribute('aria-labelledby',title.id);
        a.append(title,node('p',t.skills));
        if(t.ids.length){
          const link=node('a','练 '+t.ids.length+' 道代表题','practice-link');
          link.href=practice+'&set='+taskKey+'&from='+taskKey;
          a.append(link);
        }else a.append(node('p','代表题待复核'));
        section.append(a);
      }
      by('coverage-domains').append(section);
    }
    window.StudyCoverageFind?.mount(by('coverage-domains'));
    const anchor = location.hash;
    if (/^#guide-[1-9][0-9]*-[1-9][0-9]*$/.test(anchor)) {
      requestAnimationFrame(() => {
        if (location.hash !== anchor) return;
        const task = document.getElementById(anchor.slice(1));
        task?.focus({preventScroll:true});
        task?.scrollIntoView({block:'start',behavior:'instant'});
      });
    }
  }catch{
    by('coverage-status').textContent='这门考试的考纲映射暂未发布或未载入。仍可打开官方指南和日常刷题。';
  }
})();
