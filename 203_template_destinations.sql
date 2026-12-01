-- 203_template_destinations.sql   APPLIED 1/12/26 (function change included)
--
-- Greg, asked whether an assistant already knows the EG method: he sent the
-- five papers the team works from -- Commodity Traps, Core Strategy,
-- Intercept Marketing, Signals of Change, Traditional v. EG Marketing --
-- and said: "these are the basic documents we use but they are too much
-- information for most CEO's so they are not all in the vault but they
-- should be considered for each engagement project kit."
--
-- So a template now has a destination, and it can have both. The Resource
-- Vault is what a CEO sees on their dashboard. The Project Kit is the zip a
-- specialist drops into an AI project. Most documents are one or the other;
-- Intercept Marketing and Signals of Change are already in the vault and
-- are also method papers, so they are both.
--
-- One list, two audiences, maintained in one place: when Chris revises a
-- paper on the Resource Templates page, every kit built after it carries
-- the new version with no code change and no second copy to keep in step.
--
-- THE PART THAT MATTERS. accept_client_application seeds a new engagement's
-- vault from this table. Left alone it would have put the internal method
-- papers in front of every new CEO -- exactly what Greg is avoiding. It now
-- filters on in_client_vault. That clause is the whole reason this migration
-- is not just two columns.
--
-- Unticking Vault does NOT remove a document from engagements that already
-- have it: those are rows in client_resource_vault_items, and an
-- engagement's vault belongs to its Team Lead. This only decides what a new
-- engagement starts with.

alter table public.resource_vault_templates
  add column if not exists in_client_vault boolean not null default true,
  add column if not exists in_project_kit  boolean not null default false;

-- The seven that existed are all CEO-facing; two are method papers as well.
update public.resource_vault_templates set in_client_vault = true;
update public.resource_vault_templates set in_project_kit = true
 where title in ('Intercept Marketing', 'Signals of Change');

-- accept_client_application was patched in place rather than rewritten
-- here: it is a long function and only its seeding clause changed. The
-- clause now reads:
--
--   from resource_vault_templates rvt
--   where rvt.organization_id = v_app.organization_id
--     and rvt.in_client_vault
--   order by rvt.sort_order;
--
-- Applied with a DO block that pulled pg_get_functiondef, replaced that
-- clause and re-executed it, raising if the clause was not found so a
-- silent no-op was impossible.
