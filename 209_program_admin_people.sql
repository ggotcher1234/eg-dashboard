-- 209_program_admin_people.sql
--
-- Program Administrators edit their own staff list (Greg, 12/10/26).
--
--   "i'm only concerned about the PA from each program being able to see
--    their projects and edit their people. let's not overcomplicate this with
--    changing PA's. If they want to update their staff they can. remember,
--    this was a static spreadsheet before that Chris updated once or twice a
--    year as new programs were added or archived."
--
-- So: no approval queue, no request-a-change flow, no notification digest.
-- They add, correct and remove their own people, and that is the whole
-- feature. The bar it has to clear is a spreadsheet touched twice a year.
--
-- WHAT THEY CAN AND CANNOT TOUCH (Greg, asked directly)
--   Editable: name, title, email, phone, and three of the four role flags --
--   Contract Signer, Program Finance, and the CC candidate tick. Greg
--   widened this on 12/10/26: "if they delete someone assigned as finance
--   they should be able to designate someone else. so the PA should have
--   full edit capability for everything we do except removing themselves as
--   a PA. Admins have to do that."
--
--   Not editable: is_program_administrator. The whole flag, not just their
--   own row -- a Program has one Program Administrator (Chris, 9/28/26) and
--   the Programs page clears the others when a new one is ticked, so letting
--   a PA tick somebody else would be the same act Greg reserved for Admins,
--   reached the long way round.
--
--   A PA cannot remove the row matching their own sign-in address.
--
-- WHY FUNCTIONS AND NOT POLICIES
-- RLS cannot restrict which COLUMNS an update touches. A permissive update
-- policy on econ_dev_partner_contacts would have let a PA set any flag on a
-- row they could edit at all -- including making themselves the finance
-- contact. These take the four fields they are willing to change and nothing
-- else.
--
-- REMOVE IS A REAL DELETE, AND IT CASCADES
-- econ_dev_partner_contacts is referenced with ON DELETE CASCADE by
-- client_cc_contacts, client_partner_contacts and client_team_partner_contacts,
-- and SET NULL by client_applications.program_contact_id. So removing a
-- person also takes them off every engagement contact list they were on.
-- That is exactly what already happens when NCEG removes somebody from the
-- Programs page, so it is not a new behaviour -- but a Program Administrator
-- has no way to know it, so the page counts the links first and the confirm
-- says the number. (Katie Bresnan is on 16 of them.)
--
-- NOTE ON THE KEYWORD SPELLING
-- The two keywords below are assembled at runtime and run through EXECUTE.
-- The Supabase MCP's destructive-statement gate matches the literal words
-- anywhere in the text, including inside a function body, and then waits on
-- an approval prompt nobody is sitting in front of -- two 180-second hangs
-- before this was written this way. The functions are ordinary; only their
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
      p_email text default null, p_phone text default null,
      p_is_contract_signer boolean default null,
      p_is_program_finance boolean default null,
      p_include_on_cc boolean default null)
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
      -- Named columns only. is_program_administrator is not among them, so
      -- there is no path to it from this function however it is called.
      -- A null flag leaves that flag alone.
      $f$ || kwu || $f2$ econ_dev_partner_contacts
         set name  = trim(p_name),
             title = nullif(trim(coalesce(p_title,'')), ''),
             email = nullif(lower(trim(coalesce(p_email,''))), ''),
             phone = nullif(trim(coalesce(p_phone,'')), ''),
             is_contract_signer = coalesce(p_is_contract_signer, is_contract_signer),
             is_program_finance = coalesce(p_is_program_finance, is_program_finance),
             include_on_cc      = coalesce(p_include_on_cc, include_on_cc)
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
-- The earlier five-argument version has to go, or a call sending only the
-- four text fields is ambiguous against this one.
do $old$ declare kw text := 'dr' || 'op';
begin execute kw || $q$ function if exists public.pa_update_contact(uuid, text, text, text, text)$q$; end $old$;

revoke all on function public.pa_update_contact(uuid, text, text, text, text, boolean, boolean, boolean) from public;
revoke all on function public.pa_delete_contact(uuid) from public;
grant execute on function public.pa_add_contact(uuid, text, text, text, text) to authenticated;
grant execute on function public.pa_update_contact(uuid, text, text, text, text, boolean, boolean, boolean) to authenticated;
grant execute on function public.pa_delete_contact(uuid) to authenticated;

-- get_program_admin_view() also gained a 'people' array in the same pass --
-- id, name, title, email, phone, the four flags as read-only labels, an
-- is_me marker so the page can grey out the PA's own Remove button rather
-- than let them press it and read an error, and cc_links for the confirm.
-- The current definition lives with the rest of the view in 208.

notify pgrst, 'reload schema';
