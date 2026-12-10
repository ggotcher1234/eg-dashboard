# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---- the link in the detail modal header ----
sub('''      <div class="pd-header-text">
        <h3 id="pd-modal-title">Program</h3>
        <p>Program Details and Contacts <span class="pd-updated" id="pd-updated"></span></p>
      </div>''',
'''      <div class="pd-header-text">
        <h3 id="pd-modal-title">Program</h3>
        <p>Program Details and Contacts <span class="pd-updated" id="pd-updated"></span></p>
        <!-- Greg (12/10/26): "admin's need a way to link from their programs
             page to the PA page view." Opens /program/<code>, which is the
             same page the Program Administrator signs in to -- an Admin can
             open any of the 38, a PA only their own. -->
        <p class="pd-pa-link-row"><a id="pd-pa-link" href="#" target="_blank" rel="noopener">
          Open this Program&rsquo;s administrator view &#8599;</a></p>
      </div>''', "modal-head")

sub('''  .pd-row-del { background: none; border: none; color: var(--muted); cursor: pointer;''',
'''  .pd-pa-link-row { margin: 4px 0 0; }
  .pd-pa-link-row a { font-size: 12px; font-weight: 600; color: var(--navy-light); text-decoration: none; }
  .pd-pa-link-row a:hover { text-decoration: underline; }
  .pd-row-del { background: none; border: none; color: var(--muted); cursor: pointer;''', "link-css")

sub('''    $("pd-modal-title").textContent = p.name;
    renderProgramUpdatedAt(p);''',
'''    $("pd-modal-title").textContent = p.name;
    renderProgramUpdatedAt(p);
    // A Program with no abbreviation has no address to send anyone to.
    const paLink = $("pd-pa-link");
    if (paLink) {
      const code = String(p.code || "").trim();
      paLink.classList.toggle("hidden", !code);
      if (code) paLink.href = `program/${encodeURIComponent(code.toLowerCase())}`;
    }''', "modal-wire")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
