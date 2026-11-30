-- 200_admin_delete_time_entry.sql   APPLIED 26/11/26
--
-- Rita (26/11/26), by email to Greg: "I need a way to delete an hour spent
-- entry. I can change it but I can't delete one that has been entered
-- twice."
--
-- She could not, and it was not only a missing button: time_entries has RLS
-- on with policies for SELECT, INSERT and UPDATE and NONE for DELETE, so
-- every delete was refused -- and refused the quiet way, since PostgREST
-- answers a policy-refused DELETE with 204 and an empty body. Correcting an
-- entry works because admin_correct_time_entry (166) exists; removing one
-- had no equivalent.
--
-- This is that equivalent, built the same way and for the same reason: a
-- SECURITY DEFINER function rather than a DELETE policy, so the only route
-- to removing a logged hour is a gate that checks who is asking and writes
-- down what went. A policy would also let a hand-built request delete rows
-- leaving nothing behind.
--
-- The audit row is written BEFORE the delete, because afterwards there is
-- nothing left to read it from. It is the only surviving record that the
-- hours were ever logged, which is what makes this safe to offer at all.
--
-- ON INVOICES. An issued invoice is a frozen snapshot -- program_invoices
-- carries its own line_items and total_due -- so removing an entry never
-- changes paperwork that has already gone out. What it CAN do is leave the
-- dashboard's hours disagreeing with an invoice raised from them. This
-- version warned about that and allowed it. Rita (30/11/26), asked which
-- she wanted: "I don't want to be able to delete an entry that has already
-- been billed." 201 makes it refuse instead -- read that file next.

create or replace function public.admin_delete_time_entry(p_entry_id uuid)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_entry  time_entries;
  v_client uuid;
begin
  if not is_super_admin() then
    raise exception 'Only an Admin can remove a logged time entry.';
  end if;

  select * into v_entry from time_entries where id = p_entry_id;
  if not found then
    -- Two Admins on the same overlay, or a double-click. Not a crisis, but
    -- the caller has to know nothing happened.
    raise exception 'That time entry no longer exists.';
  end if;

  select c.client_id into v_client
    from client_assignments c
   where c.id = v_entry.assignment_id;

  insert into audit_log (client_id, user_id, action, field, old_value, new_value)
  values (
    v_client,
    auth.uid(),
    'time_entry_removed',
    'entry_date + hours',
    v_entry.entry_date || ' / ' || v_entry.hours || ' hrs'
      || coalesce(' -- ' || nullif(trim(v_entry.note), ''), ''),
    null
  );

  delete from time_entries where id = p_entry_id;

  -- The page reloads the pane and the Used column from these.
  return jsonb_build_object(
    'assignment_id', v_entry.assignment_id,
    'client_id',     v_client,
    'entry_date',    v_entry.entry_date,
    'hours',         v_entry.hours
  );
end
$fn$;
