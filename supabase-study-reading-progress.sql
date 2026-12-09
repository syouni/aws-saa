-- Study Lab tutorial progress. Preserve existing local storage and practice tables.
-- Update the allowlist when adding new independently markable tutorial chapters.
create table public.study_reading_progress (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  track text not null,
  chapter_id text not null,
  is_read boolean not null default true,
  updated_at timestamptz not null default pg_catalog.statement_timestamp(),
  primary key (user_id, track, chapter_id),
  constraint study_reading_known_chapter check ((track, chapter_id) in (
    ('saa', 'network'), ('saa', 'compute'), ('saa', 'storage'), ('saa', 'database'), ('saa', 'security'), ('saa', 'resilience'), ('saa', 'cost'), ('saa', 'decision-workshop'), ('saa', 'recovery-workshop'),
    ('dva', 'dva-lesson-1'), ('dva', 'dva-lesson-2'), ('dva', 'dva-lesson-3'), ('dva', 'dva-lesson-4'), ('dva', 'dva-lesson-5'), ('dva', 'dva-lesson-6'), ('dva', 'dva-lesson-7'), ('dva', 'dva-lesson-8'),
    ('sap', 'hybrid'), ('sap', 'events'), ('sap', 'landingzone'), ('sap', 'economics'), ('sap', 'continuity'), ('sap', 'automation'), ('sap', 'cutover-rehearsal'), ('sap', 'cost-control-review'), ('sap', 'ai-integrated-design'),
    ('dop', 'sdlc'), ('dop', 'iac'), ('dop', 'resilience'), ('dop', 'observability'), ('dop', 'incident'), ('dop', 'security'), ('dop', 'release-safety'), ('dop', 'incident-runbook')
  ))
);

comment on table public.study_reading_progress is 'Account-private tutorial chapter state; false represents an explicit unmark.';
alter table public.study_reading_progress enable row level security;
revoke all on table public.study_reading_progress from public, anon, authenticated;
grant select, insert, update on table public.study_reading_progress to authenticated;

create policy study_reading_select_own on public.study_reading_progress
  for select to authenticated using ((select auth.uid()) = user_id and coalesce((select auth.jwt() ->> 'is_anonymous'), 'false') = 'false');
create policy study_reading_insert_own on public.study_reading_progress
  for insert to authenticated with check ((select auth.uid()) = user_id and coalesce((select auth.jwt() ->> 'is_anonymous'), 'false') = 'false');
create policy study_reading_update_own on public.study_reading_progress
  for update to authenticated using ((select auth.uid()) = user_id and coalesce((select auth.jwt() ->> 'is_anonymous'), 'false') = 'false') with check ((select auth.uid()) = user_id and coalesce((select auth.jwt() ->> 'is_anonymous'), 'false') = 'false');

create function public.study_reading_touch_updated_at() returns trigger
language plpgsql security invoker set search_path = ''
as $body$
begin
  new.updated_at := pg_catalog.statement_timestamp();
  return new;
end;
$body$;
revoke all on function public.study_reading_touch_updated_at() from public, anon, authenticated;

create trigger study_reading_set_updated_at before update on public.study_reading_progress
  for each row execute function public.study_reading_touch_updated_at();
