/* Related public exam-guide tasks and hand-matched offline examples.
   These are entry points, not claims that each question covers the whole chapter. */
(() => {
  'use strict';
  const chapters = {
    network: ['网络', 'guide-3-4', [526,528,538]],
    compute: ['计算', 'guide-3-2', [532,535,536,542]],
    storage: ['存储', 'guide-3-1', [527,528,540,541]],
    database: ['数据库', 'guide-3-3', [531,543]],
    security: ['安全', 'guide-1-1', [525,526,527,529,530,537]],
    resilience: ['弹性与容灾', 'guide-2-2', [531,532,533,534,535]],
    cost: ['成本', 'guide-4-2', [541,542,543,544]],
    'decision-workshop': ['架构题拆解', 'guide-2-1', [528,535,538,540,543]],
    'recovery-workshop': ['故障演练', 'guide-2-2', [531,532,533]],
  };
  window.StudySaaChapters = Object.freeze({
    lookup(id) {
      if (typeof id !== 'string' || !Object.hasOwn(chapters, id)) return null;
      const [title, guide, questions] = chapters[id];
      return { id, title, guide, group: 'chapter-' + id,
        examples: questions.map(n => 'saa-v1-' + n), href: './saa.html#' + id };
    },
  });
})();
