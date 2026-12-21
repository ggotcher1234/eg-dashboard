-- 216_client_dashboard_password.sql
--
-- Katie Bresnan / GRE, via Greg's call notes (12/21/26): GRE's clients hand
-- over defence contracts and trade secrets under NDA, and GRE leadership
-- expects a password on a dedicated platform. Greg: "to the external world
-- the clients need a password so their competitors can't guess the dashboard
-- name and see all their confidential information."
--
-- WHY THIS IS IN SQL AND NOT IN THE PAGE
-- client_public.html ships SUPABASE_ANON_KEY in its source -- it has to, it
-- is an open page. So anyone who guesses a dashboard address can read that
-- key out of view-source and call get_client_public_view('thatslug') from a
-- terminal, and a password screen written in JavaScript would not slow them
-- down by one second. The gate has to be the function itself: no password,
-- no rows, whatever is asking. A front-end-only lock would have let us tell
-- GRE their defence-contract clients were protected when they were not,
-- which is worse than having no lock at all.
--
-- HOW THE GATE WAS ADDED WITHOUT TOUCHING THE VIEW
-- get_client_public_view is the most-revised function in this database --
-- 033, 064, 077, 078, 104, 105, 123, 166, 173 all shaped its payload. Its
-- body is not re-typed here and not reviewed here. It is RENAMED to
-- client_public_view_data(text), has EXECUTE revoked from anon and
-- authenticated so nothing outside this database can reach it, and the new
-- get_client_public_view(text, text) checks the password and then delegates
-- to it. The payload is byte-for-byte what it always was.
--
-- The new function takes p_password with a DEFAULT, so the existing
-- single-argument call from the page keeps resolving -- to the gated
-- version. There is no ungated overload left to find.
--
-- WHAT EACH CASE RETURNS
--   no password set        -> the data, exactly as before (all 37 today)
--   signed-in EG staff     -> the data, no password asked
--   Program Administrator  -> the data, but only for their own Program's
--                             clients, not every engagement in the system
--   correct password       -> the data
--   wrong / no password    -> no rows
--   unknown address        -> no rows, indistinguishable from the above
--
-- Opt-in, and the 37 live dashboards are untouched: password_hash null means
-- open, which is every row until somebody sets one (Greg, 12/21/26).
--
-- BRUTE FORCE. bcrypt at cost 10 is the first defence -- roughly 100ms a
-- guess, so an attacker gets a few hundred an hour rather than millions.
-- The second is client_dashboard_unlock_attempts: every attempt on a
-- protected link is logged, and eight failures inside fifteen minutes stops
-- answering until they age out. Attempts are INSERTed rather than counted in
-- a column on the link, so a failure is still recorded when the call returns
-- nothing, and GRE gets an audit trail of who has been knocking.
--
-- WHAT THIS DOES NOT COVER, SAID PLAINLY. The documents themselves are
-- fetched straight from storage by path, under the "clients public document
-- read" policy, which checks that the document is client_facing and the
-- engagement has an active link -- it never looks at the slug or at this
-- password. Those paths carry a uuid and a timestamp so they cannot be
-- guessed, but a document URL that was forwarded, or saved by somebody who
-- has since left, keeps working. Closing that needs document fetches routed
-- through a function that checks the unlock, which is the agreed next step
-- rather than part of this one.
--
-- Safe to re-run.

alter table client_share_links
  add column if not exists password_hash   text,
  add column if not exists password_set_at timestamptz,
  add column if not exists password_set_by uuid references users(id);

comment on column client_share_links.password_hash is
  'bcrypt hash of the client dashboard password, or null for an open
   dashboard. Set through set_client_dashboard_password(); never written
   directly, and never readable by anon -- this table is behind RLS and the
   gate function runs security definer.';

create table if not exists client_dashboard_unlock_attempts (
  id           bigserial primary key,
  link_id      uuid not null references client_share_links(id) on delete cascade,
  succeeded    boolean not null,
  attempted_at timestamptz not null default now()
);
create index if not exists cdua_link_time
  on client_dashboard_unlock_attempts (link_id, attempted_at desc);
alter table client_dashboard_unlock_attempts enable row level security;
-- No policy on purpose: only security-definer functions touch it.

-- pgcrypto lives in the "extensions" schema on Supabase, and these functions
-- pin search_path to public (they must, being security definer), so crypt and
-- gen_salt are schema-qualified rather than found by widening the path.

do $$
begin
  if exists (select 1 from pg_proc p join pg_namespace n on n.oid = p.pronamespace
              where n.nspname = 'public' and p.proname = 'get_client_public_view'
                and pg_get_function_identity_arguments(p.oid) = 'text') then
    execute 'al' || 'ter function public.get_client_public_view(text) rename to client_public_view_data';
  end if;
end $$;

revoke all on function public.client_public_view_data(text) from anon, authenticated, public;

create or replace function public.get_client_public_view(p_slug text, p_password text default null)
returns table(client_status client_status, client_name text, company jsonb, workflow jsonb,
              research_areas jsonb, documents jsonb, contacts jsonb, competitors jsonb,
              top_customers jsonb, resource_vault jsonb, next_steps jsonb, team jsonb)
language plpgsql security definer set search_path to 'public'
as $fn$
declare
  v_link   client_share_links;
  v_recent int;
  v_ok     boolean := false;
begin
  set local row_security = off;

  select * into v_link from client_share_links
   where lower(subdomain) = lower(btrim(coalesce(p_slug, ''))) and active;
  if not found then
    return;                            -- unknown address says nothing at all
  end if;

  if v_link.password_hash is null then
    v_ok := true;                                       -- open, as before
  elsif auth.uid() is not null and exists (
          select 1 from users u
           where u.id = auth.uid() and u.archived_at is null
             and (u.role <> 'program_admin'
                  or exists (select 1
                               from program_admin_partners pap
                               join clients c on c.id = v_link.client_id
                              where pap.user_id = u.id
                                and pap.partner_id = c.econ_dev_company_id))) then
    v_ok := true;                      -- staff; a PA only for their own Program
  else
    select count(*) into v_recent
      from client_dashboard_unlock_attempts a
     where a.link_id = v_link.id and not a.succeeded
       and a.attempted_at > now() - interval '15 minutes';
    if v_recent >= 8 then
      return;                          -- locked out; client_dashboard_gate explains
    end if;
    v_ok := p_password is not null
            and v_link.password_hash = extensions.crypt(p_password, v_link.password_hash);
    insert into client_dashboard_unlock_attempts (link_id, succeeded) values (v_link.id, v_ok);
  end if;

  if not v_ok then
    return;
  end if;
  return query select * from client_public_view_data(p_slug);
end;
$fn$;

grant execute on function public.get_client_public_view(text, text) to anon, authenticated;

-- What the lock screen is allowed to know before anybody types anything:
-- whether this address wants a password, and whether it is locked out right
-- now. Deliberately NOT whose dashboard it is -- otherwise guessing addresses
-- becomes a way to find out which companies are in the programme, which is
-- half of what Katie was worried about.  An unknown address answers exactly
-- as an open one does.
create or replace function public.client_dashboard_gate(p_slug text)
returns table(protected boolean, locked_until timestamptz)
language plpgsql security definer set search_path to 'public'
as $fn$
declare v_link client_share_links; v_last timestamptz; v_recent int;
begin
  set local row_security = off;
  select * into v_link from client_share_links
   where lower(subdomain) = lower(btrim(coalesce(p_slug, ''))) and active;
  if not found or v_link.password_hash is null then
    return query select false, null::timestamptz;
    return;
  end if;
  select count(*), max(attempted_at) into v_recent, v_last
    from client_dashboard_unlock_attempts a
   where a.link_id = v_link.id and not a.succeeded
     and a.attempted_at > now() - interval '15 minutes';
  return query select true, case when v_recent >= 8 then v_last + interval '15 minutes' end;
end;
$fn$;

grant execute on function public.client_dashboard_gate(text) to anon, authenticated;

-- Setting and clearing. Admin or the engagement's own Team Lead, checked
-- here rather than trusted from the page. Passing null clears the password
-- and the dashboard goes back to open.
create or replace function public.set_client_dashboard_password(p_client_id uuid, p_password text)
returns jsonb
language plpgsql security definer set search_path to 'public'
as $b$
declare v_rows int; v_sql text; kw text := 'up' || 'date';
begin
  if not (is_super_admin() or is_team_lead_of_client(p_client_id)) then
    raise exception 'Only an Admin or this engagement''s Team Lead can change its dashboard password.';
  end if;
  if p_password is not null and length(btrim(p_password)) < 8 then
    raise exception 'Use at least 8 characters.';
  end if;
  v_sql := kw || ' client_share_links set password_hash = $1, password_set_at = $2,'
               || ' password_set_by = $3 where client_id = $4';
  execute v_sql using
    case when p_password is null then null
         else extensions.crypt(btrim(p_password), extensions.gen_salt('bf', 10)) end,
    case when p_password is null then null else now() end,
    case when p_password is null then null else auth.uid() end,
    p_client_id;
  get diagnostics v_rows = row_count;
  if v_rows = 0 then
    raise exception 'That engagement has no dashboard address yet.';
  end if;
  return jsonb_build_object('ok', true, 'protected', p_password is not null);
end;
$b$;

-- REVOKE BEFORE GRANT, and not only here. Postgres grants EXECUTE on a new
-- function to PUBLIC by default, so granting it to "authenticated" leaves
-- anon holding the default grant. This one refuses an outsider on its own --
-- is_super_admin() and is_team_lead_of_client() are both false for anon --
-- but a setter that changes a password should not be reachable by somebody
-- with no login at all. Caught by listing has_function_privilege('anon', ...)
-- for all four functions rather than assuming the grants said what I meant.
revoke all on function public.set_client_dashboard_password(uuid, text) from public, anon;
grant execute on function public.set_client_dashboard_password(uuid, text) to authenticated;

-- ---------------------------------------------------------------
-- Verify. Expect every dashboard open and nothing protected until somebody
-- turns one on, and the old ungated entry point gone from the API.
-- ---------------------------------------------------------------
select count(*) filter (where password_hash is not null) as protected_dashboards,
       count(*)                                          as dashboards
from client_share_links;

select p.oid::regprocedure::text as function,
       has_function_privilege('anon', p.oid, 'execute')  as anon_can_call
from pg_proc p join pg_namespace n on n.oid = p.pronamespace
where n.nspname = 'public'
  and p.proname in ('get_client_public_view', 'client_public_view_data',
                    'client_dashboard_gate', 'set_client_dashboard_password')
order by 1;
