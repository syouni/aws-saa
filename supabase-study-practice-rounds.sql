-- Completed practice-round history. No changes to existing answer history.
create table public.study_practice_rounds (
  user_id uuid not null references auth.users(id) on delete cascade,
  track text not null check (track in ('saa','dva','sap','dop')),
  round_id uuid not null,
  completed_at timestamptz not null check (isfinite(completed_at)),
  filter_mode text not null check (filter_mode in ('all','unanswered','wrong')),
  category text not null check (category ~ '^[a-z0-9][a-z0-9_-]{0,63}$'),
  total_count smallint not null check (total_count between 1 and 20),
  correct_count smallint not null check (correct_count between 0 and total_count),
  answers jsonb not null,
  primary key (user_id, track, round_id),
  constraint study_practice_round_answers_valid check (
    case when jsonb_typeof(answers) = 'array' and octet_length(answers::text) <= 8192 then
      jsonb_array_length(answers) = total_count
      and jsonb_array_length(jsonb_path_query_array(answers, '$[*] ? (@.correct == true)')) = correct_count
      and not jsonb_path_exists(answers,
        '$[*] ? (@.type() != "object" || !exists(@.question_id) || !exists(@.selected) || !exists(@.correct) || @.question_id.type() != "string" || !(@.question_id like_regex "^(saa|dva|sap|dop)-v1-[0-9]{3}$") || !(@.question_id starts with $prefix) || @.correct.type() != "boolean" || @.selected.type() != "array" || @.selected.size() < 1 || @.selected.size() > 5 || exists(@.selected[*] ? (@.type() != "number" || !(@ == 0 || @ == 1 || @ == 2 || @ == 3 || @ == 4))))',
        jsonb_build_object('prefix', track || '-v1-'))
    else false end
  )
);
create index study_practice_rounds_history_idx on public.study_practice_rounds (user_id, track, completed_at desc, round_id desc);
alter table public.study_practice_rounds enable row level security;
revoke all on public.study_practice_rounds from public, anon, authenticated;
grant select, insert on public.study_practice_rounds to authenticated;
create policy study_practice_rounds_owner_select on public.study_practice_rounds for select to authenticated
  using ((select auth.uid()) = user_id and (select auth.jwt()->>'is_anonymous') is distinct from 'true');
create policy study_practice_rounds_owner_insert on public.study_practice_rounds for insert to authenticated
  with check ((select auth.uid()) = user_id and (select auth.jwt()->>'is_anonymous') is distinct from 'true');
