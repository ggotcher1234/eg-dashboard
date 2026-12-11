# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
DASH = u"—"
MID  = u"·"

def sub(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit("ANCHOR %s matched %d times" % (label, n))
    s = s.replace(old, new)

# ----------------------------------------------------------------- CSS
sub(u'''  .contact-scroll-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }
''',
u'''  .contact-scroll-wrap { overflow-x: auto; -webkit-overflow-scrolling: touch; }

  /* Greg (12/11/26): "we want the entire picklist for the program available
     here since all can now be copied. make it a dropdown list so it doesnt
     take up too much space and instead of add buttons use tickboxes to
     select additional cc people."
     One row at rest whatever the headcount, with every contact on the
     Program inside it. The panel is in flow rather than absolutely
     positioned: this page runs in an iframe pane inside the wizard, and an
     overlay here is one ancestor overflow rule away from being clipped
     with no error. Opening pushes the rest of the step down, which a form
     can afford. */
  .cpick { position: relative; }
  .cpick-toggle {
    width: 100%; display: flex; align-items: center; gap: 8px;
    padding: 8px 10px; background: #fff; color: var(--text);
    border: 1px solid var(--border); border-radius: 6px;
    font-family: inherit; font-size: 13.5px; text-align: left; cursor: pointer;
  }
  .cpick-toggle:hover { border-color: var(--accent); }
  .cpick-toggle:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
  .cpick-summary { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .cpick-summary.is-empty { color: var(--muted); }
  .cpick-count {
    flex: none; padding: 1px 7px; border-radius: 10px;
    background: var(--accent); color: #fff; font-size: 11.5px; font-weight: 600;
  }
  .cpick-caret { flex: none; color: var(--muted); font-size: 10px; }
  .cpick.is-open .cpick-caret { transform: rotate(180deg); }
  .cpick-panel {
    margin-top: 4px; max-height: 232px; overflow-y: auto;
    background: #fff; border: 1px solid var(--border); border-radius: 6px;
  }
  .cpick-row {
    display: grid; grid-template-columns: 16px 1fr; column-gap: 9px;
    padding: 7px 10px; cursor: pointer;
  }
  .cpick-row + .cpick-row { border-top: 1px solid #f0f2f4; }
  .cpick-row:hover { background: #f6f8f5; }
  .cpick-row input { margin: 0; grid-row: 1 / span 2; align-self: center; }
  .cpick-name { grid-column: 2; font-size: 13.5px; font-weight: 600; }
  .cpick-name em { font-style: normal; font-weight: 500; font-size: 11.5px; color: var(--accent); }
  .cpick-meta { grid-column: 2; font-size: 11.5px; color: var(--muted); }
''', "css")

# ----------------------------------------------------------------- helper
sub(u'''  // ---------- Economic Development Partner Contacts (Team Members section) ----------''',
u'''  // ---------- One tickbox picker, shared by both contact lists ----------
  // Greg (12/11/26): "we want the entire picklist for the program available
  // here since all can now be copied. make it a dropdown list so it doesnt
  // take up too much space and instead of add buttons use tickboxes to
  // select additional cc people."
  //
  // Replaces the chosen-list-plus-select-plus-Add control both sections had,
  // whose height grew with the number of people picked. Both get the same
  // new control on purpose -- they answer neighbouring questions and, per
  // the note below, shouldn't look like two different features. Changing
  // one and not the other would have made them exactly that.
  //
  // Ticks save one at a time and do NOT re-render the section: a reload
  // would shut the panel, and nobody ticks only one name.
  function renderContactPicker(container, opts) {
    const { contacts, pickedIds, flag, emptyText, failText } = opts;
    const pickedList = () => contacts.filter((c) => pickedIds.has(c.id));
    const summaryText = () => {
      const names = pickedList().map((c) => c.name);
      return names.length ? names.join(", ") : emptyText;
    };

    container.innerHTML = `
      <div class="cpick">
        <button type="button" class="cpick-toggle" aria-expanded="false">
          <span class="cpick-summary${pickedList().length ? "" : " is-empty"}">${escapeHtml(summaryText())}</span>
          <span class="cpick-count${pickedList().length ? "" : " hidden"}">${pickedList().length}</span>
          <span class="cpick-caret">&#9662;</span>
        </button>
        <div class="cpick-panel hidden">
          ${contacts.map((c) => `
            <label class="cpick-row">
              <input type="checkbox" data-pick-id="${c.id}" ${pickedIds.has(c.id) ? "checked" : ""} />
              <span class="cpick-name">${escapeHtml(c.name)}${c.is_program_administrator ? " <em>Program Administrator</em>" : ""}</span>
              <span class="cpick-meta">${[c.title, c.email, c.phone].filter(Boolean).map(escapeHtml).join(" MIDDOT ") || "No email on file"}</span>
            </label>`).join("")}
        </div>
      </div>`;

    const root = container.querySelector(".cpick");
    const toggle = root.querySelector(".cpick-toggle");
    const panel = root.querySelector(".cpick-panel");

    function refreshSummary() {
      const n = pickedList().length;
      const sum = root.querySelector(".cpick-summary");
      sum.textContent = summaryText();
      sum.classList.toggle("is-empty", n === 0);
      const badge = root.querySelector(".cpick-count");
      badge.textContent = n;
      badge.classList.toggle("hidden", n === 0);
    }

    function setOpen(open) {
      panel.classList.toggle("hidden", !open);
      root.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    }

    toggle.addEventListener("click", () => setOpen(panel.classList.contains("hidden")));
    // Clicking away just shuts it; every tick has already saved itself.
    document.addEventListener("click", (e) => { if (!root.contains(e.target)) setOpen(false); });
    root.addEventListener("keydown", (e) => { if (e.key === "Escape") { setOpen(false); toggle.focus(); } });

    root.querySelectorAll("[data-pick-id]").forEach((box) => {
      box.addEventListener("change", async () => {
        const want = box.checked;
        box.disabled = true;
        const { error } = await setPartnerContactFlag(box.dataset.pickId, flag, want);
        box.disabled = false;
        if (error) {
          // Put the tick back where it was. What's on screen has to match
          // what's stored, or the next person to open this reads a lie.
          box.checked = !want;
          showBanner(failText + ": " + error.message, "error");
          return;
        }
        if (want) pickedIds.add(box.dataset.pickId); else pickedIds.delete(box.dataset.pickId);
        refreshSummary();
      });
    });
  }

  // ---------- Economic Development Partner Contacts (Team Members section) ----------'''.replace("MIDDOT", MID), "helper")

# ----------------------------------------------------------------- CC section
old_cc = u'''    const picked = named.filter((c) => pickedIds.has(c.id));
    // Program Administrators first in the picker -- they're who this list is
    // normally drawn from, and the accept screen offers them first too.
    const available = named.filter((c) => !pickedIds.has(c.id))
      .sort((a, b) => (b.is_program_administrator ? 1 : 0) - (a.is_program_administrator ? 1 : 0));
'''
i = s.index(old_cc)
j = s.index(u'''  async function loadPartnerContactsSection() {''')
sub(s[i:j], u'''    // Program Administrators first -- they're who this list is normally
    // drawn from, and the accept screen offers them first too.
    const ordered = named.slice()
      .sort((a, b) => (b.is_program_administrator ? 1 : 0) - (a.is_program_administrator ? 1 : 0));

    renderContactPicker(container, {
      contacts: ordered,
      pickedIds,
      flag: "on_cc_list",
      emptyText: "Nobody is copied on this engagement yet",
      failText: "Couldn't change the CC list",
    });
  }

''', "cc-body")

# ----------------------------------------------------------------- partner section
old_pc_start = u'''    const selectedContacts = contacts.filter((c) => selectedIds.has(c.id));
    const availableContacts = contacts.filter((c) => !selectedIds.has(c.id));
'''
i = s.index(old_pc_start)
j = s.index(u'''  // Competitors/Top Customers column-header row, shared by the header''')
sub(s[i:j], u'''    const named = contacts.filter((c) => (c.name || "").trim());
    if (!named.length) {
      container.innerHTML = `<div class="field-hint">No named contacts on file for ${escapeHtml(partner ? partner.name : "this partner")} yet. Add them from the <a href="econ_dev_partners_admin.html" target="_blank">Programs</a> page.</div>`;
      return;
    }

    // Same control as the CC picker above, on purpose. Different question
    // though: ticked here means the person shows on the client's own
    // dashboard team list, not that they're copied on correspondence.
    renderContactPicker(container, {
      contacts: named,
      pickedIds: selectedIds,
      flag: "on_client_team",
      emptyText: "Nobody from this Program is on the client's team list yet",
      failText: "Couldn't change the team list",
    });
  }

''', "pc-body")

io.open(p, "w", encoding="utf-8").write(s)
print("patched ok")
