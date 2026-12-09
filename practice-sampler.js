'use strict';

(function () {
  const roundSize = 20;
  const weightFor = stat => {
    if (!stat) return 2.6;
    const recentWrong = stat.recent.findIndex(event => !event.wrong);
    const streak = recentWrong === -1 ? stat.recent.length : recentWrong;
    // Keep mastered questions in rotation. Add bounded bonuses for wrong answers.
    return 0.65 + 1.5 / (1 + 0.45 * stat.count)
      + 1.8 * stat.wrong / (stat.count + 1)
      + 0.35 * Math.min(5, stat.wrong)
      + 0.6 * streak;
  };

  function draw(eligibleQuestions, attempts, limit = roundSize, random = Math.random) {
    const count = Math.max(0, Math.min(roundSize, Number.isFinite(limit) ? Math.floor(limit) : roundSize));
    if (!count) return [];
    const questions = new Map();
    for (const question of eligibleQuestions) {
      if (question?.id && !questions.has(question.id)) questions.set(question.id, question);
    }
    const stats = new Map();
    const seen = new Set();
    for (const [order, attempt] of attempts.entries()) {
      const question = questions.get(attempt?.question_id);
      const selected = attempt?.selected;
      if (!question || !Array.isArray(selected) || !selected.length || !selected.every(Number.isInteger)) continue;
      const id = attempt.attempt_id || '';
      if (id && seen.has(id)) continue;
      if (id) seen.add(id);
      const wrong = selected.length !== question.correct.length || !question.correct.every(x => selected.includes(x));
      const stat = stats.get(question.id) || {count: 0, wrong: 0, recent: []};
      stat.count++;
      if (wrong) stat.wrong++;
      stat.recent.push({wrong, time: Date.parse(attempt.answered_at) || 0, id, order});
      stat.recent.sort((a, b) => b.time - a.time || b.id.localeCompare(a.id) || b.order - a.order);
      if (stat.recent.length > 3) stat.recent.pop();
      stats.set(question.id, stat);
    }
    // Independent rate-weighted exponential keys give a weighted draw without replacement.
    return [...questions.values()].map(question => ({
      question,
      rank: -Math.log(Math.max(Number.EPSILON, 1 - random())) / weightFor(stats.get(question.id))
    })).sort((a, b) => a.rank - b.rank).slice(0, count).map(item => item.question);
  }

  const api = Object.freeze({draw});
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (typeof window === 'object') window.StudyPracticeSampler = api;
})();
