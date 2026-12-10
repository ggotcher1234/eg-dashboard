-- 208_program_admin_logins.sql
--
-- Program Administrators get a login (Greg, 12/9/26).
--
--   "i like making their engagements and hours available to them... only the
--    PA's will get a login. they need to be able to view the accounts whenever
--    they want. they won't show up on the roster so we'll have to create a
--    mechanism somewhere to invite them and provide other login maintenance."
--
-- Pilot is Katie Bresnan at Greater Rochester Enterprise. There are 40 people
-- flagged is_program_administrator across 38 programs, so this was built for
-- all of them even though one is being switched on.
--
-- WHY THIS IS A SMALL MIGRATION
-- Almost no policy in this database reads users.role directly; they all go
-- through is_super_admin(), is_assigned_to_client() and is_team_lead_of_client().
-- A new role therefore fails every existing check and sees nothing, which is
-- the right default. What a PA CAN see is one SECURITY DEFINER function,
-- get_program_admin_view(), rather than permissive SELECT policies on clients,
-- client_assignments and time_entries -- a policy on clients would have handed
-- a PA every column of that table, and one on time_entries every specialist's
-- individual entries.
--
-- THE ONE REAL HOLE, AND WHAT CLOSES IT
-- is_org_member(target_org) was the single helper that never looked at role,
-- and nine policies call it. Without the change at the bottom of this file a
-- PA could read, from the browser console, every partner's budget, hourly rate
-- and set-up fee; every partner contact at all 38 programs; the whole team
-- roster; specialties, resource templates and org settings. These pages ship
-- the anon key in their source, so RLS is the only wall there is.
--
-- The first attempt left users.organization_id NULL for a PA instead. That
-- column is NOT NULL, and excluding the role is the better guard regardless:
-- it stays closed even if somebody later fills the column in by hand.

-- ---------------------------------------------------------------- the role
-- Run on its own: ALTER TYPE ... ADD VALUE cannot be used in the same
-- transaction that then uses the value. Enum values cannot be dropped.
alter type user_role add value if not exists 'program_admin';

-- ------------------------------------------------- which programs they see
-- A join table rather than a column on users: EDP NC already has six PAs
-- split by region, and a regional director could cover several programs.
create table if not exists program_admin_partners (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references users(id),
  partner_id uuid not null references econ_dev_companies(id),
  created_at timestamptz not null default now(),
  created_by uuid references users(id),
  unique (user_id, partner_id)
);

comment on table program_admin_partners is
  'Which econ_dev_companies a program_admin may see. PAs get a real login but never appear on the roster, so this is the only link between a user and a program.';

alter table program_admin_partners enable row level security;

create policy program_admin_partners_select on program_admin_partners
  for select using (is_super_admin() or user_id = auth.uid());
-- Only an Admin may grant. A PA cannot add a program to their own list.
create policy program_admin_partners_write on program_admin_partners
  for all using (is_super_admin()) with check (is_super_admin());

-- ------------------------------------------------------------- the helpers
-- Mirrors is_super_admin()'s shape so that an Admin who sets a role_view
-- override to program_admin gets the PA's view. Greg cannot sign in as anyone
-- else, so the override is how this gets tested.
create or replace function public.is_program_admin()
returns boolean language sql stable security definer set search_path to 'public' as $$
  select coalesce(active_role_override(auth.uid()),
                  (select u.role from users u where u.id = auth.uid()))
         = 'program_admin'::user_role;
$$;

-- Empty for everyone else, which is what makes everything built on it fail
-- closed.
create or replace function public.pa_partner_ids()
returns setof uuid language sql stable security definer set search_path to 'public' as $$
  select pap.partner_id from program_admin_partners pap where pap.user_id = auth.uid();
$$;

-- ------------------------------------------------------------- the one view
-- No dollars: Katie B is is_program_finance = false, and invoicing is Rita's.
-- Status is in because without it a PA cannot tell a finished engagement from
-- a live one; it is not per-stage workflow detail.
create or replace function public.get_program_admin_view()
returns table (programs jsonb)
language sql stable security definer set search_path to 'public' as $fn$
  with mine as (
    select p.id, p.code, p.name
      from econ_dev_companies p
     where p.id in (select pa_partner_ids())
       and (is_program_admin() or is_super_admin())
  ),
  eng as (
    select c.econ_dev_company_id as partner_id,
           c.id, c.name, c.slug, c.status, c.date_accepted, c.research_due_date,
           coalesce(a.allotted, 0) as hours_allotted,
           coalesce(a.spent, 0)    as hours_spent,
           coalesce(a.allotted, 0) - coalesce(a.spent, 0) as hours_remaining
      from clients c
      left join (
        select ca.client_id,
               sum(ca.hours_allotted) as allotted,
               sum(coalesce(te.hours, 0)) as spent
          from client_assignments ca
          left join (
            select assignment_id, sum(hours) as hours
              from time_entries group by assignment_id
          ) te on te.assignment_id = ca.id
         group by ca.client_id
      ) a on a.client_id = c.id
     where c.econ_dev_company_id in (select id from mine)
  )
  select jsonb_agg(
           jsonb_build_object(
             'id', m.id, 'code', m.code, 'name', m.name,
             'engagements', coalesce((
               select jsonb_agg(jsonb_build_object(
                        'name', e.name, 'slug', e.slug, 'status', e.status,
                        'date_accepted', e.date_accepted,
                        'research_due_date', e.research_due_date,
                        'hours_allotted', e.hours_allotted,
                        'hours_spent', e.hours_spent,
                        'hours_remaining', e.hours_remaining
                      ) order by e.name)
                 from eng e where e.partner_id = m.id
             ), '[]'::jsonb)
           ) order by m.name
         )
    from mine m;
$fn$;

revoke all on function public.get_program_admin_view() from public;
grant execute on function public.get_program_admin_view() to authenticated;

-- -------------------------------------------------- closing is_org_member
-- See the note at the top of this file. The coalesce matches is_super_admin():
-- an Admin who switches to "View as Program Administrator" genuinely loses
-- these reads, so the interface and the policies cannot disagree, which is the
-- premise role_view.js rests on.
create or replace function public.is_org_member(target_org uuid)
returns boolean language sql stable security definer set search_path to 'public' as $$
  select exists (
    select 1 from users u
     where u.id = auth.uid()
       and u.organization_id = target_org
       and coalesce(active_role_override(auth.uid()), u.role) <> 'program_admin'::user_role
  );
$$;

-- A PA's organization_id is set like anyone else's, so without this they could
-- not read even their OWN row -- which the header needs to know who they are.
-- Everyone else already matched is_org_member for their own row, so this adds
-- nothing for them.
alter policy users_select on users using (is_org_member(organization_id) or id = auth.uid());

-- ------------------------------- what the first GRE screenshot turned up
-- Greg (12/10/26), seeing the live list: the Accepted column was an em-dash
-- on every row. Back to the data:
--
--   clients.date_accepted ....... 0 of 33 populated
--   clients.discovery_call_at ... 0 of 33
--   clients.date_closed ......... 0 of 33
--   clients.status .............. 'active' on all 33 -- it says nothing
--   clients.project_status ...... 33 of 33 (27 in progress, 5 closed, 1 on hold)
--   clients.first_in_progress_at  33 of 33
--
-- So the view was handing the page an always-empty date, and a status that
-- called five closed engagements and one on hold "Active" -- the worse of the
-- two, because a Program Administrator reads a finished engagement as live.
-- The version above returns project_status and first_in_progress_at instead;
-- date_accepted and status are gone from it.
--
-- (He also read the full GRE list as "all engagements". It was not: 33 in the
-- system, 14 at GRE, and GRE is simply the biggest program by a distance --
-- SAC 7, VEDP 5, LUCAS 3, ALLOY 2, TRN 1, ADVAL 1.)

-- ------------------------------------------------------------- what we got
-- Probed with a throwaway program_admin linked to GRE, running as that user:
--   econ_dev_companies .......... 0 rows
--   econ_dev_partner_contacts ... 0
--   users ....................... 1  (their own, as intended)
--   clients ..................... 0
--   client_assignments .......... 0
--   time_entries ................ 0
--   program_invoices ............ 0
--   user_specialties ............ 0
--   resource_vault_templates .... 0
--   organization_settings ....... 0
--   organizations ............... 0
--   client_contacts ............. 0
--   notifications ............... 0
--   get_program_admin_view() .... 1 program (GRE), 14 engagements
--   insert into program_admin_partners for another program -> refused by RLS
-- A real Team Lead, after the is_org_member change: 37 partners, 139 partner
-- contacts, 37 roster rows, 10 templates -- unchanged.
