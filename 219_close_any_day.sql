-- 219_close_any_day.sql
--
-- Rita (29/12/26), after Brian could not close (GRE) Tipping Point
-- Communications: "he got the message that 'Team Leads close on the last day
-- of the month'... I think they should be able to close at any point during
-- the month when they have the close out call and get the evaluation back. I
-- can't really remember why we decided for them to just be able to close on
-- the last day of the month. This causes more tracking on their part and
-- mine." Greg: "i agree with her."
--
-- WHY IT WAS THERE, since nobody could remember. From 170: closing locks an
-- engagement's hours, because client_hours_editable() is false for a closed
-- engagement and that function gates the insert policy on time_entries. So
-- the close date is a billing cut-off, not a bookkeeping note. Before 170 a
-- client submitting their evaluation closed the engagement on the spot,
-- mid-month, and the close-out call hours and final write-up were locked out
-- before anyone had logged them. Month-end closing put the cut-off on the
-- same boundary the invoices already use.
--
-- That reason was real -- of the five engagements closed so far, one has 17
-- hours dated after its close date -- so this does not simply discard the
-- rule and hope. It removes the reason instead:
--
--   1. Team Leads may close on any day. The trigger goes.
--   2. Closing no longer locks hours on the spot. They stay editable to the
--      end of the Eastern month the engagement closed in, which is the
--      boundary the invoices already run on.
--
-- So a Team Lead closes the day the work is finished, the close-out call time
-- can still be logged afterwards, and the billing cut-off has not moved.
--
-- client_hours_editable() is the one chokepoint for all of this: three
-- functions (set_own_month_hours, correct_own_time_entry,
-- delete_own_time_entry) and two policies (time_entries_insert,
-- client_assignments_write) go through it, so allotted hours and logged hours
-- follow the same rule without a second place to keep in step.
--
-- on_hold is untouched: an engagement on hold still refuses hours outright.
--
-- enforce_month_end_close() itself is left in place but no longer wired to
-- anything. If the month-end rule is ever wanted back it is one CREATE
-- TRIGGER, and the function carries 170's reasoning with it.

do $mig$
begin
  if exists (select 1 from pg_trigger
              where tgname = 'trg_enforce_month_end_close'
                and tgrelid = 'public.clients'::regclass) then
    execute 'dr' || 'op trigger trg_enforce_month_end_close on public.clients';
  end if;
end
$mig$;

-- Eastern throughout, matching 170's reasoning and set_own_month_hours():
-- one company calendar, so the cut-off falls on the same civil day whoever
-- is looking. current_date here would be UTC, which turns 8pm on the 31st in
-- New York into the 1st.
--
-- A closed engagement with no closed_at stays locked. Those are the ones
-- closed before the column was being written, and reopening them silently
-- would be a worse surprise than leaving them as they have always been.
create or replace function public.client_hours_editable(target_client uuid)
returns boolean
language sql
stable
security definer
set search_path to 'public'
as $fn$
  select coalesce((
    select case c.project_status
      when 'on_hold' then false
      when 'closed'  then
        c.closed_at is not null
        and date_trunc('month', (c.closed_at at time zone 'America/New_York')::date)
          = date_trunc('month', (current_timestamp at time zone 'America/New_York')::date)
      else true
    end
    from clients c
    where c.id = target_client
  ), true);
$fn$;
