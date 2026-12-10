# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
DASH = u"—"

def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---------- CSS: search box and sortable headers ----------
sub('''  .table-wrap { overflow-x: auto; }''',
'''  /* Greg (12/10/26): "over the years we could have many engagements so we
     should add a search by company. also make status and start date
     sortable." GRE is already 14 of the 33 engagements in the system, so
     this stops being a nicety fairly soon. */
  .table-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
  .search-wrap { position: relative; flex: 0 1 300px; min-width: 0; }
  .search-wrap input {
    width: 100%; font-family: inherit; font-size: 13px; padding: 8px 30px 8px 11px;
    border: 1px solid var(--border); border-radius: 6px; background: #fff; color: var(--text);
  }
  .search-wrap input:focus { outline: none; border-color: var(--navy-light); }
  .search-clear {
    position: absolute; right: 4px; top: 50%; transform: translateY(-50%);
    background: none; color: var(--muted); font-size: 16px; line-height: 1; padding: 4px 6px;
  }
  .search-clear:hover { color: var(--navy); }
  .match-count { font-size: 12.5px; color: var(--muted); }

  .table-wrap { overflow-x: auto; }''', "css-tools")

sub('''  th {
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted);
    font-weight: 700; white-space: nowrap; border-bottom: 2px solid var(--border);
  }''',
'''  th {
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted);
    font-weight: 700; white-space: nowrap; border-bottom: 2px solid var(--border);
  }
  /* A whole-cell button so the hit area is the header, not the three words
     inside it. The arrow is always in the DOM and only inked on the sorted
     column, so the heading never shifts sideways when the sort changes. */
  th.sortable { padding: 0; }
  th.sortable button {
    width: 100%; background: none; border: none; cursor: pointer; font: inherit; color: inherit;
    letter-spacing: inherit; text-transform: inherit; padding: 10px 12px; text-align: inherit;
    display: flex; align-items: center; gap: 5px; border-radius: 4px;
  }
  th.sortable.num button { justify-content: flex-end; }
  th.sortable button:hover { background: #f1f4f6; color: var(--navy); }
  th.sortable button:focus-visible { outline: 2px solid var(--navy-light); outline-offset: -2px; }
  th.sortable .arrow { font-size: 9px; opacity: 0; }
  th.sortable[aria-sort] button { color: var(--navy); }
  th.sortable[aria-sort] .arrow { opacity: 1; }''', "css-sortable")

# ---------- the renderer ----------
old_start = s.index("  function renderPrograms(programs) {")
old_end = s.index("  async function afterSignIn() {")
NEW = u'''  // How a status sorts. Alphabetical would put Closed first and In Progress
  // last, which is backwards from how anybody reads this list.
  const STATUS_RANK = { in_progress: 0, accepted: 1, on_hold: 2, closed: 3 };

  const SORTS = {
    name:              (e) => String(e.name || "").toLowerCase(),
    project_status:    (e) => { const r = STATUS_RANK[String(e.project_status || "")]; return r === undefined ? 9 : r; },
    started_at:        (e) => (e.started_at ? new Date(e.started_at).getTime() : null),
    research_due_date: (e) => (e.research_due_date ? new Date(e.research_due_date + "T12:00:00").getTime() : null),
    hours_allotted:    (e) => Number(e.hours_allotted || 0),
    hours_spent:       (e) => Number(e.hours_spent || 0),
    hours_remaining:   (e) => Number(e.hours_remaining || 0),
  };

  const COLUMNS = [
    { key: "name",              label: "Company",      dir: 1  },
    { key: "project_status",    label: "Status",       dir: 1  },
    { key: "started_at",        label: "Started",      dir: -1 },
    { key: "research_due_date", label: "Research due", dir: 1  },
    { key: "hours_allotted",    label: "Allotted",     dir: -1, num: true },
    { key: "hours_spent",       label: "Used",         dir: -1, num: true },
    { key: "hours_remaining",   label: "Remaining",    dir: 1,  num: true },
  ];

  // Per-program, because a Program Administrator can cover more than one and
  // a search typed into one table should not reorder another.
  const views = new Map();
  const viewFor = (id) => {
    if (!views.has(id)) views.set(id, { q: "", key: "name", dir: 1 });
    return views.get(id);
  };

  function visibleRows(p) {
    const v = viewFor(p.id);
    const q = v.q.trim().toLowerCase();
    const list = (p.engagements || []).filter((e) => !q || String(e.name || "").toLowerCase().includes(q));
    const get = SORTS[v.key] || SORTS.name;
    return list.slice().sort((a, b) => {
      const x = get(a), y = get(b);
      // A missing date sorts to the bottom whichever way the column is
      // pointing -- "no date" is not early, it is absent.
      if (x === null && y === null) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      if (x < y) return -1 * v.dir;
      if (x > y) return 1 * v.dir;
      return String(a.name || "").localeCompare(String(b.name || ""));
    });
  }

  function rowsHtml(p) {
    const list = visibleRows(p);
    if (!list.length) {
      const v = viewFor(p.id);
      return `<tr><td colspan="7" class="empty">${v.q.trim()
        ? "No company here matches &ldquo;" + escapeHtml(v.q.trim()) + "&rdquo;."
        : "No engagements yet."}</td></tr>`;
    }
    return list.map((e) => {
      const ps = String(e.project_status || "");
      const remaining = Number(e.hours_remaining || 0);
      return `
          <tr>
            <td class="co-name">${escapeHtml(e.name)}</td>
            <td><span class="pill pill-${escapeHtml(ps)}">${escapeHtml(PROJECT_STATUS_LABELS[ps] || ps || "''' + DASH + u'''")}</span></td>
            <td>${escapeHtml(prettyDate(e.started_at))}</td>
            <td>${escapeHtml(prettyDate(e.research_due_date))}</td>
            <td class="num">${escapeHtml(hrs(e.hours_allotted))}</td>
            <td class="num">${escapeHtml(hrs(e.hours_spent))}</td>
            <td class="num${remaining <= 0 ? " out" : ""}">${escapeHtml(hrs(remaining))}</td>
          </tr>`;
    }).join("");
  }

  // The totals follow the search: a filtered table whose footer still adds up
  // the whole programme is a number nobody asked for sitting under the rows
  // they did ask for.
  function footHtml(p) {
    const list = visibleRows(p);
    const all = (p.engagements || []).length;
    if (!all) return "";
    const t = list.reduce((acc, e) => ({
      allotted: acc.allotted + Number(e.hours_allotted || 0),
      spent: acc.spent + Number(e.hours_spent || 0),
      remaining: acc.remaining + Number(e.hours_remaining || 0),
    }), { allotted: 0, spent: 0, remaining: 0 });
    const label = list.length === all
      ? `${all} engagement${all === 1 ? "" : "s"}`
      : `${list.length} of ${all} engagements`;
    return `
                <tr>
                  <td colspan="4">${escapeHtml(label)}</td>
                  <td class="num">${escapeHtml(hrs(t.allotted))}</td>
                  <td class="num">${escapeHtml(hrs(t.spent))}</td>
                  <td class="num">${escapeHtml(hrs(t.remaining))}</td>
                </tr>`;
  }

  // Only the parts that change. Rewriting the whole card would throw the
  // caret out of the search box on every keystroke.
  function refresh(p) {
    const v = viewFor(p.id);
    const card = document.querySelector(`[data-program="${p.id}"]`);
    if (!card) return;
    card.querySelector("tbody").innerHTML = rowsHtml(p);
    card.querySelector("tfoot").innerHTML = footHtml(p);
    card.querySelectorAll("th.sortable").forEach((th) => {
      if (th.dataset.key === v.key) th.setAttribute("aria-sort", v.dir === 1 ? "ascending" : "descending");
      else th.removeAttribute("aria-sort");
      const arrow = th.querySelector(".arrow");
      if (arrow) arrow.textContent = (th.dataset.key === v.key && v.dir === -1) ? "\\u25BC" : "\\u25B2";
    });
    const count = card.querySelector(".match-count");
    if (count) {
      const shown = visibleRows(p).length;
      const all = (p.engagements || []).length;
      count.textContent = v.q.trim() && all ? `${shown} of ${all}` : "";
    }
  }

  function renderPrograms(programs) {
    const host = $("programs");
    if (!programs || !programs.length) {
      host.innerHTML = `<div class="card"><p class="empty">No program is linked to this account yet. Let us know and we will set it up.</p></div>`;
      return;
    }

    host.innerHTML = programs.map((p) => {
      const url = applicationUrl(p.code);
      const heads = COLUMNS.map((c) => `
                  <th class="sortable${c.num ? " num" : ""}" data-key="${c.key}" data-default-dir="${c.dir}" scope="col">
                    <button type="button">${escapeHtml(c.label)}<span class="arrow">&#9650;</span></button>
                  </th>`).join("");

      return `
        <div class="program-head">
          <h1>${escapeHtml(p.name)}</h1>
          <div class="code">${escapeHtml(p.code || "")}</div>
        </div>

        <div class="card">
          <h2>Client application link</h2>
          <p class="hint">Permanent, and safe to share. Send it to any company you want to put
             forward for Economic Gardening &mdash; they fill in the application and it comes
             straight to us.</p>
          <div class="apply-row">
            <span class="apply-url">${escapeHtml(url)}</span>
            <button type="button" class="btn-primary" data-copy="${escapeHtml(url)}">Copy link</button>
          </div>
        </div>

        <div class="card" data-program="${escapeHtml(p.id)}">
          <h2>Engagements and hours</h2>
          <p class="hint">Every company in your program, and where each one stands on hours.
             Click any column heading to sort by it.</p>
          <div class="table-tools">
            <div class="search-wrap">
              <input type="search" data-search="${escapeHtml(p.id)}" placeholder="Search companies"
                     aria-label="Search companies in ${escapeHtml(p.name)}" />
              <button type="button" class="search-clear hidden" data-search-clear="${escapeHtml(p.id)}"
                      aria-label="Clear the search">&times;</button>
            </div>
            <span class="match-count" aria-live="polite"></span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr>${heads}</tr></thead>
              <tbody>${rowsHtml(p)}</tbody>
              <tfoot>${footHtml(p)}</tfoot>
            </table>
          </div>
          <p class="note">Allotted is what the team has set aside for that engagement; Used is what
             has been logged against it so far. Hours are logged as the work happens, so Used can
             move during the month.</p>
        </div>`;
    }).join("");

    programs.forEach((p) => {
      const card = document.querySelector(`[data-program="${p.id}"]`);
      if (!card) return;

      const box = card.querySelector("[data-search]");
      const clear = card.querySelector("[data-search-clear]");
      box.addEventListener("input", () => {
        viewFor(p.id).q = box.value;
        clear.classList.toggle("hidden", !box.value);
        refresh(p);
      });
      box.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape" && box.value) { ev.preventDefault(); clear.click(); }
      });
      clear.addEventListener("click", () => {
        box.value = "";
        viewFor(p.id).q = "";
        clear.classList.add("hidden");
        refresh(p);
        box.focus();
      });

      card.querySelectorAll("th.sortable").forEach((th) => {
        th.querySelector("button").addEventListener("click", () => {
          const v = viewFor(p.id);
          // Clicking the column you are already on reverses it; a new column
          // starts the way that column is most useful -- newest date first,
          // biggest number first, A-Z for a name.
          if (v.key === th.dataset.key) v.dir = -v.dir;
          else { v.key = th.dataset.key; v.dir = Number(th.dataset.defaultDir) || 1; }
          refresh(p);
        });
      });

      refresh(p);
    });

    host.querySelectorAll("[data-copy]").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(b.dataset.copy);
          const was = b.textContent;
          b.textContent = "Copied";
          setTimeout(() => { b.textContent = was; }, 1500);
        } catch (e) {
          // Nothing to fall back to but the text itself, which is on screen
          // next to the button and selectable.
          showBanner("Couldn't copy automatically ''' + DASH + u''' select the link and copy it.", "error");
        }
      });
    });
  }

'''
s = s[:old_start] + NEW + s[old_end:]
io.open(p, "w", encoding="utf-8").write(s)
print("patched")
