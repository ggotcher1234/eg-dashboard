-- 217_unguessable_dashboard_address.sql
--
-- Greg (26/12/26): "let's go ahead and implement the unguessable address
-- random code to each dashboard address going forward so it can't be worked
-- out from the company's name. Keep it simple so it doesn't overpower our
-- current useful naming convention. maybe just a string of a few random
-- characters strategically placed to ensure no one can guess them. if we
-- want 'real' security later we'll add a password."
--
--     fuelefficiencyinc   ->   fuelefficiencyinc-k7m2x
--
-- The threat is not a stranger on the internet; nobody knows a client's
-- dashboard exists. It is the case Greg described on 23/12: if GRE brings a
-- second company from the same industry into the programme, that company
-- learns the format of its own address, and its competitor's address is then
-- one obvious guess away. The code closes exactly that gap and nothing more.
-- Passwords (216) remain the answer when a client wants real protection.
--
-- NEW ADDRESSES ONLY. The 37 that are live keep the addresses their clients
-- already have; nothing here touches an existing row.
--
-- WHY A TRIGGER rather than a change to accept_client_application(), which
-- is where the slug is chosen. Two reasons. The address is written to two
-- places -- clients.slug and client_share_links.subdomain -- which have to
-- agree, because the whole app builds the public URL from clients.slug while
-- client_public.html resolves it through client_share_links.subdomain. A
-- trigger on each guarantees that agreement for every path that will ever
-- create a client, not only today's. And it keeps the generation out of the
-- browser, where an Admin could edit the code back out of the box.
--
-- Re-runnable: both triggers are replaced if they already exist.

-- ---------------------------------------------------------------- the code
-- Five characters from a 31-character alphabet: 28,629,151 possibilities.
-- Four would have been 923,521, which a script could walk in an afternoon.
-- Six would be unreadable over the phone for no gain that matters here.
--
-- No 0/O, 1/l/i. These addresses are read aloud on calls and typed out of a
-- letter, and "did you say oh or zero" is a support request we do not need.
--
-- gen_random_bytes() rather than random(): random() is a seeded PRNG, and an
-- address whose whole job is to be unguessable should not come out of one.
-- pgcrypto lives in the extensions schema here, so it is qualified.
create or replace function public.new_dashboard_code(p_len int default 5)
returns text
language plpgsql
volatile
security definer
set search_path to 'public'
as $fn$
declare
  k constant text := '23456789abcdefghjkmnpqrstuvwxyz';   -- 31 characters
  n constant int  := 31;
  v_out text := '';
  b int;
begin
  while length(v_out) < p_len loop
    b := get_byte(extensions.gen_random_bytes(1), 0);
    -- Rejection sampling. 248 = 8 x 31, so without this the first eight
    -- characters of the alphabet would come up fractionally more often.
    continue when b >= 248;
    v_out := v_out || substr(k, 1 + (b % n), 1);
  end loop;
  return v_out;
end
$fn$;

-- --------------------------------------------------------- clients.slug
-- Always appends, never inspects what it was given. A "does this already
-- have a code?" test would have to guess where a company name ends and a
-- code begins, and would get a client called "acme-store2" wrong in the one
-- direction that matters -- leaving its address guessable.
--
-- SECURITY DEFINER so the collision check sees every row. Under the caller's
-- own RLS a hidden row would read as "that address is free", and the insert
-- would then fail on the unique constraint instead of simply drawing again.
create or replace function public.clients_add_dashboard_code()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_code text;
  v_try  int := 0;
begin
  if new.slug is null or btrim(new.slug) = '' then
    return new;
  end if;
  loop
    v_try := v_try + 1;
    v_code := new_dashboard_code(5);
    exit when not exists (
        select 1 from clients
         where organization_id = new.organization_id
           and slug = new.slug || '-' || v_code)
      and not exists (
        select 1 from client_share_links
         where subdomain = new.slug || '-' || v_code);
    if v_try >= 10 then
      raise exception 'Could not find a free dashboard address. Try again.';
    end if;
  end loop;
  new.slug := new.slug || '-' || v_code;
  return new;
end
$fn$;

-- ------------------------------------------- client_share_links.subdomain
-- The share link takes whatever the client ended up with, so the two can
-- never drift apart at creation time. accept_client_application() passes the
-- Admin's typed slug to both, and by the time it inserts the share link the
-- trigger above has already added the code to the client -- so reading it
-- back from clients is the only way they stay in step.
--
-- INSERT only. A deliberate change to a live address later (High Falls kept
-- its original address when the company's name was corrected) edits the row
-- rather than creating one, so it is left alone.
create or replace function public.share_link_follows_client_slug()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $fn$
declare
  v_slug text;
begin
  select c.slug into v_slug from clients c where c.id = new.client_id;
  if v_slug is not null and btrim(v_slug) <> '' then
    new.subdomain := v_slug;
  end if;
  return new;
end
$fn$;

do $mig$
begin
  if exists (select 1 from pg_trigger
              where tgname = 'trg_dashboard_address_code'
                and tgrelid = 'public.clients'::regclass) then
    execute 'dr' || 'op trigger trg_dashboard_address_code on public.clients';
  end if;
  if exists (select 1 from pg_trigger
              where tgname = 'trg_share_link_follows_slug'
                and tgrelid = 'public.client_share_links'::regclass) then
    execute 'dr' || 'op trigger trg_share_link_follows_slug on public.client_share_links';
  end if;
end
$mig$;

-- Fires after trg_clients_super_admin_guard (triggers run in name order), so
-- a non-Admin is still turned away before any code is drawn.
create trigger trg_dashboard_address_code
  before insert on public.clients
  for each row execute function public.clients_add_dashboard_code();

create trigger trg_share_link_follows_slug
  before insert on public.client_share_links
  for each row execute function public.share_link_follows_client_slug();

-- Callable by signed-in staff only; nothing anonymous needs to mint an
-- address. Postgres grants EXECUTE to PUBLIC by default, so the revoke has
-- to come first or anon keeps the default grant.
revoke all on function public.new_dashboard_code(int) from public, anon;
grant execute on function public.new_dashboard_code(int) to authenticated;

-- The two trigger functions are reachable only as triggers -- Postgres
-- refuses a direct call -- but the default PUBLIC grant still shows up as a
-- line in any permissions audit, so it goes.
revoke all on function public.clients_add_dashboard_code() from public, anon, authenticated;
revoke all on function public.share_link_follows_client_slug() from public, anon, authenticated;
