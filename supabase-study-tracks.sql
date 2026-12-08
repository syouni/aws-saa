-- Learning Lab cloud certification tracks. Existing SAA tables are deliberately untouched.
create table if not exists public.study_cert_questions (
  id text primary key,
  track text not null check (track in ('dva','sap','dop')),
  domain text not null check (domain ~ '^[a-z][a-z0-9-]{0,45}$'),
  prompt text not null,
  choices text[] not null check (cardinality(choices) in (4,5) and array_position(choices,null) is null),
  correct smallint[] not null check (cardinality(correct) between 1 and 2 and array_position(correct,null) is null and correct <@ array[0,1,2,3,4]::smallint[]),
  explanation text not null,
  is_published boolean not null default false,
  unique(track,id),
  check (id ~ ('^' || track || '-v1-[0-9]{3}$')),
  check (cardinality(choices) = cardinality(correct) + 3 and (cardinality(choices) = 5 or not (4 = any(correct)))),
  check (cardinality(correct) = 1 or correct[1] < correct[2])
);
create table if not exists public.study_cert_attempts (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  attempt_id uuid not null,
  track text not null,
  question_id text not null,
  selected smallint[] not null check (cardinality(selected) between 1 and 5 and array_position(selected,null) is null and selected <@ array[0,1,2,3,4]::smallint[]),
  answered_at timestamptz not null,
  created_at timestamptz not null default now(),
  primary key (user_id,attempt_id),
  foreign key (track,question_id) references public.study_cert_questions(track,id)
);
create index if not exists study_cert_attempts_user_track on public.study_cert_attempts (user_id,track,created_at,attempt_id);
create index if not exists study_cert_attempts_question on public.study_cert_attempts (track,question_id);
alter table public.study_cert_questions enable row level security;
alter table public.study_cert_attempts enable row level security;
revoke all on public.study_cert_questions,public.study_cert_attempts from public,anon,authenticated;
grant select on public.study_cert_questions to anon,authenticated;
grant select on public.study_cert_attempts to authenticated;
grant insert (user_id,attempt_id,track,question_id,selected,answered_at) on public.study_cert_attempts to authenticated;
create policy study_cert_read_published on public.study_cert_questions for select to anon,authenticated using (is_published);
create policy study_cert_read_own on public.study_cert_attempts for select to authenticated using ((select auth.uid())=user_id);
create policy study_cert_append_own on public.study_cert_attempts for insert to authenticated with check ((select auth.uid())=user_id);
