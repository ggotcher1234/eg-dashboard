-- 213_application_years_roll.sql
--
-- Chris (12/17/26): "every year we have to update the application so that we
-- ask for the previous four years employment and revenue. Is there a way to
-- have the software do that automatically? First of the year."
-- And, on the count: "Make it three years. Four was the original but that was
-- more useful in the Covid year than it is now."
--
-- It was manual because the year was part of the schema: fte_2022..fte_2025
-- and revenue_2022..revenue_2025, eight columns named after the years they
-- held. Rolling them meant adding columns and editing five places every
-- January.
--
-- The quiet part: client_applications.html read fte_2025 and revenue_2025 BY
-- NAME for two of Rita's five vetting criteria -- the 10+ headcount check and
-- the $1-50M revenue check. Relabel the form in January without touching
-- those and both criteria report nothing on every new application, with
-- nothing on screen to say why. That, not the yearly edit, was the reason to
-- fix this properly.
--
-- So the year becomes data. One row per year per application; the form works
-- out which years to ask for from the date (the three completed years before
-- the current one) and the review screen reads back whatever a given
-- application carries. An application submitted in 2025 keeps showing its own
-- years instead of being reinterpreted through this year's labels, which the
-- old columns could not express at all.
--
-- fte_2022 and revenue_2022 were never populated on any of the 37
-- applications -- built for four years, used for three, which is the shape
-- Chris has now confirmed.
--
-- Applied 12/17/26: 103 rows across 35 applications, verified against the
-- source columns with zero mismatches. Safe to re-run.
--
-- The old columns are deliberately LEFT IN PLACE and still populated for the
-- existing rows. Nothing reads them any more. Drop them once a few
-- applications have come through the new path and the figures look right on
-- the review screen -- there is no hurry, and they are the only way back.

create table if not exists application_financials (
  application_id uuid not null references client_applications(id) on delete cascade,
  year           integer not null,
  fte            integer,
  revenue        numeric,
  primary key (application_id, year)
);

alter table application_financials enable row level security;

-- Visibility follows the application. The subquery runs under the caller, so
-- client_applications' own policies decide -- one rule to maintain, not two
-- that can drift apart.
drop policy if exists application_financials_select on application_financials;
create policy application_financials_select on application_financials
  for select using (exists (select 1 from client_applications a where a.id = application_id));

drop policy if exists application_financials_write on application_financials;
create policy application_financials_write on application_financials
  for all
  using      (exists (select 1 from client_applications a where a.id = application_id))
  with check (exists (select 1 from client_applications a where a.id = application_id));

insert into application_financials (application_id, year, fte, revenue)
select a.id, y.year, y.fte, y.revenue
  from client_applications a
  cross join lateral (values
    (2023, a.fte_2023, a.revenue_2023),
    (2024, a.fte_2024, a.revenue_2024),
    (2025, a.fte_2025, a.revenue_2025)
  ) as y(year, fte, revenue)
 where y.fte is not null or y.revenue is not null
on conflict (application_id, year) do nothing;

notify pgrst, 'reload schema';
