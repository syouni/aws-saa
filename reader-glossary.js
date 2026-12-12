(() => {
  'use strict';
  // Pasted terms may use fullwidth characters or a typographic dash. Treat
  // separators as spaces without changing the displayed definitions.
  const normalize = text => text.normalize('NFKC').toLowerCase().replace(/[\p{P}\p{Z}\s\u2212]+/gu,' ').trim();
  const termId = code => typeof code==='string' && code.length<=40 && /^[A-Z0-9]+(?:[ ./-][A-Z0-9]+)*$/i.test(code)
    ? 'term-'+code.toLowerCase().replace(/[ ./-]/g,'-') : null;
  window.StudyGlossary = Object.freeze({normalize,termId});
})();
