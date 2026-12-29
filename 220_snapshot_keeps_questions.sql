-- 220_snapshot_keeps_questions.sql
--
-- Greg (29/12/26), having just closed Chestnut Ridge Workshop: "I then went
-- to the GRE PA view and opened the Chestnut Ridge dashboard view. It seems
-- to be missing the questions and the summary that were on the original
-- working dashboard. the client also wants to be able to view their
-- dashboard in the future. did the questions and summaries get offed on
-- their link?"
--
-- They did, on the link. Not in the database -- client_research_questions was
-- untouched throughout -- but the client could no longer see any of it.
--
-- WHAT WAS WRONG. Closing sets clients.status = 'finalized', and from that
-- moment client_public_view_data() stops reading live tables and serves the
-- frozen engagement_snapshots row instead. That is the point of closing. But
-- finalize_client(), which writes that snapshot, built research_areas with
-- the questions left out -- one entry per area carrying the area's documents
-- and a hardcoded 'question', null. The live branch of
-- client_public_view_data() builds the questions themselves (number,
-- question, summary, researcher, and each question's own documents) and only
-- then appends that trailing documents-only entry. So the moment an
-- engagement closed, every research question and every summary vanished from
-- the client's dashboard, leaving the files behind with nothing to explain
-- them.
--
-- THE FIX. finalize_client() now builds research_areas exactly the way the
-- live branch does, so the frozen copy is what the client saw the day before.
-- One difference worth naming: the area-level documents entry now carries
-- "and d.question_id is null", which the live branch has and the snapshot did
-- not -- without it a document attached to a question was listed twice, once
-- under its question and again loose in the area.
--
-- Written as a patch rather than a whole CREATE OR REPLACE so the rest of
-- finalize_client stays wherever 032 and its successors left it. Re-running
-- is a no-op: if the old shape is not there, there is nothing to do.
--
-- ALREADY-CLOSED ENGAGEMENTS. The four finalized on 29/12 were re-snapshotted
-- by calling finalize_client() again; the view takes the newest snapshot, so
-- the old rows stay as history. The engagements closed in October predate
-- finalize_client() ever being called -- their status is still 'active', so
-- their dashboards have always been served live and were never affected.
--
-- Two of the four, Custom Molding Solutions and Formation Environmental, show
-- questions with no summaries. That is not this bug: they have no summaries
-- in the live table either. Rita closed both through the Admin override (218)
-- with the reason recorded -- "Closed in Podio on 11-30-26. Closed before new
-- Dashboard active. Summaries not required. RB" -- so those blanks are
-- deliberate.

do $mig$
declare
  def       text;
  old_block text;
  new_block text;
begin
  select pg_get_functiondef(p.oid) into def
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname = 'public' and p.proname = 'finalize_client';

  old_block := $old$select jsonb_object_agg(area, payload) into v_research
  from (
    select rat.area::text as area,
      jsonb_build_array(jsonb_build_object(
        'question', null,
        'documents', coalesce((
          select jsonb_agg(
            jsonb_build_object('file_name', d.file_name, 'display_name', d.display_name, 'storage_path', d.storage_path, 'url', d.url)
            order by d.sort_order asc nulls last, d.uploaded_at desc, d.id
          )
          from documents d
          where d.client_id = p_client_id and d.research_area = rat.area and d.visibility = 'client_facing'
        ), '[]'::jsonb)
      )) as payload
    from unnest(enum_range(null::research_area_type)) as rat(area)
  ) areas;$old$;

  new_block := $new$select jsonb_object_agg(area, payload) into v_research
  from (
    select rat.area::text as area,
      (
        coalesce((
          select jsonb_agg(
            jsonb_build_object(
              'number', q.question_number,
              'question', q.question,
              'summary', nullif(btrim(coalesce(q.summary, '')), ''),
              'person', (select pu.full_name from users pu where pu.id = q.assigned_user_id),
              'documents', coalesce((
                select jsonb_agg(
                  jsonb_build_object('file_name', d.file_name, 'display_name', d.display_name, 'storage_path', d.storage_path, 'url', d.url)
                  order by d.sort_order asc nulls last, d.uploaded_at desc, d.id
                )
                from documents d
                where d.question_id = q.id and d.visibility = 'client_facing'
              ), '[]'::jsonb)
            )
            order by q.question_number nulls last, q.sort_order asc, q.created_at asc, q.id
          )
          from client_research_questions q
          where q.client_id = p_client_id
            and q.research_area = rat.area
            -- a blank question row is a half-typed one, not content
            and coalesce(btrim(q.question), '') <> ''
        ), '[]'::jsonb)
      )
      ||
      jsonb_build_array(jsonb_build_object(
        'question', null,
        'documents', coalesce((
          select jsonb_agg(
            jsonb_build_object('file_name', d.file_name, 'display_name', d.display_name, 'storage_path', d.storage_path, 'url', d.url)
            order by d.sort_order asc nulls last, d.uploaded_at desc, d.id
          )
          from documents d
          where d.client_id = p_client_id and d.research_area = rat.area and d.visibility = 'client_facing'
            and d.question_id is null
        ), '[]'::jsonb)
      )) as payload
    from unnest(enum_range(null::research_area_type)) as rat(area)
  ) areas;$new$;

  if position(old_block in def) = 0 then
    raise notice 'finalize_client already keeps the questions; nothing to do.';
    return;
  end if;

  execute replace(def, old_block, new_block);
end
$mig$;
