(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  const slug = params.get('course');
  const exams = {
    dva: { code:'DVA-C03', name:'开发人员 · 助理级' },
    sap: { code:'SAP-C03', name:'解决方案架构师 · 专业级' },
    dop: { code:'DOP-C02', name:'DevOps 工程师 · 专业级' }
  };
  const byId = id => document.getElementById(id);
  const loading = byId('lab-loading');
  const safeId = /^[a-z][a-z0-9-]{0,45}$/;
  if (!Object.hasOwn(exams, slug)) {
    loading.textContent = '没有这门考试的题库。请从「课程目录」重新选择。';
    return;
  }
  const exam = exams[slug];
  document.title = '学习实验室 · ' + exam.code + ' · 刷题';
  const code = byId('practice-course-code');
  const name = byId('practice-course-name');
  // During a Pages rollout, a cached earlier shell can request the new loader.
  if (code) code.textContent = exam.code;
  else if (byId('title')) byId('title').textContent = exam.code + ' 中文题库';
  if (name) name.textContent = exam.name;
  async function init() {
    try {
      // This route shows a chapter title too, so use the same manifest edition as lab.js.
      const courseRequest = fetch('./track-' + slug + '.json?v=6');
      const mapping = window.StudyTrackCoverage;
      const mappingRequest = mapping?.preload?.(slug);
      // Handle an early failure even if the course never finishes loading.
      // Passing the original promise below preserves the fallback without refetching.
      mappingRequest?.catch(() => {});
      const response = await courseRequest;
      if (!response.ok) throw Error('Unable to open catalog.');
      const course = await response.json();
      if (course?.slug !== slug || !Array.isArray(course.domains) || !course.domains.length ||
          !Array.isArray(course.questions) || !course.questions.length ||
          !course.domains.every(d => safeId.test(d.id) && typeof d.title === 'string' && d.title.trim())) {
        throw Error('Invalid catalog.');
      }
      const titles = new Map(course.domains.map(d => [d.id,d.title]));
      if (titles.size !== course.domains.length) throw Error('Duplicate domains.');
      const from = (course.chapters || []).find(c => c.id === params.get('from') && safeId.test(c.id));
      const back = byId('chapter-back');
      back.href = './track.html?course=' + slug + (from ? '#section-' + from.id : '#chapters');
      back.textContent = from ? '返回章节：' + from.title : '按章节练';
      back.hidden = false;
      const resources = byId('practice-course-resources');
      if (resources) {
        resources.href = './track.html?course=' + slug + '#resources';
        resources.hidden = false;
      }
      for (const [id,title] of titles) {
        const option = new Option(title,id);
        byId('catalog-type').add(option);
      }
      let coverage=[];
      try { coverage=await mapping?.load(slug,course.domains,mappingRequest)||[]; } catch {}
      const coverageLink=byId('track-coverage-link');
      if(coverage.length&&coverageLink) {
        coverageLink.href='./track-coverage.html?course='+slug;
        coverageLink.hidden=false;
      }
      window.STUDY_TRACK = Object.freeze({
        slug, questions:course.questions, coverage, domainTitle:id=>titles.get(id)||id, domainIds:[...titles.keys()],
        chapterBack: from ? { href: back.getAttribute('href'), title: from.title } : null
      });
      byId('study-practice').hidden = false;
      loading.hidden = true;
      const initialAnchor = location.hash;
      if (/^#[a-z][a-z0-9-]*$/.test(initialAnchor)) requestAnimationFrame(() => {
        if (location.hash === initialAnchor) byId(initialAnchor.slice(1))?.scrollIntoView();
      });
      // The same engine, session and progress keys are used at both legacy and new URLs.
      const engine = document.createElement('script');
      engine.src = './practice.js?v=56';
      engine.onerror = () => {
        const range = byId('round-range'), start = byId('round-start'), status = byId('catalog-status');
        if(range) range.textContent = '练习组件没载入。请刷新重试，也可先点上方「教程」。';
        if(start) start.textContent = '练习未载入';
        if(status) status.textContent = '练习组件没载入。请刷新重试。';
      };
      document.head.append(engine);
    } catch {
      loading.textContent = '这门考试的题库暂时打不开。请刷新页面，或者回首页。';
    }
  }
  void init();
})();
