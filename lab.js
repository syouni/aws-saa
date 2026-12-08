(function(){
  'use strict';
  const qs = new URLSearchParams(location.search);
  const slug = qs.get('course'), practicing = qs.get('view') === 'practice';
  const official = {
    dva: 'https://docs.aws.amazon.com/zh_cn/aws-certification/latest/developer-associate-03/developer-associate-03.html',
    sap: 'https://docs.aws.amazon.com/zh_cn/aws-certification/latest/solutions-architect-professional-03/solutions-architect-professional-03.html',
    dop: 'https://docs.aws.amazon.com/zh_cn/aws-certification/latest/devops-engineer-professional-02/devops-engineer-professional-02.html'
  };
  const byId = id => document.getElementById(id);
  const loading = byId('lab-loading');
  const cleanLink = value => {
    try {
      const u=new URL(value);
      return u.protocol === 'https:' && !u.username && !u.password && (
        u.hostname === 'amazon.com' || u.hostname.endsWith('.amazon.com') ||
        u.hostname === 'skillbuilder.aws' || u.hostname === 'repost.aws');
    } catch { return false; }
  };
  const goodText = x => typeof x === 'string' && x.trim().length > 0;
  const domainId = /^[a-z][a-z0-9-]{0,45}$/;
  function normalize(course) {
    if (course?.slug !== slug || !goodText(course.name) || !goodText(course.exam) || !goodText(course.subtitle) || !Array.isArray(course.domains) || !Array.isArray(course.chapters) || !Array.isArray(course.questions)) throw Error('Unknown study route.');
    const ids = new Set();
    for(const d of course.domains) {
      if(!domainId.test(d.id)||ids.has(d.id)||!goodText(d.title)||!Number.isInteger(d.weight)||d.weight<=0)throw Error('Invalid exam domain.');
      ids.add(d.id);
    }
    if(course.domains.reduce((n,d)=>n+d.weight,0)!==100 || !course.chapters.length || !course.questions.length)throw Error('Missing content.');
    for(const c of course.chapters) {
      if(!ids.has(c.domain)||!domainId.test(c.id)||![c.title,c.summary,c.example].every(goodText)||!c.points?.every(p=>[p.title,p.text].every(goodText)))throw Error('Invalid lesson.');
      c.links = Array.isArray(c.links) ? c.links.filter(l=>goodText(l.label)&&cleanLink(l.url)) : [];
    }
    return course;
  }
  async function init(){
    if(!Object.hasOwn(official,slug)){loading.textContent='没有这条学习路线。请从「全部路线」重新选择。';return;}
    if(!window.Vue){loading.textContent='学习页面暂时没加载成功。刷新页面试试，或回首页继续刷 SAA。';return;}
    try{
      const response=await fetch('./track-'+slug+'.json?v=1');
      if(!response.ok)throw Error('Unable to fetch course.');
      const course=normalize(await response.json());
      const domainTitle=id=>course.domains.find(d=>d.id===id)?.title||id;
      const prefix='./track.html?course='+slug;
      const app=window.Vue.createApp({data:()=>({course,practicing,learnUrl:prefix,practiceUrl:prefix+'&view=practice',official:official[slug],domainTitle})});
      const components=window.ArcoVue?.default||window.ArcoVue;
      if(components?.install)app.use(components);
      else app.component('a-tag',{template:'<span class="lab-inline-tag"><slot></slot></span>'});
      if(window.matchMedia('(prefers-color-scheme: dark)').matches)document.body.setAttribute('arco-theme','dark');
      app.mount('#lab-app');
      document.title='学习实验室 · '+course.exam+' · '+(practicing?'刷题':'中文教程');
      loading.hidden=true;
      if(!practicing) {
        if(location.hash.startsWith('#section-'))requestAnimationFrame(()=>byId(location.hash.slice(1))?.scrollIntoView());
        return;
      }
      byId('study-practice').hidden=false;
      byId('title').textContent=course.exam+' 中文练习';
      for(const d of course.domains) {
        const o=document.createElement('option');o.value=d.id;o.textContent=d.title;byId('catalog-type').append(o);
      }
      window.STUDY_TRACK=Object.freeze({slug,questions:course.questions,domainTitle,domainIds:course.domains.map(d=>d.id)});
      const engine=document.createElement('script');
      engine.src='./practice.js?v=6';
      engine.onerror=()=>{byId('catalog-status').textContent='练习组件没载入。请刷新页面重试。';};
      document.head.append(engine);
    }catch{loading.hidden=false;loading.textContent='这条学习路线暂时打不开。请刷新页面，或者回首页。';}
  }
  void init();
})();