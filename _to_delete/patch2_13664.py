# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

sub('''  function applicationUrl(code) {''',
'''  // Greg (12/10/26): "eventually we will have a page like this for each
  // program. seems like the URL should have GRE in this one."
  //
  //   /program/gre  ->  netlify.toml rewrites to program_dashboard.html?code=gre
  //
  // status 200, so the address bar keeps saying /program/gre and this page
  // never sees ?code= -- which is why the path is read first, the same way
  // client_public.html's resolveSlug() and client_application_public.html's
  // resolveProgramCode() already do it.
  //
  // The code is a label, not a key. get_program_admin_view() still decides
  // what comes back from pa_partner_ids(): a Program Administrator who types
  // another program's code gets an empty answer, and only an Admin can open
  // any of the 38. Bare /program_dashboard.html, with no code at all, shows
  // whatever is linked to you.
  function resolveProgramCode() {
    const qs = new URLSearchParams(location.search);
    const fromQuery = qs.get("code") || qs.get("program");
    if (fromQuery) return fromQuery.trim();
    const m = location.pathname.match(/\\/program\\/([^/?#]+)\\/?$/i);
    return m ? decodeURIComponent(m[1]).trim() : "";
  }

  function applicationUrl(code) {''', "resolve")

sub('''    const { data, error: rpcErr } = await sb.rpc("get_program_admin_view");
    if (rpcErr) {
      showBanner("Couldn't load your program: " + rpcErr.message, "error");
      return;
    }
    // The function returns one row with one jsonb column, and null rather
    // than [] when the account is linked to no program at all.
    const row = Array.isArray(data) ? data[0] : data;
    renderPrograms((row && row.programs) || []);''',
'''    const code = resolveProgramCode();
    const { data, error: rpcErr } = await sb.rpc("get_program_admin_view", { p_code: code || null });
    if (rpcErr) {
      showBanner("Couldn't load your program: " + rpcErr.message, "error");
      return;
    }
    // The function returns one row with one jsonb column, and null rather
    // than [] when nothing matches.
    const row = Array.isArray(data) ? data[0] : data;
    const list = (row && row.programs) || [];
    if (code) {
      document.title = `NCEG Dashboard \\u2014 ${code.toUpperCase()}`;
      if (!list.length) {
        // Says the same thing whether the code is wrong or simply not
        // theirs. Which of the two it is, is not a Program Administrator's
        // business to learn by trying codes.
        $("programs").innerHTML = `<div class="card"><p class="empty">
          No program here matches <strong>${escapeHtml(code)}</strong>, or it is not one of yours.
          <a href="program_dashboard.html">See the programs you can open</a>.</p></div>`;
        return;
      }
    }
    renderPrograms(list);''', "rpc-call")
io.open(p, "w", encoding="utf-8").write(s)
print("patched")
