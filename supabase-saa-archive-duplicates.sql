-- Keep the original SAA question rows, options and all attempts.
-- The existing published-catalog policies hide these duplicates from new practice.
do $study_lab_archive$
begin
  if (select count(*) from public.saa_catalog_questions) <> 503
     or (select count(*) from public.saa_catalog_questions where id in ('saa-v1-053','saa-v1-054','saa-v1-055')) <> 3 then
    raise exception 'Unexpected SAA catalog before archival; no changes made';
  end if;
  update public.saa_catalog_questions
      set is_published=false
      where is_published and id in ('saa-v1-053','saa-v1-054','saa-v1-055');
  if (select count(*) from public.saa_catalog_questions where is_published) <> 500 then
    raise exception 'Expected exactly 500 published SAA questions; archival rolled back';
  end if;
end;
$study_lab_archive$;
