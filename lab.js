(function(){
  'use strict';
  const qs = new URLSearchParams(location.search);
  if (qs.get('view') === 'practice') return; // Legacy URL redirect runs in the document head.
  const slug = qs.get('course');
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
      return u.protocol === 'https:' && !u.username && !u.password && !u.port && (
        u.hostname === 'amazon.com' || u.hostname.endsWith('.amazon.com') ||
        u.hostname === 'skillbuilder.aws' || u.hostname.endsWith('.skillbuilder.aws') || u.hostname === 'repost.aws');
    } catch { return false; }
  };
  const goodText = x => typeof x === 'string' && x.trim().length > 0;
  const domainId = /^[a-z][a-z0-9-]{0,45}$/;
  const goodBeginner = b => b && [b.question,b.check?.question,b.check?.answer].every(goodText) &&
    Array.isArray(b.flow) && b.flow.length === 3 && b.flow.every(goodText);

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
      c.links = Array.isArray(c.links) ? c.links.filter(l=>goodText(l?.label)&&cleanLink(l.url)) : [];
      c.beginner = goodBeginner(c.beginner) ? c.beginner : null;
      if(c.lab&&(![c.lab.goal,c.lab.verify,c.lab.cost].every(goodText)||!Array.isArray(c.lab.steps)||!c.lab.steps.length||!c.lab.steps.every(goodText))) throw Error('Invalid lab.');
    }
    return course;
  }
  const lookupText = window.StudyGlossary?.normalize || (text => text.normalize('NFKC').toLowerCase());
  const termAnchor = /^#term-[a-z0-9]+(?:-[a-z0-9]+)*$/;
  async function loadGlossary(vm,{retry=false,beforeReady}={}) {
    vm.glossaryState='loading';
    vm.glossaryError='';
    let anchored;
    try {
      const response = await fetch('./study-glossary.json?v=2',{
        signal:AbortSignal.timeout(5000),
        cache:retry?'reload':'default'
      });
      if (!response.ok) throw Error('Glossary unavailable.');
      const glossary = (await response.json())[slug];
      if (!Array.isArray(glossary) || !glossary.length ||
          !glossary.every(row => row && [row.term,row.full,row.zh,row.use].every(goodText)) ||
          new Set(glossary.map(row => row.term)).size !== glossary.length) throw Error('Invalid glossary.');
      anchored = glossary.map(({term,full,zh,use})=>({
        term,full,zh,use,anchor:window.StudyGlossary?.termId(term)||null
      }));
    } catch(error) {
      vm.glossaryError=error?.name==='TimeoutError'?'timeout':'unavailable';
      vm.glossaryState = 'failed';
      return;
    }
    // Only validated, unique glossary codes can become document IDs. A
    // malformed future manifest must not hide its readable definitions.
    const unique = anchored.every(row=>row.anchor) && new Set(anchored.map(row=>row.anchor)).size===anchored.length;
    const finish=beforeReady?.();
    vm.terms = unique ? anchored : anchored.map(row=>({...row,anchor:null}));
    vm.glossaryState = 'ready';
    if(finish) {
      await window.Vue.nextTick();
      finish();
    }
  }
  async function loadResources(vm) {
    try {
      const response = await fetch('./study-resources.json?v=1',{signal:AbortSignal.timeout(5000)});
      if (!response.ok) return;
      const entries = (await response.json())?.[slug];
      if (!Array.isArray(entries)) return;
      const seen = new Set();
      const short = (value,max) => goodText(value) && value.trim().length <= max;
      const approved = entries.slice(0,20).filter(row=>{
        if (!short(row?.title,140) || !short(row.when,360) || !cleanLink(row.url) || seen.has(row.url)) return false;
        seen.add(row.url);
        return true;
      }).slice(0,5).map(row=>({title:row.title.trim(),url:row.url,when:row.when.trim(),access:short(row.access,160)?row.access.trim():''}));
      if (!approved.length) return;
      // The glossary follows resources; don't push a visible search field down
      // when a late resource response makes the preceding section taller.
      const reference=byId('glossary');
      const focus=document.activeElement;
      const target=termAnchor.test(location.hash) ? byId(location.hash.slice(1)) : null;
      const marker=reference?.contains(focus) ? focus : reference?.contains(target) ? target : reference;
      const before=marker?.getBoundingClientRect();
      const preserve=before && before.top<innerHeight && before.bottom>0;
      vm.resources=approved;
      if (preserve) {
        await window.Vue.nextTick();
        const delta=marker.getBoundingClientRect().top-before.top;
        if (marker.isConnected && Math.abs(delta)>1) window.scrollBy({top:delta,behavior:'instant'});
      }
    } catch {
      // The direct AWS exam guide remains available if the supplementary list fails.
    }
  }
  async function init(){
    if(!Object.hasOwn(official,slug)){loading.textContent='没有这条学习路线。请从「全部路线」重新选择。';return;}
    if(!window.Vue){loading.textContent='学习页面暂时没加载成功。刷新页面试试，或回首页继续刷 SAA。';return;}
    try{
      const response=await fetch('./track-'+slug+'.json?v=6');
      if(!response.ok)throw Error('Unable to fetch course.');
      const course=normalize(await response.json());
      const domainTitle=id=>course.domains.find(d=>d.id===id)?.title||id;
      const practiceUrl='./track-practice.html?course='+slug;

      let reading;
      const examSpec=slug==='dva'?'65 道 · 130 分钟':'75 道 · 180 分钟';
      const app=window.Vue.createApp({
        data:()=>({course,practiceUrl,official:official[slug],domainTitle,examSpec,read:[],readingReady:false,resources:[],terms:[],termQuery:'',glossaryState:'loading',glossaryError:'',glossaryRetried:false}),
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
            byId('glossary-search')?.focus({preventScroll:true});
          },
          clearTermOnEscape(event){
            if (event.isComposing || !this.termQuery) return;
            event.preventDefault();
            this.clearTermSearch();
          },
          retryGlossary(){ return retryGlossary(); },
          toggleRead(id){ reading?.toggle(id); }
        }
      });
      const components=window.ArcoVue?.default||window.ArcoVue;
      if(components?.install)app.use(components);
      else app.component('a-tag',{template:'<span class="lab-inline-tag"><slot></slot></span>'});
      const vm = app.mount('#lab-app');
      reading = window.studyReadingProgress?.start({
        track:slug, chapterIds:course.chapters.map(c=>c.id), mount:byId('reading-sync'),
        loginHref:'./account.html?mode=login&return='+encodeURIComponent(location.pathname+location.search+location.hash),
        onChange(read,ready){vm.read=read;vm.readingReady=ready;}
      });
      document.title='学习实验室 · '+course.exam+' · 中文教程';
      loading.hidden=true;
      const initialAnchor=location.hash;
      let glossaryReady=loadGlossary(vm);
      const resourceReady=loadResources(vm);
      function retryGlossary() {
        if(vm.glossaryState!=='failed')return;
        const button=byId('glossary-retry');
        const hash=location.hash;
        const interaction=new AbortController();
        let moved=false;
        const noteMove=event=>{
          if(event.target===button && (event.type==='pointerdown' || (event.type==='keydown' && ['Enter',' '].includes(event.key))))return;
          moved=true;
          interaction.abort();
        };
        for(const event of ['wheel','touchmove','pointerdown','keydown']){
          addEventListener(event,noteMove,{passive:true,signal:interaction.signal});
        }
        const stillHere=()=>!moved && location.hash===hash;
        vm.glossaryRetried=true;
        glossaryReady=loadGlossary(vm,{retry:true,beforeReady:()=>{
          if(!stillHere())return null;
          const restoreFocus=document.activeElement===button;
          return ()=>{
            if(!stillHere())return;
            const term=termAnchor.test(hash)?byId(hash.slice(1)):null;
            if(restoreFocus)(term||byId('glossary-search'))?.focus({preventScroll:true});
            term?.scrollIntoView({block:'start',behavior:'instant'});
          };
        }});
        return glossaryReady.finally(()=>interaction.abort());
      }
      async function revealTerm(hash,stillCurrent) {
        await glossaryReady;
        if (!stillCurrent()) return;
        if (vm.glossaryState==='failed') {
          // Keep the requested term in the URL, but make its recovery control
          // reachable if the learner hasn't navigated away.
          byId('glossary')?.scrollIntoView({block:'start',behavior:'instant'});
          return;
        }
        if (!vm.terms.some(row=>'#'+row.anchor===hash)) return;
        const id=hash.slice(1);
        if (!byId(id)) {
          // A direct term link can name an entry hidden by the current query.
          vm.termQuery='';
          await window.Vue.nextTick();
        }
        if (stillCurrent()) byId(id)?.scrollIntoView({block:'start',behavior:'instant'});
      }
      addEventListener('hashchange',()=>{
        const hash=location.hash;
        if (termAnchor.test(hash)) void revealTerm(hash,()=>location.hash===hash);
      });
      if(initialAnchor === '#glossary' || initialAnchor === '#resources' || termAnchor.test(initialAnchor)) {
        const interaction=new AbortController();
        let moved=false;
        for (const event of ['wheel','touchmove','pointerdown','keydown']) {
          addEventListener(event,()=>{moved=true;},{passive:true,signal:interaction.signal});
        }
        const reveal=()=>{
          if (!moved && location.hash===initialAnchor) {
            byId(initialAnchor.slice(1))?.scrollIntoView({block:'start',behavior:'instant'});
          }
        };
        if (termAnchor.test(initialAnchor)) {
          void revealTerm(initialAnchor,()=>!moved && location.hash===initialAnchor).finally(()=>interaction.abort());
        } else {
          requestAnimationFrame(reveal);
          const layoutReady=initialAnchor==='#glossary' ? Promise.all([glossaryReady,resourceReady]) : resourceReady;
          void layoutReady.then(async()=>{
            await window.Vue.nextTick();
            requestAnimationFrame(()=>{reveal();interaction.abort();});
          });
        }
      } else if(initialAnchor === '#chapters' || initialAnchor.startsWith('#section-')) {
        requestAnimationFrame(()=>{if(location.hash===initialAnchor)byId(initialAnchor.slice(1))?.scrollIntoView();});
      }
    }catch{loading.hidden=false;loading.textContent='这条学习路线暂时打不开。请刷新页面，或者回首页。';}
  }
  void init();
})();