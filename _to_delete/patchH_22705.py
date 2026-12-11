# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---- sorts: research_due_date out, closed_at in ----
sub('''    started_at:        (e) => (e.started_at ? new Date(e.started_at).getTime() : null),
    research_due_date: (e) => (e.research_due_date ? new Date(e.research_due_date + "T12:00:00").getTime() : null),''',
'''    started_at:        (e) => (e.started_at ? new Date(e.started_at).getTime() : null),
    closed_at:         (e) => (e.closed_at ? new Date(e.closed_at).getTime() : null),''', "sorts")

# ---- columns depend on which view is showing ----
sub('''  const COLUMNS = [
    { key: "name",              label: "Company",      dir: 1  },
    { key: "started_at",        label: "Started",      dir: -1 },
    { key: "research_due_date", label: "Research due", dir: 1  },
    { key: "hours_allotted",    label: "Allotted",     dir: -1, num: true },
    { key: "hours_spent",       label: "Used",         dir: -1, num: true },
    { key: "hours_remaining",   label: "Remaining",    dir: 1,  num: true },
  ];''',
'''  // Chris and Rita, 12/11/26: "Remove Column: Research Due Date (rarely used
  // by team leads)", "Add Column: Closed Date (for completed engagements)",
  // and "Used -> Spent (to match Podio terminology)".
  //
  // Research Due was populated on 4 of 33 engagements, so it was mostly
  // dashes -- the same dead weight the Accepted column was. Closed Date only
  // means anything on a closed engagement, so it appears in that view alone
  // rather than adding a column of dashes to the other two.
  const BASE_COLUMNS = [
    { key: "name",            label: "Company",   dir: 1  },
    { key: "started_at",      label: "Started",   dir: -1 },
    { key: "hours_allotted",  label: "Allotted",  dir: -1, num: true },
    { key: "hours_spent",     label: "Spent",     dir: -1, num: true },
    { key: "hours_remaining", label: "Remaining", dir: 1,  num: true },
  ];
  const CLOSED_COLUMN = { key: "closed_at", label: "Closed", dir: -1 };

  function columnsFor(status) {
    if (status !== "closed") return BASE_COLUMNS;
    const c = BASE_COLUMNS.slice();
    c.splice(2, 0, CLOSED_COLUMN);   // straight after Started
    return c;
  }''', "columns")

# ---- a row follows the same column list ----
sub('''    return list.map((e) => {
      const remaining = Number(e.hours_remaining || 0);
      return `
          <tr>
            <td class="co-name">${(() => {''',
'''    const cols = columnsFor(viewFor(p.id).status);
    const showClosed = cols.some((c) => c.key === "closed_at");
    return list.map((e) => {
      const remaining = Number(e.hours_remaining || 0);
      return `
          <tr>
            <td class="co-name">${(() => {''', "row-cols")

sub('''            <td>${escapeHtml(prettyDate(e.started_at))}</td>
            <td>${escapeHtml(prettyDate(e.research_due_date))}</td>''',
'''            <td>${escapeHtml(prettyDate(e.started_at))}</td>
            ${showClosed ? `<td>${escapeHtml(prettyDate(e.closed_at))}</td>` : ""}''', "row-cells")

# ---- empty row and footer span whatever the column count is ----
sub('''      return `<tr><td colspan="6" class="empty">${v.q.trim()''',
'''      return `<tr><td colspan="${columnsFor(v.status).length}" class="empty">${v.q.trim()''', "empty")

sub('''    return `
                <tr>
                  <td colspan="3">${escapeHtml(label)}</td>''',
'''    // The label spans everything that is not an hours column.
    const labelSpan = columnsFor(v.status).length - 3;
    return `
                <tr>
                  <td colspan="${labelSpan}">${escapeHtml(label)}</td>''', "foot")

# ---- the header row is rebuilt on every refresh now, not once at render ----
sub('''      const url = applicationUrl(p.code);
      const heads = COLUMNS.map((c) => `
                  <th class="sortable${c.num ? " num" : ""}" data-key="${c.key}" data-default-dir="${c.dir}" scope="col">
                    <button type="button">${escapeHtml(c.label)}<span class="arrow">&#9650;</span></button>
                  </th>`).join("");
''',
'''      const url = applicationUrl(p.code);
''', "heads-remove")

sub('''              <thead><tr>${heads}</tr></thead>''',
'''              <thead><tr>${headsHtml(p)}</tr></thead>''', "thead")

sub('''  function rowsHtml(p) {''',
'''  function headsHtml(p) {
    return columnsFor(viewFor(p.id).status).map((c) => `
                  <th class="sortable${c.num ? " num" : ""}" data-key="${c.key}" data-default-dir="${c.dir}" scope="col">
                    <button type="button">${escapeHtml(c.label)}<span class="arrow">&#9650;</span></button>
                  </th>`).join("");
  }

  function rowsHtml(p) {''', "headsfn")

# ---- switching view can change the columns, so the head is redrawn too ----
sub('''    card.querySelector("tbody").innerHTML = rowsHtml(p);
    card.querySelector("tfoot").innerHTML = footHtml(p);''',
'''    // The Closed view carries an extra column, so the header is rebuilt with
    // the body rather than written once -- and its sort buttons rewired.
    const head = card.querySelector("thead tr");
    if (head) { head.innerHTML = headsHtml(p); wireSortHeaders(p, card); }
    card.querySelector("tbody").innerHTML = rowsHtml(p);
    card.querySelector("tfoot").innerHTML = footHtml(p);''', "refresh")

# ---- sorting by a column that just disappeared must not strand the table ----
sub('''      card.querySelectorAll("[data-status-view]").forEach((b) => {
        b.addEventListener("click", () => {
          viewFor(p.id).status = b.dataset.statusView;
          refresh(p);
        });
      });''',
'''      card.querySelectorAll("[data-status-view]").forEach((b) => {
        b.addEventListener("click", () => {
          const v = viewFor(p.id);
          v.status = b.dataset.statusView;
          // Closed is the only view with a Closed column. Leaving the sort
          // pointed at it after switching away would sort by a column that
          // is no longer on screen.
          if (!columnsFor(v.status).some((c) => c.key === v.key)) { v.key = "name"; v.dir = 1; }
          refresh(p);
        });
      });''', "switch")

# ---- the sort wiring moves into its own function, called on every redraw ----
sub('''      card.querySelectorAll("th.sortable").forEach((th) => {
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

      refresh(p);''',
'''      wireSortHeaders(p, card);

      refresh(p);''', "wire")

sub('''  function focusRow(p) {''',
'''  function wireSortHeaders(p, card) {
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
  }

  function focusRow(p) {''', "wirefn")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
