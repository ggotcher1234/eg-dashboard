-- 215_roster_signins_programs.sql
--
-- Depends on 199_roster_signins_public.sql.
--
-- Greg (12/21/26): "we created this page to address the sign in tracking
-- question for the EG Roster members. could we have a similar page for the
-- PAs or maybe tag them on to the end of this page."
--
-- Tagged on, and mostly already were. get_roster_signins_public() has never
-- filtered on role -- it returns every non-archived user joined to
-- auth.users -- so a Program Administrator appears on that page the moment
-- their login exists, with the same Invited / Active / last-sign-in state
-- as everyone else. Nothing needed building to make that happen.
--
-- What was missing is WHICH Program. A roster member's row is complete with
-- a name and a role, because they work across engagements. A PA's is not:
-- "Katie Bresnan, Program Administrator" leaves out the one fact that makes
-- the row answer the question Greg is actually asking, which is whether
-- GRE's administrator has got in yet. So the function now returns the
-- Program code alongside, read from program_admin_partners -- the same
-- table econ_dev_partners_admin.html uses to decide who holds a Program.
--
-- Null for everybody else, because a Team Lead does not belong to one
-- Program and the column would be a lie if it tried. Comma-separated on the
-- off chance somebody ends up holding two.
--
-- STILL NO EMAIL ADDRESSES. 199 left them out on purpose -- the page is open
-- to anyone with the link, and thirty staff addresses on an open page is a
-- mailing list for whoever finds it. A Program code is not a contact detail
-- and does not change that reasoning.
--
-- The return signature changes, so the old function has to go first;
-- Postgres will not replace a function with one that returns a different
-- table. Dropped and recreated in one statement each, inside a transaction,
-- so the page is never pointing at nothing.
--
-- Safe to re-run.

do $$
begin
  execute 'drop function if exists public.get_roster_signins_public()';
end $$;

create or replace function public.get_roster_signins_public()
returns table(
  full_name       text,
  role            text,
  program         text,
  invited_at      timestamp with time zone,
  last_sign_in_at timestamp with time zone
)
language plpgsql
security definer
set search_path to 'public'
as $function$
begin
  set local row_security = off;
  return query
    select u.full_name,
           u.role::text,
           (select string_agg(distinct e.code, ', ' order by e.code)
              from program_admin_partners pap
              join econ_dev_companies e on e.id = pap.partner_id
             where pap.user_id = u.id),
           au.recovery_sent_at,
           au.last_sign_in_at
      from users u
      join auth.users au on au.id = u.id
     where u.archived_at is null
     order by au.last_sign_in_at desc nulls last, u.full_name;
end;
$function$;

grant execute on function public.get_roster_signins_public() to anon, authenticated;

-- ---------------------------------------------------------------
-- Verify. Expect every roster member as before, with program filled in only
-- for Program Administrators. Today that is nobody -- no PA login has been
-- created yet -- so the column should come back entirely null until Katie
-- Bresnan at GRE is given access.
-- ---------------------------------------------------------------
select role, count(*) as people, count(program) as with_a_program
from get_roster_signins_public()
group by role
order by role;
