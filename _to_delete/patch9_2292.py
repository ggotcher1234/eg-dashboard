# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---- CSS: plain until hovered, as asked ----
sub('''  .co-name { font-weight: 600; color: var(--navy); }''',
'''  .co-name { font-weight: 600; color: var(--navy); }
  /* Greg (12/10/26): "underline on hover for the engagement name." Plain
     until then, so a column of fourteen links does not read as a wall of
     blue -- the row is the thing being scanned, the link is the thing being
     chosen. */
  .co-name a { color: inherit; text-decoration: none; }
  .co-name a:hover, .co-name a:focus-visible { text-decoration: underline; }
  .co-name a:focus-visible { outline: 2px solid var(--navy-light); outline-offset: 2px; border-radius: 3px; }
  .co-name .ext { font-size: 10px; opacity: 0; margin-left: 4px; }
  .co-name a:hover .ext, .co-name a:focus-visible .ext { opacity: 0.55; }''', "css")

# ---- the link itself ----
sub('''  function applicationUrl(code) {''',
'''  // The engagement's own dashboard -- the same /c/<slug> page the company
  // sees, rewritten by netlify.toml to client_public.html. It carries the
  // deliverables (Discovery, Controlling, Research, Debriefing, Close-Out,
  // Next Steps and Resources) and nothing the company would not expect its
  // Program to see.
  function engagementUrl(slug) {
    const v = String(slug || "").trim();
    return v ? `${PUBLIC_SITE_BASE}c/${encodeURIComponent(v)}` : null;
  }

  function applicationUrl(code) {''', "url")

sub('''            <td class="co-name">${escapeHtml(e.name)}</td>
            <td>${escapeHtml(prettyDate(e.started_at))}</td>''',
'''            <td class="co-name">${(() => {
              const u = engagementUrl(e.slug);
              // A brand-new engagement can reach this list before its slug is
              // set, and a link to /c/ with nothing after it goes nowhere.
              return u
                ? `<a href="${escapeHtml(u)}" target="_blank" rel="noopener"
                      title="Open ${escapeHtml(e.name)}'s dashboard">${escapeHtml(e.name)}<span class="ext">&#8599;</span></a>`
                : escapeHtml(e.name);
            })()}</td>
            <td>${escapeHtml(prettyDate(e.started_at))}</td>''', "link")

sub('''          <p class="hint">Where each company in your program stands on hours. Click any column
             heading to sort by it.</p>''',
'''          <p class="hint">Where each company in your program stands on hours. Click a company to
             open its engagement dashboard, or any column heading to sort by it.</p>''', "hint")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
