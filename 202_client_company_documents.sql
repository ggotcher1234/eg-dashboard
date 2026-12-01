-- 202_client_company_documents.sql   APPLIED 1/12/26
--
-- Greg, looking at CargoSense's Company Info: "Cargo Sense has provided us
-- with several files about their business including this document, case
-- studies and more. let's change this section, i don't need to name each
-- document, just be able to upload and add upload for additional
-- documents."
--
-- The "Other" slot could not do that. It was one named list -- type what it
-- is, then attach one file -- which is two problems at once: a client who
-- sends four documents has nowhere to put three of them, and naming each
-- one is work nobody wants to do.
--
-- WHY A TABLE OF ITS OWN
-- Not client_content, because the whole point is that the number of them is
-- not fixed, and a column pair per document is how the Other slot got stuck
-- in the first place.
--
-- Not the documents table either, though it has the right shape. That table
-- already carries research files, application files and the client-facing
-- deliverables the CEO's dashboard publishes -- and the dashboard's own
-- query is "visibility = 'client_facing' and research_area is null", which
-- is exactly the shape a general company document would take. Material a
-- client sends us in confidence should not be one mistaken flag away from
-- their public dashboard.
--
-- MIGRATED, NOT MOVED
-- The four engagements using the Other slot (CargoSense, Formation
-- Environmental, Happy Earth Tea, UMIT Technologies) had their file copied
-- across, carrying other_list_label into display_name where one was typed.
-- The other_list_* columns are left exactly as they are. Nothing reads them
-- now, so backing this out is a revert of one commit and no data loss.

create table if not exists public.client_company_documents (
  id uuid primary key default gen_random_uuid(),
  client_id uuid not null references public.clients(id) on delete cascade,
  -- The name as the client sent it. display_name overrides it when somebody
  -- wants to call it something else; neither is required.
  file_name text,
  display_name text,
  storage_path text,
  url text,
  sort_order integer not null default 1,
  uploaded_by uuid references public.users(id),
  uploaded_at timestamptz not null default now(),
  -- A row is a file or a link. A row that is neither is a row that cannot
  -- be opened.
  constraint ccd_has_target check (storage_path is not null or url is not null)
);

create index if not exists client_company_documents_client_idx
  on public.client_company_documents (client_id, sort_order, uploaded_at);

alter table public.client_company_documents enable row level security;

-- Same reach as the documents table: an Admin, or anyone on the engagement.
create policy client_company_documents_select on public.client_company_documents
  for select using (is_super_admin() or is_assigned_to_client(client_id));

create policy client_company_documents_write on public.client_company_documents
  for all
  using      (is_super_admin() or is_assigned_to_client(client_id))
  with check (is_super_admin() or is_assigned_to_client(client_id));

-- The four existing Other-slot files. Re-runnable: the not exists clause
-- means a second run adds nothing.
insert into public.client_company_documents
  (client_id, file_name, display_name, storage_path, url, sort_order, uploaded_at)
select cc.client_id,
       nullif(regexp_replace(regexp_replace(coalesce(cc.other_list_storage_path,''), '^.*/', ''), '^\d{10,}-', ''), ''),
       nullif(trim(cc.other_list_label), ''),
       cc.other_list_storage_path,
       cc.other_list_url,
       1,
       now()
from public.client_content cc
where (cc.other_list_storage_path is not null or cc.other_list_url is not null)
  and not exists (
    select 1 from public.client_company_documents d
     where d.client_id = cc.client_id
       and d.storage_path is not distinct from cc.other_list_storage_path
       and d.url is not distinct from cc.other_list_url
  );
