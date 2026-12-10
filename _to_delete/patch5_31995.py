# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---------------- CSS ----------------
sub('''  .note { font-size: 12.5px; color: var(--muted); margin-top: 10px; line-height: 1.55; }''',
'''  /* People. Greg (12/10/26): "i'm only concerned about the PA from each
     program being able to see their projects and edit their people... this
     was a static spreadsheet before that Chris updated once or twice a
     year." So: a list, an Add button, edit in place. No approval step, no
     request-a-change flow -- they update their own staff and that is that. */
  .ppl-row {
    display: grid; grid-template-columns: minmax(0,1.5fr) minmax(0,1.2fr) minmax(0,1.6fr) minmax(0,0.9fr) auto auto;
    gap: 12px; align-items: center; padding: 10px 0; border-top: 1px solid var(--border);
  }
  .ppl-row:first-child { border-top: none; }
  .ppl-head { font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); font-weight: 700; }
  .ppl-head.ppl-row { padding-bottom: 6px; border-bottom: 2px solid var(--border); border-top: none; }
  .ppl-name { font-weight: 600; color: var(--navy); overflow-wrap: anywhere; }
  .ppl-cell { font-size: 13px; overflow-wrap: anywhere; min-width: 0; }
  .ppl-cell a { color: var(--navy-light); }
  .ppl-muted { color: var(--muted); }
  /* What NCEG has this person marked as. Shown because it explains why
     somebody is getting copied on things; not editable here -- those flags
     decide who approvals and invoicing go to. */
  .ppl-tags { display: flex; gap: 4px; flex-wrap: wrap; }
  .ppl-tag { font-size: 10px; font-weight: 700; letter-spacing: 0.3px; padding: 2px 7px; border-radius: 999px; background: #eef1f4; color: var(--navy-light); white-space: nowrap; }
  .ppl-tag-pa { background: #e7eee0; color: var(--accent-dark); }
  .ppl-btn { background: none; color: var(--muted); font-size: 13px; padding: 5px 7px; border-radius: 5px; line-height: 1; }
  .ppl-btn:hover { background: #eef1f4; color: var(--navy); }
  .ppl-btn-del:hover { background: #fdf2f1; color: var(--danger); }
  .ppl-btn:disabled { opacity: 0.35; cursor: default; }
  .ppl-btn:disabled:hover { background: none; color: var(--muted); }
  .ppl-row input {
    width: 100%; font-family: inherit; font-size: 13px; padding: 6px 8px;
    border: 1px solid var(--border); border-radius: 6px; background: #fff; color: var(--text);
  }
  .ppl-row input:focus { outline: none; border-color: var(--navy-light); }
  .ppl-edit-actions { display: flex; gap: 6px; grid-column: span 2; justify-content: flex-end; }
  .btn-sm { font-size: 12px; padding: 6px 12px; border-radius: 6px; font-weight: 600; }
  .btn-save { background: var(--accent); color: #fff; }
  .btn-save:hover { background: var(--accent-dark); }
  .btn-cancel { background: #fff; border: 1px solid var(--border); color: var(--navy); }
  .btn-cancel:hover { background: #eef1f4; }
  .ppl-add { margin-top: 14px; }
  /* 8 of the 139 partner contacts across all programs have no email, and
     Rita has already been caught out by one. Said on the row so it gets
     fixed without anyone having to ask. */
  .ppl-gap { font-size: 11.5px; color: var(--amber); }
  @media (max-width: 720px) {
    .ppl-row { grid-template-columns: 1fr auto; gap: 6px 10px; }
    .ppl-head { display: none; }
    .ppl-row > .ppl-cell { grid-column: 1; }
    .ppl-edit-actions { grid-column: 1 / -1; justify-content: flex-start; }
  }

  .note { font-size: 12.5px; color: var(--muted); margin-top: 10px; line-height: 1.55; }''', "css")

# ---------------- renderer ----------------
sub('''  function renderPrograms(programs) {
    const host = $("programs");''',
'''  // Only one row is ever open for editing, anywhere on the page. "new" means
  // the blank row the Add button puts at the bottom.
  let editingPersonId = null;

  const ROLE_TAGS = [
    { field: "is_program_administrator", label: "Program Administrator", cls: " ppl-tag-pa" },
    { field: "is_program_finance",       label: "Finance" },
    { field: "is_contract_signer",       label: "Contract Signer" },
    { field: "include_on_cc",            label: "CC List" },
  ];

  function personRowHtml(c) {
    if (editingPersonId === c.id) {
      return `
        <div class="ppl-row" data-person="${escapeHtml(c.id)}">
          <div class="ppl-cell"><input type="text" data-f="name"  value="${escapeHtml(c.name || "")}" placeholder="Name" aria-label="Name" /></div>
          <div class="ppl-cell"><input type="text" data-f="title" value="${escapeHtml(c.title || "")}" placeholder="Title" aria-label="Title" /></div>
          <div class="ppl-cell"><input type="email" data-f="email" value="${escapeHtml(c.email || "")}" placeholder="Email" aria-label="Email" /></div>
          <div class="ppl-cell"><input type="text" data-f="phone" value="${escapeHtml(c.phone || "")}" placeholder="Phone" aria-label="Phone" /></div>
          <div class="ppl-edit-actions">
            <button type="button" class="btn-sm btn-save" data-save="${escapeHtml(c.id)}">Save</button>
            <button type="button" class="btn-sm btn-cancel" data-cancel>Cancel</button>
          </div>
        </div>`;
    }
    const tags = ROLE_TAGS.filter((t) => c[t.field])
      .map((t) => `<span class="ppl-tag${t.cls || ""}">${escapeHtml(t.label)}</span>`).join("");
    const email = c.email
      ? `<a href="mailto:${escapeHtml(c.email)}">${escapeHtml(c.email)}</a>`
      : `<span class="ppl-gap">No email on file</span>`;
    return `
        <div class="ppl-row" data-person="${escapeHtml(c.id)}">
          <div class="ppl-cell ppl-name">${escapeHtml(c.name || "(no name)")}</div>
          <div class="ppl-cell ${c.title ? "" : "ppl-muted"}">${escapeHtml(c.title || "\\u2014")}</div>
          <div class="ppl-cell">${email}</div>
          <div class="ppl-cell ${c.phone ? "" : "ppl-muted"}">${escapeHtml(c.phone || "\\u2014")}</div>
          <div class="ppl-tags">${tags}</div>
          <div>
            <button type="button" class="ppl-btn" data-edit="${escapeHtml(c.id)}" title="Edit this person" aria-label="Edit ${escapeHtml(c.name || "this person")}">&#9998;</button>
            <button type="button" class="ppl-btn ppl-btn-del" data-remove="${escapeHtml(c.id)}"
                    ${c.is_me ? "disabled title=\\"You cannot remove yourself\\"" : `title="Remove this person"`}
                    aria-label="Remove ${escapeHtml(c.name || "this person")}">&times;</button>
          </div>
        </div>`;
  }

  function peopleHtml(p) {
    const people = p.people || [];
    const newRow = editingPersonId === "new" ? personRowHtml({ id: "new" }) : "";
    const rows = people.length || newRow
      ? `<div class="ppl-head ppl-row"><span>Name</span><span>Title</span><span>Email</span><span>Phone</span><span></span><span></span></div>`
        + people.map(personRowHtml).join("") + newRow
      : `<p class="empty">Nobody on file yet.</p>`;
    return `
          <h2>People at ${escapeHtml(p.name)}</h2>
          <p class="hint">Your own staff list, as NCEG has it. Keep it current and your team gets
             the right people on everything we send &mdash; approvals, scheduling and research.</p>
          ${rows}
          <div class="ppl-add">
            <button type="button" class="btn-primary" data-add-person="${escapeHtml(p.id)}"
                    ${editingPersonId ? "disabled" : ""}>+ Add person</button>
          </div>
          <p class="note">The grey labels are what NCEG has each person marked as, and only we can
             change those &mdash; they decide where approvals and invoices go. Everything else here
             is yours to edit.</p>`;
  }

  function refreshPeople(p) {
    const card = document.querySelector(`[data-people="${p.id}"]`);
    if (!card) return;
    card.innerHTML = peopleHtml(p);
    wirePeople(p);
  }

  async function reloadPeople(p) {
    // Re-asks for the whole view and lifts just this program's people out of
    // it. One call, and it cannot drift from what the page would show on a
    // fresh load.
    const { data, error } = await sb.rpc("get_program_admin_view", { p_code: p.code || null });
    if (error) { showBanner("Saved, but the list didn't refresh: " + error.message, "error"); return; }
    const row = Array.isArray(data) ? data[0] : data;
    const fresh = ((row && row.programs) || []).find((x) => x.id === p.id);
    if (fresh) p.people = fresh.people || [];
    refreshPeople(p);
  }

  function wirePeople(p) {
    const card = document.querySelector(`[data-people="${p.id}"]`);
    if (!card) return;

    const addBtn = card.querySelector("[data-add-person]");
    if (addBtn) addBtn.addEventListener("click", () => { editingPersonId = "new"; refreshPeople(p); focusRow(p); });

    card.querySelectorAll("[data-edit]").forEach((b) => b.addEventListener("click", () => {
      editingPersonId = b.dataset.edit; refreshPeople(p); focusRow(p);
    }));
    const cancel = card.querySelector("[data-cancel]");
    if (cancel) cancel.addEventListener("click", () => { editingPersonId = null; refreshPeople(p); });

    const saveBtn = card.querySelector("[data-save]");
    if (saveBtn) {
      const run = () => savePerson(p, saveBtn);
      saveBtn.addEventListener("click", run);
      card.querySelectorAll(".ppl-row input").forEach((inp) => {
        inp.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter") { ev.preventDefault(); run(); }
          if (ev.key === "Escape") { ev.preventDefault(); editingPersonId = null; refreshPeople(p); }
        });
      });
    }

    card.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", () => removePerson(p, b)));
  }

  function focusRow(p) {
    const card = document.querySelector(`[data-people="${p.id}"]`);
    const first = card && card.querySelector(".ppl-row input[data-f='name']");
    if (first) { first.focus(); first.select(); }
  }

  function readRow(p) {
    const card = document.querySelector(`[data-people="${p.id}"]`);
    const row = card && card.querySelector(".ppl-row input[data-f='name']");
    if (!row) return null;
    const get = (f) => {
      const el = card.querySelector(`.ppl-row input[data-f='${f}']`);
      return el ? el.value.trim() : "";
    };
    return { name: get("name"), title: get("title"), email: get("email"), phone: get("phone") };
  }

  async function savePerson(p, btn) {
    const vals = readRow(p);
    if (!vals) return;
    if (!vals.name) { showBanner("Give this person a name.", "error"); focusRow(p); return; }
    const was = btn.textContent;
    btn.disabled = true; btn.textContent = "Saving\\u2026";
    const isNew = editingPersonId === "new";
    const { error } = isNew
      ? await sb.rpc("pa_add_contact", {
          p_partner: p.id, p_name: vals.name, p_title: vals.title || null,
          p_email: vals.email || null, p_phone: vals.phone || null })
      : await sb.rpc("pa_update_contact", {
          p_id: editingPersonId, p_name: vals.name, p_title: vals.title || null,
          p_email: vals.email || null, p_phone: vals.phone || null });
    if (error) {
      btn.disabled = false; btn.textContent = was;
      showBanner(error.message || "That didn't save.", "error");
      return;
    }
    editingPersonId = null;
    await reloadPeople(p);
    showBanner(isNew ? `${vals.name} added.` : "Saved.", "success");
  }

  async function removePerson(p, btn) {
    const person = (p.people || []).find((x) => x.id === btn.dataset.remove);
    if (!person) return;
    // Removing a contact cascades off every engagement CC list they are on.
    // That is what already happens when NCEG removes somebody, but a Program
    // Administrator has no way to know it, so the confirm says the number.
    const links = Number(person.cc_links || 0);
    const extra = links
      ? `\\n\\nThey are also on the contact list for ${links} engagement${links === 1 ? "" : "s"}, and will come off ${links === 1 ? "that one" : "those"} too.`
      : "";
    if (!confirm(`Remove ${person.name || "this person"} from ${p.name}?${extra}`)) return;
    btn.disabled = true;
    const { error } = await sb.rpc("pa_delete_contact", { p_id: person.id });
    if (error) {
      btn.disabled = false;
      showBanner(error.message || "That didn't go through.", "error");
      return;
    }
    await reloadPeople(p);
    showBanner(`${person.name || "They"} removed.`, "success");
  }

  function renderPrograms(programs) {
    const host = $("programs");''', "renderer")

# ---------------- the card in the markup ----------------
sub('''          <p class="note">Allotted is what the team has set aside for that engagement; Used is what
             has been logged against it so far. Hours are logged as the work happens, so Used can
             move during the month.</p>
        </div>`;
    }).join("");''',
'''          <p class="note">Allotted is what the team has set aside for that engagement; Used is what
             has been logged against it so far. Hours are logged as the work happens, so Used can
             move during the month.</p>
        </div>

        <div class="card" data-people="${escapeHtml(p.id)}">${peopleHtml(p)}</div>`;
    }).join("");''', "card")

sub('''      card.querySelectorAll("th.sortable").forEach((th) => {''',
'''      wirePeople(p);

      card.querySelectorAll("th.sortable").forEach((th) => {''', "wire")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
