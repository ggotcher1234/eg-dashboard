-- 201_no_removing_billed_hours.sql   APPLIED 30/11/26
--
-- Rita, asked whether removing hours from an already-invoiced month should
-- warn or refuse: "I don't want to be able to delete an entry that has
-- already been billed."
--
-- So admin_delete_time_entry (200) refuses it. The page stops offering the
-- button too, but this is the part that holds.
--
-- HOW AN ENTRY IS KNOWN TO BE BILLED, GIVEN THAT NOTHING MARKS IT
-- Nothing does. An invoice is a frozen snapshot whose line_items roll hours
-- up by specialty -- qty, rate, amount -- with no link back to the rows
-- they were summed from. So the test is made of what is there:
--
--   a live (non-voided) invoice
--   whose billing_month is this entry's month
--   whose line_items name this client
--   AND which was raised AFTER the entry was logged.
--
-- That last clause is the one that matters. Without it, hours added to a
-- month invoiced weeks ago would count as billed when they were never on
-- any invoice -- and that is the likeliest double entry of all: somebody
-- catching up on August in November. created_at on both sides settles it
-- exactly, and a correction does not disturb it, because correcting an
-- entry does not change when it was logged.
--
-- The entry stays. "Correct" still works on it, which is the intended way
-- to fix a billed figure: change it, and the correction is on the record
-- next to the original. To remove billed hours outright, void the invoice
-- first -- which the error message says by number.

-- The function body is reproduced in full by 200 plus this guard; see
-- 200_admin_delete_time_entry.sql for the rest of the reasoning. Only the
-- block below is new.
--
--   select string_agg(distinct i.invoice_number, ' and ' order by i.invoice_number)
--     into v_on
--     from program_invoices i
--    where coalesce(i.voided, false) = false
--      and i.billing_month = to_char(v_entry.entry_date, 'YYYY-MM')
--      and i.created_at >= v_entry.created_at
--      and exists (
--        select 1 from jsonb_array_elements(i.line_items) g
--         where (g->>'client_id')::uuid = v_client
--      );
--
--   if v_on is not null then
--     raise exception
--       'These hours are already on invoice %, so they cannot be removed. '
--       'Void that invoice first if they should not have been billed.',
--       v_on;
--   end if;

create or replace function public.admin_delete_time_entry(p_entry_id uuid)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_entry   time_entries;
  v_client  uuid;
  v_on      text;
begin
  if not is_super_admin() then
    raise exception 'Only an Admin can remove a logged time entry.';
  end if;

  select * into v_entry from time_entries where id = p_entry_id;
  if not found then
    raise exception 'That time entry no longer exists.';
  end if;

  select c.client_id into v_client
    from client_assignments c
   where c.id = v_entry.assignment_id;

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
    raise exception
      'These hours are already on invoice %, so they cannot be removed. Void that invoice first if they should not have been billed.',
      v_on;
  end if;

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

  return jsonb_build_object(
    'assignment_id', v_entry.assignment_id,
    'client_id',     v_client,
    'entry_date',    v_entry.entry_date,
    'hours',         v_entry.hours
  );
end
$fn$;
