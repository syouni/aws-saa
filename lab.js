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
      if(c.lab&&(![c.lab.goal,c.lab.verify,c.lab.cost].every(goodText)||!Array.isArray(c.lab.steps)||!c.lab.steps.length||!c.lab.steps.every(goodText))) throw Error('Invalid lab.');
    }
    return course;
  }
  const lookupText = text => text.normalize('NFKC').toLowerCase();
  async function loadGlossary(vm) {
    try {
      const response = await fetch('./study-glossary.json?v=1');
      if (!response.ok) throw Error('Glossary unavailable.');
      const glossary = (await response.json())[slug];
      if (!Array.isArray(glossary) || !glossary.length ||
          !glossary.every(row => row && [row.term,row.full,row.zh,row.use].every(goodText)) ||
          new Set(glossary.map(row => row.term)).size !== glossary.length) throw Error('Invalid glossary.');
      vm.terms = glossary;
      vm.glossaryState = 'ready';
    } catch {
      vm.glossaryState = 'failed';
    }
  }
  async function init(){
    if(!Object.hasOwn(official,slug)){loading.textContent='没有这条学习路线。请从「全部路线」重新选择。';return;}
    if(!window.Vue){loading.textContent='学习页面暂时没加载成功。刷新页面试试，或回首页继续刷 SAA。';return;}
    try{
      const response=await fetch('./track-'+slug+'.json?v=2');
      if(!response.ok)throw Error('Unable to fetch course.');
      const course=normalize(await response.json());
      const domainTitle=id=>course.domains.find(d=>d.id===id)?.title||id;
      const prefix='./track.html?course='+slug;

      const readingKey='study-lab:read:v1:'+slug, chapterIds=new Set(course.chapters.map(c=>c.id));
      let saved=[];
      try{const x=JSON.parse(localStorage.getItem(readingKey)||'[]');if(Array.isArray(x))saved=[...new Set(x.filter(id=>chapterIds.has(id)))];}catch{}
      const examSpec=slug==='dva'?'65 道 · 130 分钟':'75 道 · 180 分钟';
      const app=window.Vue.createApp({
        data:()=>({course,practicing,learnUrl:prefix,practiceUrl:prefix+'&view=practice',official:official[slug],domainTitle,examSpec,read:saved,terms:[],termQuery:'',glossaryState:'loading'}),
        computed:{
          nextUnread(){return this.course.chapters.find(c=>!this.read.includes(c.id));},
          matchingTerms(){
            const words=lookupText(this.termQuery).trim().split(/\s+/).filter(Boolean);
            return this.terms.filter(row=>{
              const english=lookupText(row.full);
              const zh=lookupText(row.zh);
              const use=lookupText(row.use);
              const term=lookupText(row.term);
              return words.every(word=>term.includes(word)||english.includes(word)||zh.includes(word)||use.includes(word));
            });
          }
        },
        methods:{
          clearTermSearch(){
            this.termQuery='';
            byId('glossary-search')?.focus();
          },
          toggleRead(id){
            this.read=this.read.includes(id)?this.read.filter(x=>x!==id):[...this.read,id];
            try{localStorage.setItem(readingKey,JSON.stringify(this.read));}catch{}
          }
        }
      });
      const components=window.ArcoVue?.default||window.ArcoVue;
      if(components?.install)app.use(components);
      else app.component('a-tag',{template:'<span class="lab-inline-tag"><slot></slot></span>'});
      const vm = app.mount('#lab-app');
      document.title='学习实验室 · '+course.exam+' · '+(practicing?'刷题':'中文教程');
      loading.hidden=true;
      if(!practicing) {
        const initialAnchor=location.hash;
        const glossaryReady=loadGlossary(vm);
        if(initialAnchor === '#glossary' || initialAnchor === '#resources') {
          requestAnimationFrame(()=>{
            const section=byId(initialAnchor.slice(1));
            if(!section||location.hash!==initialAnchor)return;
            section.scrollIntoView();
            const loadingScrollY=window.scrollY;
            void glossaryReady.then(async()=>{
              await window.Vue.nextTick();
              if(location.hash===initialAnchor&&Math.abs(window.scrollY-loadingScrollY)<4) section.scrollIntoView();
            });
          });
        } else if(initialAnchor === '#chapters' || initialAnchor.startsWith('#section-')) {
          requestAnimationFrame(()=>{if(location.hash===initialAnchor)byId(initialAnchor.slice(1))?.scrollIntoView();});
        }
        return;
      }
      byId('study-practice').hidden=false;
      byId('title').textContent=course.exam+' 中文练习';
      const from=course.chapters.find(c=>c.id===qs.get('from'));
      if(from) {
        const back=byId('chapter-back');
        back.href=prefix+'#section-'+from.id;
        back.textContent='← 返回章节：'+from.title;
        byId('chapter-origin').hidden=false;
      }
      for(const d of course.domains) {
        const o=document.createElement('option');o.value=d.id;o.textContent=d.title;byId('catalog-type').append(o);
      }
      window.STUDY_TRACK=Object.freeze({slug,questions:course.questions,domainTitle,domainIds:course.domains.map(d=>d.id)});
      const engine=document.createElement('script');
      engine.src='./practice.js?v=8';
      engine.onerror=()=>{byId('catalog-status').textContent='练习组件没载入。请刷新页面重试。';};
      document.head.append(engine);
    }catch{loading.hidden=false;loading.textContent='这条学习路线暂时打不开。请刷新页面，或者回首页。';}
  }
  void init();
})();