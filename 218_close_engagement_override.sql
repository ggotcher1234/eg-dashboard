-- 218_close_engagement_override.sql
--
-- Rita (28/12/26), on (SAC) JLR Environmental: "How do we close an engagement
-- that was in progress and got closed before all the information was
-- transferred to Dashboard... Can we force a close without all items being
-- checked?"
--
-- Until now, no. The Close button on close_engagement.html stays disabled
-- until all eight automatic items tick, and there was no way past it from
-- inside the app. The database never checked the list -- enforce_month_end_close
-- only polices WHO closes and WHEN -- so the only answer was somebody editing
-- rows by hand, which leaves no record of why an engagement closed unfinished.
--
-- This is that door, with a lock on it and a logbook beside it.
--
--   * Admins only. is_super_admin() follows an active role_view override, so
--     an Admin who is looking at the app as a Team Lead is refused here too.
--   * A reason is required, not optional. Ten characters is a low bar, but it
--     is enough to stop an empty string, and the reason is what someone reads
--     in a year when they wonder why JLR has no Research Review.
--   * The unmet items are recorded alongside it, as the page saw them.
--
-- It takes the same two steps the ordinary close takes, in the same order,
-- but in one transaction. close_engagement.html does them as two separate
-- calls and has a banner for the case where the first succeeds and the second
-- does not ("The dashboard was frozen but the engagement did not move to
-- Closed"). That half-closed state cannot happen here.

create or replace function public.close_engagement_override(
  p_client_id uuid,
  p_reason    text,
  p_unmet     text default null
)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_status text;
  v_reason text := btrim(coalesce(p_reason, ''));
  v_now    timestamptz := now();
begin
  if not is_super_admin() then
    raise exception 'Only an Admin can close an engagement that still has items outstanding.';
  end if;

  if length(v_reason) < 10 then
    raise exception 'Give a short reason for closing with items outstanding - it is kept with the engagement.';
  end if;

  select project_status into v_status from clients where id = p_client_id;
  if not found then
    raise exception 'That engagement no longer exists.';
  end if;
  if v_status = 'closed' then
    raise exception 'That engagement is already closed.';
  end if;

  -- The snapshot the client's dashboard serves from. Doing the status change
  -- without this is the bug that used to leave a closed engagement showing
  -- the CEO whatever the team edited afterwards.
  perform finalize_client(p_client_id);

  update clients
     set project_status = 'closed',
         closed_at      = v_now,
         closed_by      = auth.uid()
   where id = p_client_id;

  insert into audit_log (client_id, user_id, action, field, old_value, new_value)
  values (p_client_id, auth.uid(), 'engagement_closed_override',
          'unfinished items',
          coalesce(nullif(btrim(coalesce(p_unmet, '')), ''), 'not recorded'),
          v_reason);

  return jsonb_build_object('closed_at', v_now, 'reason', v_reason);
end
$fn$;

-- Postgres grants EXECUTE to PUBLIC by default, so the revoke comes first or
-- anon keeps the default grant. The function guards itself with
-- is_super_admin() regardless; this just keeps anon from reaching it at all.
revoke all on function public.close_engagement_override(uuid, text, text) from public, anon;
grant execute on function public.close_engagement_override(uuid, text, text) to authenticated;
