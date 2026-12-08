-- AWS SAA practice, version 1. Run in the project's SQL Editor, as project owner.
-- No service secret or password is part of this migration.
begin;
create table if not exists public.saa_attempts (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  attempt_id uuid not null,
  question_id text not null check (question_id ~ '^saa-v1-[0-9]{3}$'),
  selected smallint[] not null check (
    cardinality(selected) between 1 and 5
    and array_position(selected, null) is null
    and selected <@ array[0,1,2,3,4]::smallint[]
  ),
  answered_at timestamptz not null,
  created_at timestamptz not null default now(),
  primary key (user_id, attempt_id)
);
create index if not exists saa_attempts_user_time on public.saa_attempts
  (user_id, created_at, attempt_id);
alter table public.saa_attempts enable row level security;
revoke all on public.saa_attempts from public, anon, authenticated;
grant select on public.saa_attempts to authenticated;
grant insert (user_id, attempt_id, question_id, selected, answered_at) on public.saa_attempts to authenticated;
drop policy if exists saa_read_own_attempts on public.saa_attempts;
create policy saa_read_own_attempts on public.saa_attempts for select to authenticated
  using ((select auth.uid()) = user_id);
drop policy if exists saa_insert_own_attempts on public.saa_attempts;
create policy saa_insert_own_attempts on public.saa_attempts for insert to authenticated
  with check ((select auth.uid()) = user_id);
commit;
