# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---- 1. root-absolute assets ----
# /program/gre is a rewrite, so the browser resolves every RELATIVE path in
# this file against /program/, not against the site root. role_view.js came
# back as /program/role_view.js, which does not exist, so EGRoleView was
# undefined and mount() threw -- and the page sat on "Loading..." with
# nothing on screen to say why.
sub('''<script src="role_view.js"></script>''',
    '''<script src="/role_view.js"></script>''', "script")

sub('''<span class="brand-badge"><img src="NCEG_Logo_transparent.png"''',
    '''<span class="brand-badge"><img src="/NCEG_Logo_transparent.png"''', "logo")

# ---- 2. every in-page destination, same reason ----
sub('''  function redirectToLogin() {
    const dest = location.pathname.split("/").pop() + location.search;
    location.href = "index.html?return=" + encodeURIComponent(dest);
  }''',
'''  // Absolute, and spelled as the long form on purpose. From /program/gre a
  // relative "index.html" would be /program/index.html, and index.html's
  // return= only accepts a bare <name>.html, so the pretty path cannot be
  // handed back as-is either -- it goes back as the query-string form of the
  // same page.
  function redirectToLogin() {
    const code = resolveProgramCode();
    const dest = code
      ? `program_dashboard.html?code=${encodeURIComponent(code)}`
      : "program_dashboard.html";
    location.href = "/index.html?return=" + encodeURIComponent(dest);
  }''', "login")

sub('''  $("change-password-btn").addEventListener("click", () => { location.href = "reset_password.html"; });''',
    '''  $("change-password-btn").addEventListener("click", () => { location.href = "/reset_password.html"; });''', "pw")

sub('''<a href="program_dashboard.html">See the programs you can open</a>''',
    '''<a href="/program_dashboard.html">See the programs you can open</a>''', "backlink")

sub('''  <p><a href="index.html">Go to the dashboard</a></p>''',
    '''  <p><a href="/index.html">Go to the dashboard</a></p>''', "noaccess")

# ---- 3. never hang on Loading again ----
sub('''  sb.auth.getSession().then(({ data: { session } }) => {
    if (session) afterSignIn(); else redirectToLogin();
  });''',
'''  // A rejected promise here used to leave the page on "Loading..." forever:
  // no error on screen, nothing to click, and the only clue in the console.
  // That is how a missing role_view.js presented (12/10/26). Whatever breaks
  // next, it says so.
  function bootFailed(e) {
    const msg = (e && e.message) ? e.message : String(e || "Something went wrong.");
    $("loading-view").innerHTML = `<p><strong>This page couldn\\u2019t load.</strong></p>
      <p>${escapeHtml(msg)}</p>
      <p><a href="/index.html">Go to the dashboard</a>, or reload to try again.</p>`;
  }

  sb.auth.getSession()
    .then(({ data: { session } }) => (session ? afterSignIn() : redirectToLogin()))
    .catch(bootFailed);''', "boot")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
