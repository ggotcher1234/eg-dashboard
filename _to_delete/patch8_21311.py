# -*- coding: utf-8 -*-
import io, sys
DASH = u"\u2014"
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---------------- CSS: the three-way switch ----------------
sub('''  .table-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }''',
'''  /* Greg (12/10/26): "for engagements, let's do what we do on our own
     engagements page and allow them to chose between In Progress, On Hold
     and Closed." Three views with In Progress the default, never mixed --
     the same arrangement index.html reaches through its Engagements menu,
     in the shape that suits a page with no nav bar. */
  .status-switch { display: flex; gap: 2px; background: #eef1f4; border-radius: 8px; padding: 3px; }
  .status-switch button {
    background: none; color: var(--muted); font-size: 12.5px; font-weight: 600;
    padding: 6px 14px; border-radius: 6px; white-space: nowrap;
  }
  .status-switch button:hover { color: var(--navy); }
  .status-switch button[aria-pressed="true"] { background: #fff; color: var(--navy); box-shadow: 0 1px 3px rgba(20,48,77,0.12); }
  .status-switch .sw-count { opacity: 0.65; font-weight: 500; margin-left: 4px; }

  .table-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }''', "css")

# ---------------- columns: Status goes ----------------
# With one status on screen at a time, a Status column repeats the same word
# down every row -- the same dead weight the all-dashes Accepted column was.
sub('''  const COLUMNS = [
    { key: "name",              label: "Company",      dir: 1  },
    { key: "project_status",    label: "Status",       dir: 1  },
    { key: "started_at",        label: "Started",      dir: -1 },''',
'''  const COLUMNS = [
    { key: "name",              label: "Company",      dir: 1  },
    { key: "started_at",        label: "Started",      dir: -1 },''', "columns")

sub(u'''            <td class="co-name">${escapeHtml(e.name)}</td>
            <td><span class="pill pill-${escapeHtml(ps)}">${escapeHtml(PROJECT_STATUS_LABELS[ps] || ps || "''' + DASH + u'''")}</span></td>
            <td>${escapeHtml(prettyDate(e.started_at))}</td>''',
'''            <td class="co-name">${escapeHtml(e.name)}</td>
            <td>${escapeHtml(prettyDate(e.started_at))}</td>''', "row")

sub('''    return list.map((e) => {
      const ps = String(e.project_status || "");
      const remaining = Number(e.hours_remaining || 0);''',
'''    return list.map((e) => {
      const remaining = Number(e.hours_remaining || 0);''', "psvar")

# ---------------- state, filter, counts ----------------
sub('''  const views = new Map();
  const viewFor = (id) => {
    if (!views.has(id)) views.set(id, { q: "", key: "name", dir: 1 });
    return views.get(id);
  };''',
'''  const views = new Map();
  const viewFor = (id) => {
    // in_progress by default, exactly as index.html opens (Greg, 9/7/26:
    // "we no longer use accepted"), so a finished engagement never sits in
    // the live list making the hours look wrong.
    if (!views.has(id)) views.set(id, { q: "", key: "name", dir: 1, status: "in_progress" });
    return views.get(id);
  };

  const STATUS_VIEWS = [
    { key: "in_progress", label: "In Progress", empty: "No engagements in progress." },
    { key: "on_hold",     label: "On Hold",     empty: "Nothing on hold." },
    { key: "closed",      label: "Closed",      empty: "No closed engagements yet." },
  ];

  const inStatus = (p, key) =>
    (p.engagements || []).filter((e) => String(e.project_status || "") === key);''', "state")

sub('''  function visibleRows(p) {
    const v = viewFor(p.id);
    const q = v.q.trim().toLowerCase();
    const list = (p.engagements || []).filter((e) => !q || String(e.name || "").toLowerCase().includes(q));''',
'''  function visibleRows(p) {
    const v = viewFor(p.id);
    const q = v.q.trim().toLowerCase();
    const list = inStatus(p, v.status)
      .filter((e) => !q || String(e.name || "").toLowerCase().includes(q));''', "visible")

# ---------------- empty states ----------------
sub('''    if (!list.length) {
      const v = viewFor(p.id);
      return `<tr><td colspan="7" class="empty">${v.q.trim()
        ? "No company here matches &ldquo;" + escapeHtml(v.q.trim()) + "&rdquo;."
        : "No engagements yet."}</td></tr>`;
    }''',
'''    if (!list.length) {
      const v = viewFor(p.id);
      const view = STATUS_VIEWS.find((x) => x.key === v.status);
      return `<tr><td colspan="6" class="empty">${v.q.trim()
        ? "No company here matches &ldquo;" + escapeHtml(v.q.trim()) + "&rdquo;."
        : escapeHtml((view && view.empty) || "Nothing here.")}</td></tr>`;
    }''', "empty")

# ---------------- footer counts the current view ----------------
sub('''  function footHtml(p) {
    const list = visibleRows(p);
    const all = (p.engagements || []).length;
    if (!all) return "";''',
'''  function footHtml(p) {
    const v = viewFor(p.id);
    const list = visibleRows(p);
    const all = inStatus(p, v.status).length;
    if (!all) return "";''', "foot1")

sub('''    return `
                <tr>
                  <td colspan="4">${escapeHtml(label)}</td>''',
'''    return `
                <tr>
                  <td colspan="3">${escapeHtml(label)}</td>''', "foot2")

# ---------------- refresh: switch state + counts ----------------
sub('''    const count = card.querySelector(".match-count");
    if (count) {
      const shown = visibleRows(p).length;
      const all = (p.engagements || []).length;
      count.textContent = v.q.trim() && all ? `${shown} of ${all}` : "";
    }
  }''',
'''    card.querySelectorAll("[data-status-view]").forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.statusView === v.status ? "true" : "false");
    });
    const count = card.querySelector(".match-count");
    if (count) {
      const shown = visibleRows(p).length;
      const all = inStatus(p, v.status).length;
      count.textContent = v.q.trim() && all ? `${shown} of ${all}` : "";
    }
  }''', "refresh")

# ---------------- the switch in the markup ----------------
sub('''          <div class="table-tools">
            <div class="search-wrap">''',
'''          <div class="table-tools">
            <div class="status-switch" role="group" aria-label="Which engagements to show">
              ${STATUS_VIEWS.map((v) => `
                <button type="button" data-status-view="${v.key}" aria-pressed="false">${escapeHtml(v.label)}<span class="sw-count">${inStatus(p, v.key).length}</span></button>`).join("")}
            </div>
            <div class="search-wrap">''', "switch")

sub('''          <h2>Engagements and hours</h2>
          <p class="hint">Every company in your program, and where each one stands on hours.
             Click any column heading to sort by it.</p>''',
'''          <h2>Engagements and hours</h2>
          <p class="hint">Where each company in your program stands on hours. Click any column
             heading to sort by it.</p>''', "hint")

# ---------------- wiring ----------------
sub('''      card.querySelectorAll("th.sortable").forEach((th) => {''',
'''      // Switching view keeps whatever is typed in the search box: looking
      // for the same company under a different status is the likeliest next
      // thing somebody does here.
      card.querySelectorAll("[data-status-view]").forEach((b) => {
        b.addEventListener("click", () => {
          viewFor(p.id).status = b.dataset.statusView;
          refresh(p);
        });
      });

      card.querySelectorAll("th.sortable").forEach((th) => {''', "wire")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
