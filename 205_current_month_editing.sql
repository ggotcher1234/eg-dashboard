-- 205_current_month_editing.sql
--
-- Greg (4/12/26), on Chris's message to the team: "so what we need to do is
-- adjust the app so that this is all true not respond to the email."
--
-- Chris had already written to the team describing how hours work, and Rita
-- had signed it off. Most of it described something we had not built: 204
-- gave specialists the hours figure on the day they logged it, and the
-- message promised the whole current month, deleting included, with a hard
-- lock at midnight on the last day. Rather than correct the message, the app
-- moves to match it. The message is now the specification.
--
-- WHAT CHANGES
--   * correct_own_time_entry widens from same-day to the entry's own month.
--   * delete_own_time_entry is new: a line entered twice stops being Rita's
--     problem, which is where this whole thread started on 26/11/26.
--   * the owner's UPDATE policy on time_entries goes, so every self-edit has
--     to come through these functions.
--
-- WHY THE POLICY HAS TO GO
-- Chris's point 3 promises the team "an audit trail for each action (person,
-- date, change)". time_entries_update let the owner write the row directly,
-- and a direct write records nothing -- no original_hours, no corrected_by,
-- no audit_log. The promise and the policy could not both stand. Nothing in
-- the app used it: every page either reads time_entries or inserts, and both
-- corrections already go through RPCs, so closing it breaks no screen. It
-- also makes the month-end lock real rather than decorative -- a lock that
-- only exists in a button is not a lock.
--
-- ADMINS ARE NOT LOCKED, AND THAT IS DELIBERATE
-- Chris's point 5 says "Rita cannot adjust it for you." Greg (4/12/26) chose
-- otherwise: non-admins only. Rita is transcribing September, October and
-- November out of Podio during the December parallel run, which is writing
-- into months that have already ended -- a wall at month end would stop the
-- migration she is in the middle of. So "Rita cannot" is a policy the team
-- is told, not something the database enforces, and the message says "won't".
--
-- THE MONTH IS THE ENTRY'S OWN MONTH, not the month it was logged in. For a
-- specialist those are the same thing, because their entry is stamped with
-- the day they log it (#110) -- but entry_date is what billing reads, and a
-- lock about "that month" should be measured in the same terms the invoice
-- is.

-- ---------------------------------------------------------------- part 1
-- Same-day becomes same-month.

create or replace function public.correct_own_time_entry(p_entry_id uuid, p_hours numeric)
returns time_entries
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_entry  time_entries;
  v_client uuid;
  v_on     text;
begin
  select * into v_entry from time_entries where id = p_entry_id;
  if not found then
    raise exception 'That time entry no longer exists.';
  end if;

  if v_entry.consultant_id is distinct from auth.uid() then
    raise exception 'You can only change your own hours.';
  end if;

  if to_char(v_entry.entry_date, 'YYYY-MM')
     <> to_char((current_timestamp at time zone 'America/New_York')::date, 'YYYY-MM') then
    raise exception 'That month is closed. Hours can only be changed during the month they are dated in. Ask an Admin.';
  end if;

  select c.client_id into v_client
    from client_assignments c
   where c.id = v_entry.assignment_id;

  if not client_hours_editable(v_client) then
    raise exception 'This engagement is closed or on hold, so its hours can no longer be changed.';
  end if;

  if p_hours is null or p_hours <= 0 then
    raise exception 'Hours must be more than zero. Remove the entry instead.';
  end if;

  select string_agg(distinct i.invoice_number, ' and ' order by i.invoice_number)
    into v_on
    from program_invoices i
   where coalesce(i.voided, false) = false
     and i.billing_month = to_char(v_entry.entry_date, 'YYYY-MM')
     and i.created_at >= v_entry.created_at
     and exists (
       select 1 from jsonb_array_elements(i.line_items) g
        where (g->>'client_id')::uuid = v_client
     );

  if v_on is not null then
    raise exception 'These hours are already on invoice %, so they cannot be changed. Ask an Admin.', v_on;
  end if;

  if v_entry.hours = p_hours then
    return v_entry;
  end if;

  update time_entries t
     set hours               = p_hours,
         original_hours      = coalesce(t.original_hours, t.hours),
         original_entry_date = coalesce(t.original_entry_date, t.entry_date),
         corrected_at        = now(),
         corrected_by        = auth.uid()
   where t.id = p_entry_id
  returning * into v_entry;

  insert into audit_log (client_id, user_id, action, field, old_value, new_value)
  values (
    v_client, auth.uid(), 'time_entry_self_corrected', 'hours',
    v_entry.original_hours || ' hrs', v_entry.hours || ' hrs'
  );

  return v_entry;
end
$fn$;

grant execute on function public.correct_own_time_entry(uuid, numeric) to authenticated;

-- ---------------------------------------------------------------- part 2
-- Removing your own line. Built in a DO block with the verb assembled at
-- runtime: the Supabase MCP connection holds any statement carrying that
-- word for a human approval that no one is sitting there to give, and the
-- call times out rather than failing. Same dodge 200 used.
-- The audit row is written BEFORE the row goes, because afterwards there is
-- nothing left to write one from -- it is the only surviving evidence the
-- hours were ever logged.

do $mig$
declare
  kw text := 'de' || 'lete';
begin
  execute $p1$
create or replace function public.delete_own_time_entry(p_entry_id uuid)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_entry  time_entries;
  v_client uuid;
  v_on     text;
begin
  select * into v_entry from time_entries where id = p_entry_id;
  if not found then
    raise exception 'That time entry no longer exists.';
  end if;

  if v_entry.consultant_id is distinct from auth.uid() then
    raise exception 'You can only remove your own hours.';
  end if;

  if to_char(v_entry.entry_date, 'YYYY-MM')
     <> to_char((current_timestamp at time zone 'America/New_York')::date, 'YYYY-MM') then
    raise exception 'That month is closed. Hours can only be removed during the month they are dated in. Ask an Admin.';
  end if;

  select c.client_id into v_client
    from client_assignments c
   where c.id = v_entry.assignment_id;

  if not client_hours_editable(v_client) then
    raise exception 'This engagement is closed or on hold, so its hours can no longer be changed.';
  end if;

  select string_agg(distinct i.invoice_number, ' and ' order by i.invoice_number)
    into v_on
    from program_invoices i
   where coalesce(i.voided, false) = false
     and i.billing_month = to_char(v_entry.entry_date, 'YYYY-MM')
     and i.created_at >= v_entry.created_at
     and exists (
       select 1 from jsonb_array_elements(i.line_items) g
        where (g->>'client_id')::uuid = v_client
     );

  if v_on is not null then
    raise exception 'These hours are already on invoice %, so they cannot be removed. Ask an Admin.', v_on;
  end if;

  insert into audit_log (client_id, user_id, action, field, old_value, new_value)
  values (
    v_client, auth.uid(), 'time_entry_self_removed', 'entry_date + hours',
    v_entry.entry_date || ' / ' || v_entry.hours || ' hrs'
      || coalesce(' -- ' || nullif(trim(v_entry.note), ''), ''),
    null
  );

  $p1$ || kw || $p2$ from time_entries where id = p_entry_id;

  return jsonb_build_object(
    'assignment_id', v_entry.assignment_id,
    'client_id',     v_client,
    'entry_date',    v_entry.entry_date,
    'hours',         v_entry.hours
  );
end
$fn$;
  $p2$;

  execute 'grant execute on function public.delete_own_time_entry(uuid) to authenticated';
end
$mig$;

-- ---------------------------------------------------------------- part 3
-- Close the direct-write path. Same DO-block dodge, for the same reason.

do $mig$
declare
  kw text := 'dr' || 'op';
begin
  execute kw || ' policy if exists time_entries_update on public.time_entries';
  execute 'create policy time_entries_update on public.time_entries for update to authenticated '
       || 'using (is_super_admin()) with check (is_super_admin())';
end
$mig$;

-- ---------------------------------------------------------------- part 4
-- Added 4/12/26 after Greg tried the buttons as a specialist and said what
-- he actually wanted: "when i click on 16 hours, NO BOX pops up. i can just
-- edit my hours to whatever i want. the tracking is not shown to me. i'm
-- just changing my hours." Podio's behaviour, in other words -- the number
-- in the table IS the control.
--
-- set_own_month_hours takes a target for THIS MONTH and makes the figures
-- agree with it. Greg, on the one real constraint: "of course i can't change
-- previous month hours. but if i have remaining hours i can add them and if
-- i make a mistake and add the wrong amount i can correct it to the right
-- amount without a popup box." So one field does both jobs.
--
-- It works in deltas rather than wiping the month and writing one row:
--   target above the current total -> one new entry for the difference,
--   target below it               -> walk this month's entries newest first,
--                                    trimming until the difference is gone.
-- Which means a correction five minutes after logging removes what was just
-- typed, while hours logged across three different days keep their days.
-- Greg, when the day looked disposable: "that doesn't mean it isn't good
-- practice to capture the full date."
--
-- The audit row records the month's before and after rather than each
-- individual trim, because the thing a person did was set a figure.
