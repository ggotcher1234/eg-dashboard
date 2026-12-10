# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---------------- labels ----------------
sub('''  const ROLE_TAGS = [
    { field: "is_program_administrator", label: "Program Administrator", cls: " ppl-tag-pa" },
    { field: "is_program_finance",       label: "Finance" },
    { field: "is_contract_signer",       label: "Contract Signer" },
    { field: "include_on_cc",            label: "CC List" },
  ];''',
'''  // Greg (12/10/26): "we also need to explain what the cc list means, it's
  // confusing. it looks like everyone is cc'd."
  //
  // It did, because the label was a statement of fact about something that is
  // only a candidacy. From Greg's own note of 9/25/26 setting this up: the
  // Program Administrator is "always cc'd", and the CC tick is "all potential
  // cc candidates that is selectable by Rita when she assigns the team lead
  // on the application" -- nobody is copied by ticking it. "CC List" said the
  // opposite of that. "Can be copied in" says what it does.
  const ROLE_TAGS = [
    { field: "is_program_administrator", label: "Program Administrator", cls: " ppl-tag-pa",
      note: "Always copied on correspondence about your engagements. Only NCEG can change who this is." },
    { field: "is_program_finance",       label: "Finance",
      note: "Where invoices and billing questions go." },
    { field: "is_contract_signer",       label: "Contract Signer",
      note: "Signs the program agreement." },
    { field: "include_on_cc",            label: "Can be copied in",
      note: "Not copied on anything by ticking this \\u2014 it puts them on the list your NCEG Team Lead chooses from when an engagement starts." },
  ];

  // The three a Program Administrator may set. The Program Administrator flag
  // itself is not here: a Program has one PA and the Programs page clears the
  // others when a new one is ticked, so letting a PA tick somebody else would
  // be removing themselves the long way round -- the one thing Greg reserved
  // for Admins (12/10/26).
  const EDITABLE_ROLES = ROLE_TAGS.filter((t) => t.field !== "is_program_administrator");''', "tags")

# ---------------- edit row gains the tickboxes ----------------
sub('''          <div class="ppl-edit-actions">
            <button type="button" class="btn-sm btn-save" data-save="${escapeHtml(c.id)}">Save</button>
            <button type="button" class="btn-sm btn-cancel" data-cancel>Cancel</button>
          </div>
        </div>`;''',
'''          <div class="ppl-edit-actions">
            <button type="button" class="btn-sm btn-save" data-save="${escapeHtml(c.id)}">Save</button>
            <button type="button" class="btn-sm btn-cancel" data-cancel>Cancel</button>
          </div>
          <div class="ppl-edit-roles">
            ${EDITABLE_ROLES.map((t) => `
              <label class="ppl-check" title="${escapeHtml(t.note)}">
                <input type="checkbox" data-role="${t.field}" ${c[t.field] ? "checked" : ""} />
                <span>${escapeHtml(t.label)}</span>
              </label>`).join("")}
            ${c.is_program_administrator ? `
              <label class="ppl-check ppl-check-locked" title="Only NCEG can change who the Program Administrator is.">
                <input type="checkbox" checked disabled />
                <span>Program Administrator &mdash; NCEG changes this</span>
              </label>` : ""}
          </div>
        </div>`;''', "editrow")

# ---------------- CSS for the tickbox strip ----------------
sub('''  .ppl-add { margin-top: 14px; }''',
'''  .ppl-edit-roles {
    grid-column: 1 / -1; display: flex; gap: 14px; flex-wrap: wrap;
    padding: 4px 2px 2px; margin-top: -2px;
  }
  .ppl-check { display: flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--text); cursor: pointer; }
  .ppl-check input { width: auto; }
  .ppl-check-locked { color: var(--muted); cursor: default; }
  .ppl-add { margin-top: 14px; }''', "css")

# ---------------- send the flags ----------------
sub('''      : await sb.rpc("pa_update_contact", {
          p_id: editingPersonId, p_name: vals.name, p_title: vals.title || null,
          p_email: vals.email || null, p_phone: vals.phone || null });''',
'''      : await sb.rpc("pa_update_contact", {
          p_id: editingPersonId, p_name: vals.name, p_title: vals.title || null,
          p_email: vals.email || null, p_phone: vals.phone || null,
          p_is_contract_signer: vals.roles.is_contract_signer,
          p_is_program_finance: vals.roles.is_program_finance,
          p_include_on_cc: vals.roles.include_on_cc });''', "save")

sub('''    return { name: get("name"), title: get("title"), email: get("email"), phone: get("phone") };''',
'''    const roles = {};
    EDITABLE_ROLES.forEach((t) => {
      const el = card.querySelector(`.ppl-row input[data-role='${t.field}']`);
      roles[t.field] = el ? el.checked : false;
    });
    return { name: get("name"), title: get("title"), email: get("email"), phone: get("phone"), roles };''', "read")

# ---------------- the note under the list ----------------
sub('''          <p class="note">The grey labels are what NCEG has each person marked as, and only we can
             change those &mdash; they decide where approvals and invoices go. Everything else here
             is yours to edit.</p>''',
'''          <p class="note"><strong>Can be copied in</strong> does not copy anyone on anything. It marks
             who your NCEG Team Lead may choose from when an engagement starts &mdash; they pick per
             engagement. Your <strong>Program Administrator</strong> is always copied, and only NCEG
             can change who that is. <strong>Finance</strong> is where invoices go and
             <strong>Contract Signer</strong> signs the program agreement; both are yours to
             reassign. Click the pencil on any row to change them.</p>''', "note")

# ---------------- warn when removing a role holder ----------------
sub('''    const links = Number(person.cc_links || 0);
    const extra = links
      ? `\\n\\nThey are also on the contact list for ${links} engagement${links === 1 ? "" : "s"}, and will come off ${links === 1 ? "that one" : "those"} too.`
      : "";
    if (!confirm(`Remove ${person.name || "this person"} from ${p.name}?${extra}`)) return;''',
'''    const links = Number(person.cc_links || 0);
    const extra = links
      ? `\\n\\nThey are also on the contact list for ${links} engagement${links === 1 ? "" : "s"}, and will come off ${links === 1 ? "that one" : "those"} too.`
      : "";
    // Greg (12/10/26): "if they delete someone assigned as finance they
    // should be able to designate someone else." They can -- but nothing
    // stops them removing the holder first and forgetting, so the confirm
    // says which job is about to have nobody in it.
    const held = [
      person.is_program_finance ? "Finance" : null,
      person.is_contract_signer ? "Contract Signer" : null,
    ].filter(Boolean);
    const roleWarn = held.length
      ? `\\n\\nThey are your ${held.join(" and ")} contact. Nobody will hold that until you tick someone else.`
      : "";
    if (!confirm(`Remove ${person.name || "this person"} from ${p.name}?${roleWarn}${extra}`)) return;''', "confirm")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
