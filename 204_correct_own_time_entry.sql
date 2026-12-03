-- 204_correct_own_time_entry.sql
--
-- Greg (3/12/26): "let's start with just giving the specialists and team
-- leads the ability to change on the same day as their entry only. that way
-- if they have a typo or a mis calculation, they can fix it."
--
-- WHY THIS AND NOT THE WIDER THING
-- Two proposals were on the table and both were set aside. Chris asked for
-- editing until the end of the month; the six corrections actually on record
-- say that window is nearly shut by the time anyone reaches it -- people log
-- on the 30th, and Stephanie Kempton logged a 30 November entry on 1
-- December, so month-end would have locked her out before she started. Rita
-- asked for the opposite, that nothing change at all, because pay statements
-- go out on the 1st and she did not want hours still moving underneath them.
--
-- Same-day answers both. Five of those six corrections happened within a day
-- of the entry being logged, four of them within ninety minutes: these are
-- typos caught immediately, not people revisiting old work. And a window
-- that closes the same evening cannot still be open when Rita bills.
--
-- WHY A SEPARATE FUNCTION
-- admin_correct_time_entry (166) takes a date and will set any date. This one
-- must not: a specialist may fix the figure they just typed, nothing else.
-- Widening the Admin function to do both jobs would have meant one gate
-- deciding two different sets of powers, which is how an Admin-only path
-- quietly stops being Admin-only.
--
-- WHAT IT DELIBERATELY DOES NOT DO
-- No deleting -- Greg asked for "change", and a duplicate entry still goes to
-- Rita. No date changes. Zero hours are refused rather than treated as a
-- delete by stealth.
--
-- THE RECORD IS KEPT EITHER WAY
-- Same original_hours / corrected_at / corrected_by the Admin path writes, so
-- the entry still shows what it was before, and its own audit action
-- (time_entry_self_corrected) so the two kinds of change can be told apart
-- months later.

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

  -- Your own, and only your own. An Admin correcting somebody else's entry
  -- goes through admin_correct_time_entry, which records who did it.
  if v_entry.consultant_id is distinct from auth.uid() then
    raise exception 'You can only change your own hours.';
  end if;

  -- The day it was LOGGED, not the day it is dated. Those are the same thing
  -- today, because the form stamps today -- but once hours can be dated when
  -- they are entered, an entry dated 30 November and typed on 1 December is
  -- exactly the typo this is for, and an entry_date test would refuse it.
  if (v_entry.created_at at time zone 'America/New_York')::date
     <> (current_timestamp at time zone 'America/New_York')::date then
    raise exception 'Hours can only be changed on the day they were logged. Ask an Admin to correct this one.';
  end if;

  select c.client_id into v_client
    from client_assignments c
   where c.id = v_entry.assignment_id;

  if not client_hours_editable(v_client) then
    raise exception 'This engagement is closed or on hold, so its hours can no longer be changed.';
  end if;

  if p_hours is null or p_hours <= 0 then
    raise exception 'Hours must be more than zero. Ask an Admin if the entry should be taken off.';
  end if;

  -- The same billed test admin_delete_time_entry uses, including the clause
  -- that matters: the invoice must have been raised AFTER the entry was
  -- logged, or those hours were never on it. On a same-day window this will
  -- almost never fire; it is here so the one rule lives in one shape.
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

  -- Opening the box and pressing Save on the same figure is not a correction
  -- and should not stamp one on the row.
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
