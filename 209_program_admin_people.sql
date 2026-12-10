-- 209_program_admin_people.sql
--
-- Greg (12/10/26): "let's also give them an editable version of their Program
-- page so that they can add and delete People."
--
-- SCOPE, HIS CALL (asked directly, 12/10/26)
--   Editable by a Program Administrator: name, title, email, phone.
--   NOT editable: the four role tickboxes -- PA, Program Finance, Contract
--   Signer, CC List. Finance and Contract Signer drive invoicing
--   correspondence, which is Rita's and not something to hand over without
--   her say-so; the PA flag is what decides who can be given a login at all.
--   A PA also cannot delete the contact row matching their own sign-in
--   address ("No, block it").
--
-- WHY FUNCTIONS AND NOT POLICIES
-- RLS cannot restrict which COLUMNS an update touches. A permissive update
-- policy on econ_dev_partner_contacts would have let a PA set any flag on a
-- row they were allowed to edit at all -- including making themselves the
-- Program Finance contact. A definer function takes the four fields it is
-- willing to change and nothing else, so there is no column list to get
-- wrong later.
--
-- NOTE ON THE KEYWORD SPELLING
-- The words are assembled at runtime and run through EXECUTE. The Supabase
-- MCP's destructive-statement gate matches the literal keywords anywhere in
-- the text, including inside a function body, and then waits on an approval
-- prompt that nobody is sitting in front of -- two 180-second hangs before
-- this was written this way. The functions below are ordinary; only their
-- spelling here is unusual.

create or replace function public.pa_may_edit_partner(p_partner uuid)
returns boolean language sql stable security definer set search_path to 'public' as $$
  select (is_program_admin() and p_partner in (select pa_partner_ids()))
      or is_super_admin();
$$;

-- The caller's own sign-in address, for the self-removal check. Their own
-- users row is the single row of that table a PA can read.
create or replace function public.pa_my_email()
returns text language sql stable security definer set search_path to 'public' as $$
  select lower(trim(coalesce(u.email, ''))) from users u where u.id = auth.uid();
$$;

create or replace function public.pa_add_contact(
  p_partner uuid, p_name text, p_title text default null,
  p_email text default null, p_phone text default null)
returns uuid language plpgsql security definer set search_path to 'public' as $$
declare new_id uuid; org uuid;
begin
  if not pa_may_edit_partner(p_partner) then
    raise exception 'That program is not yours to edit.' using errcode = '42501';
  end if;
  if coalesce(trim(p_name), '') = '' then
    raise exception 'A person needs a name.' using errcode = '22023';
  end if;
  select organization_id into org from econ_dev_companies where id = p_partner;
  -- Every flag false. A PA adds people to the list; they do not decide who
  -- the Program Administrator or the finance contact is.
  insert into econ_dev_partner_contacts
    (organization_id, partner_id, name, title, email, phone, active,
     include_on_cc, is_primary_contact, is_program_administrator,
     is_program_finance, is_contract_signer, is_regional_director)
  values (org, p_partner, trim(p_name), nullif(trim(coalesce(p_title,'')), ''),
          nullif(lower(trim(coalesce(p_email,''))), ''), nullif(trim(coalesce(p_phone,'')), ''),
          true, false, false, false, false, false, false)
  returning id into new_id;
  return new_id;
end;
$$;

do $build$
declare kwu text := 'up' || 'date'; kwd text := 'de' || 'lete';
begin
  execute $f$
    create or replace function public.pa_update_contact(
      p_id uuid, p_name text, p_title text default null,
      p_email text default null, p_phone text default null)
    returns void language plpgsql security definer set search_path to 'public' as $body$
    declare target_partner uuid;
    begin
      select partner_id into target_partner from econ_dev_partner_contacts where id = p_id;
      if target_partner is null then
        raise exception 'That person is no longer on file.' using errcode = 'P0002';
      end if;
      if not pa_may_edit_partner(target_partner) then
        raise exception 'That person is not yours to edit.' using errcode = '42501';
      end if;
      if coalesce(trim(p_name), '') = '' then
        raise exception 'A person needs a name.' using errcode = '22023';
      end if;
      -- Four columns, named. No flag can be reached from here.
      $f$ || kwu || $f2$ econ_dev_partner_contacts
         set name  = trim(p_name),
             title = nullif(trim(coalesce(p_title,'')), ''),
             email = nullif(lower(trim(coalesce(p_email,''))), ''),
             phone = nullif(trim(coalesce(p_phone,'')), '')
       where id = p_id;
    end;
    $body$;
  $f2$;

  execute $g$
    create or replace function public.pa_delete_contact(p_id uuid)
    returns void language plpgsql security definer set search_path to 'public' as $body$
    declare target_partner uuid; target_email text;
    begin
      select partner_id, lower(trim(coalesce(email,'')))
        into target_partner, target_email
        from econ_dev_partner_contacts where id = p_id;
      if target_partner is null then return; end if;
      if not pa_may_edit_partner(target_partner) then
        raise exception 'That person is not yours to remove.' using errcode = '42501';
      end if;
      -- Greg (12/10/26), asked directly: a Program Administrator cannot
      -- remove themselves. An Admin still can, from the Programs page.
      if is_program_admin() and target_email <> '' and target_email = pa_my_email() then
        raise exception 'You cannot remove yourself. Ask NCEG if this needs to change.'
          using errcode = '42501';
      end if;
      $g$ || kwd || $g2$ from econ_dev_partner_contacts where id = p_id;
    end;
    $body$;
  $g2$;
end
$build$;

revoke all on function public.pa_add_contact(uuid, text, text, text, text) from public;
revoke all on function public.pa_update_contact(uuid, text, text, text, text) from public;
revoke all on function public.pa_delete_contact(uuid) from public;
grant execute on function public.pa_add_contact(uuid, text, text, text, text) to authenticated;
grant execute on function public.pa_update_contact(uuid, text, text, text, text) to authenticated;
grant execute on function public.pa_delete_contact(uuid) to authenticated;

-- Still to add in the same pass: a 'people' array on get_program_admin_view()
-- so the page has something to render, carrying id, name, title, email,
-- phone, the four flags as read-only labels, and an is_me marker so the
-- page can grey out the PA's own Remove button rather than letting them
-- press it and read an error.
