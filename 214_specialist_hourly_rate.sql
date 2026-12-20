-- 214_specialist_hourly_rate.sql
--
-- Greg (12/20/26): "all EG TLs and Specialists are paid $95/hour."
--
-- One figure for the whole organisation, not a rate per person. That is the
-- fact that makes the Mine view on index.html shippable to the team later
-- without a new per-user field for somebody to keep current -- so it is
-- stored once, here, rather than hardcoded in the page.
--
-- WHAT THIS IS NOT
-- econ_dev_companies.billing_hourly_rate is what a PROGRAM is charged --
-- $119 for GRE, $115 for everyone else. Different number, different
-- direction, and it never appears on the Mine view. This one is what NCEG
-- pays the person who logged the hour, and it is the only money figure that
-- view shows.
--
-- WHY A COLUMN RATHER THAN A CONSTANT
-- A rate changes. On organizations it changes with one UPDATE; in the page
-- it would change with an edit, a commit, a push and a deploy. Nothing but
-- the Mine view reads it today.
--
-- READABILITY
-- organizations already carries "organizations_select USING is_org_member(id)",
-- so every signed-in member can read this, which is what the view needs, and
-- organizations_write is super-admin only, so no one else can change it.
--
-- Safe to re-run.

alter table organizations
  add column if not exists specialist_hourly_rate numeric not null default 95;

comment on column organizations.specialist_hourly_rate is
  'What NCEG pays a Team Lead or Specialist per logged hour -- one rate for
   everyone (Greg, 12/20/26). Read by the Mine view on index.html to show a
   person what a month of their own hours is worth. NOT the same as
   econ_dev_companies.billing_hourly_rate, which is what a Program is
   charged.';

-- ---------------------------------------------------------------
-- Verify. Expect one row at 95, beside the Program rates it must not be
-- confused with.
-- ---------------------------------------------------------------
select name, seat_cap, specialist_hourly_rate from organizations;

select code, billing_hourly_rate as program_is_charged
from econ_dev_companies
where not archived
order by billing_hourly_rate desc nulls last
limit 3;
