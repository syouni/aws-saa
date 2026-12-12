# DVA / SAP / DOP sequential presentation audit

Use a clean isolated checkout and the complete, read-only **500 active canonical
questions for one track**, including both the original rationale and technical
fields (`option_reasons` and `review_source`; include explicit nulls if absent in
the catalog). Sort by canonical ID; ranges are 1-based and inclusive.

```sh
node scripts/apply-track-audit.cjs dva public-dva-catalog.json 1 12 dva-001-012.json
# Repeat with --write only after reading the expected exact scope.
```

Input is one ordered array or an object with `rows` or `entries`, one independently
reviewed row per position, including pass and inconclusive rows. Do not fill a
missing row, or infer fingerprints from unreviewed data. Collect this from the
actual deployed learner view using `saa-plain.js`:

- `id`, numeric `position`, `status` (fix/pass/inconclusive), `answer` (original
  ordered indices or letters), and the deciding `condition`.
- `canonicalRevision=fingerprint(q)` and
  `canonicalReviewRevision=reviewFingerprint(q)` from the full canonical record.
- `displayRevision=fingerprint(displayFor(q, originalOverlay, track))`.
  Instead of this hash, `displayed` may carry the exact `{prompt,choices,correct}`
  actually shown/graded by the existing site, in its original order. Any supplied
  `optionOrder` (exact old visible labels) or `displayReviewRevision` (the reviewed
  visible technical metadata digest) must also match the original learner view.
- `sources` contains official AWS primary documentation URLs; independently
  checked upstream primary references (such as a protocol specification) may be
  recorded separately in `upstreamSources`. Supplemental sources are never used
  to publish a link labeled AWS documentation.
- `evidence`: one independent option rationale per option, as a letter-keyed
  object or display-ordered array. A fix requires `issue` and a sparse `plain`
  object and/or a fully authored `example`. Pass and inconclusive rows never
  supply edits.

The `plain` object can edit `scene`, `why`, `trap`, `prompt`, `choices`,
`professional:{previous,text}`, `optionReasons`, and `reviewSource`. Optional
`revision` and `reviewRevision` values must match the canonical record. The
compiler always pins fixes to both revisions. Choice text edits keep every
original semantic option in its own position; don't collapse or reorder them.
A grader key, question ID, tag, domain or archive/catalog field is not writable.

`example` uses `{title,roles,steps:[input,action,output],limit}`; existing examples
are preserved unless explicitly replaced, and compiled in
`scripts/editorial/<track>-examples.txt`. Only the one track's manifest and its
source file can be written. The CLI has no network or database access and does
not bump the browser cache itself. A release should verify exact published
assets, check the real canonical snapshot was current, and run the unit and
browser suites before deploying.
