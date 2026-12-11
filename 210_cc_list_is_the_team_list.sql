-- 210_cc_list_is_the_team_list.sql
--
-- Greg (12/11/26): "they really are the same thing. ticking someone on
-- Rita's list should add them to the team and ensure they are cc'd on all
-- engagement correspondence."
--
-- client_partner_contacts has carried two flags since 163 merged the two
-- tables that preceded it: on_cc_list (copied on this engagement's
-- correspondence) and on_client_team (shows on the client's own dashboard
-- as part of their Economic Gardening team). They were kept apart because
-- they looked like neighbouring but distinct decisions.
--
-- The data says nobody ever treated them as two decisions. Before this
-- migration, of 37 rows across 29 engagements:
--
--     both flags      0
--     cc only        34
--     team only       1   (Katie Bresnan on JCS/UltraPhil)
--     neither         2   (unticked, kept -- see below)
--
-- Not one row had both. The team flag was set by hand on exactly one
-- engagement in the life of the table. A decision nobody makes is not a
-- decision; it's a second switch for the same thing, and the one person who
-- found it produced a Program Administrator on a client's team list who was
-- not copied on that client's mail.
--
-- So they become one tick. This migration reconciles the existing rows and
-- changes accept_client_application() to set both. The two "neither" rows
-- (Matt Hurlbutt and Staci Henning on Chestnut Ridge) stay off: unticking
-- clears the flags rather than deleting the row, so those are somebody's
-- deliberate removal, not a gap to fill.
--
-- Who this adds to a client-facing page: 34 rows gain on_client_team, but
-- 27 are Program Administrators, who get onto that list anyway through 173
-- reading is_program_administrator off the Program. The genuine additions
-- are 7 rows of Program business-development staff -- Ray Zayas (x2), Adam
-- Phillips, Craig Keys, David Grome, Jared Jones, Michael Young -- all of
-- whom were already being copied on their engagement's mail.
--
-- Written after the fact: the statements below were run against the live
-- database on 12/11/26 and are recorded here so the next person reads the
-- change rather than deducing it. Both are safe to re-run.

-- 1. One decision, applied to the rows that only ever recorded half of it.
update client_partner_contacts
   set on_cc_list = true, on_client_team = true
 where (on_cc_list or on_client_team)
   and not (on_cc_list and on_client_team);

-- 2. Acceptance put the application's Program Contact on the team list and
--    left the CC flag to the accept form's tickboxes, so the Program
--    Contact arrived on the team and off the mail. Both now.
do $$
declare
  v_def text := pg_get_functiondef('public.accept_client_application(uuid,numeric,uuid,text,numeric,numeric)'::regprocedure);
  v_old text;
  v_new text;
  v_out text;
begin
  v_old := '    insert into client_partner_contacts (client_id, partner_contact_id, on_client_team)' || chr(10)
        || '    values (v_client_id, v_app.program_contact_id, true)' || chr(10)
        || '    on conflict (client_id, partner_contact_id) do update set on_client_team = true;';
  v_new := '    insert into client_partner_contacts (client_id, partner_contact_id, on_client_team, on_cc_list)' || chr(10)
        || '    values (v_client_id, v_app.program_contact_id, true, true)' || chr(10)
        || '    on conflict (client_id, partner_contact_id) do update set on_client_team = true, on_cc_list = true;';
  v_out := replace(v_def, v_old, v_new);
  if v_out = v_def then
    -- Already applied, or the definition moved. Either way, don't half-apply.
    if v_def like '%on_client_team = true, on_cc_list = true%' then
      raise notice '210: accept_client_application already sets both flags';
      return;
    end if;
    raise exception '210: anchor not found in accept_client_application';
  end if;
  execute v_out;
end $$;

comment on column client_partner_contacts.on_client_team is
  'Shows on the client''s dashboard team list. Since 210 this moves with '
  'on_cc_list as one decision -- the UI ticks both together. Kept as two '
  'columns because 173''s public-view SQL reads this one by name.';
