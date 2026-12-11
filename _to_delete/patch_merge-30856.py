# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

def sub(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit("ANCHOR %s matched %d" % (label, n))
    s = s.replace(old, new)

# ---------------------------------------------------------------- markup
sub(u'''            <div class="wizard-subcard">
              <div class="subcard-title">Copied on Correspondence</div>
              <div id="engagement-cc-section"><div class="field-hint">Loading&hellip;</div></div>
            </div>

            <div class="wizard-subcard">
              <div class="subcard-title">Team Members</div>
              <span class="accordion-count" id="team-count" style="display:inline-block; margin-bottom:10px;"></span>
              <div id="team-list"></div>
              <div style="margin-top:18px; padding-top:14px; border-top:1px solid #f0f2f4;">
                <div style="font-size:13.5px; font-weight:600; margin-bottom:4px;">Economic Development Partner Contacts</div>
                <div id="partner-contacts-section"><div class="field-hint">Loading…</div></div>
              </div>
            </div>''',
u'''            <div class="wizard-subcard">
              <div class="subcard-title">Team Members</div>
              <span class="accordion-count" id="team-count" style="display:inline-block; margin-bottom:10px;"></span>
              <div id="team-list"></div>
            </div>

            <!-- Greg (12/11/26): one section, not two. See the loader for why.
                 Kept at the bottom of this step because that is where Greg
                 goes looking for it: "Under the Company Info tab 'Contacts'
                 at the bottom is a duplicate of Rita's List". -->
            <div class="wizard-subcard">
              <div class="subcard-title">Program Contacts</div>
              <div id="program-contacts-section"><div class="field-hint">Loading&hellip;</div></div>
            </div>''', "markup")

sub(u'''    await loadPartnerContactsSection();
    await loadEngagementCcSection();''',
u'''    await loadProgramContactsSection();''', "boot")

# ---------------------------------------------------------------- JS
i = s.index(u"  // ---------- Economic Development Partner Contacts (Team Members section) ----------")
j = s.index(u"  // Competitors/Top Customers column-header row, shared by the header")

sub(s[i:j], u'''  // Who's on this engagement from the Program -- one tick, both flags.
  //
  // Greg (12/11/26): "they really are the same thing. ticking someone on
  // Rita's list should add them to the team and ensure they are cc'd on all
  // engagement correspondence."
  //
  // This was two sections over one table: on_cc_list (copied on this
  // engagement's mail, ticked at the end of the Application -- Chris calls
  // it "Rita's List") and on_client_team (shows on the client's own
  // dashboard as part of their Economic Gardening team). They were kept
  // apart as neighbouring but separate decisions.
  //
  // Nobody ever made them separately. Of 37 rows across 29 engagements
  // before 210, not one had both flags; 34 were CC only, and the team flag
  // had been set by hand on exactly one engagement in the life of the
  // table. The one person who found that second switch produced a Program
  // Administrator on a client's team list who wasn't copied on that
  // client's mail -- which is the whole argument against keeping two.
  //
  // 210 reconciled the rows and changed accept_client_application() to set
  // both. The two columns stay because 173's public-view SQL reads
  // on_client_team by name; they just move together now.
  async function setProgramContactPicked(partnerContactId, picked) {
    if (picked) {
      return sb.from("client_partner_contacts").upsert(
        { client_id: currentClient.id, partner_contact_id: partnerContactId, on_cc_list: true, on_client_team: true },
        { onConflict: "client_id,partner_contact_id" }
      );
    }
    // Clear rather than delete: the row is the record of the decision, and
    // deleting it would lose the fact that somebody took this person off
    // on purpose. Two rows on Chestnut Ridge are exactly that.
    return sb.from("client_partner_contacts").update({ on_cc_list: false, on_client_team: false })
      .eq("client_id", currentClient.id).eq("partner_contact_id", partnerContactId);
  }

  // Editable by anyone assigned to the engagement, not just Rita -- a Team
  // Lead can correct their own list without waiting on her. And because
  // the picker reads the Program's live contact list, somebody a Program
  // Administrator adds to their own staff is here the moment they add them,
  // with no step in between.
  async function loadProgramContactsSection() {
    const container = $("program-contacts-section");
    if (!container) return;

    if (!currentClient.econ_dev_company_id) {
      container.innerHTML = `<div class="field-hint">No Program is assigned to this engagement, so there are no contacts to choose from.</div>`;
      return;
    }

    const [{ data: partner }, { data: contacts, error: contactsErr }, { data: picks, error: pickErr }] = await Promise.all([
      sb.from("econ_dev_companies").select("name").eq("id", currentClient.econ_dev_company_id).single(),
      sb.from("econ_dev_partner_contacts").select("*").eq("partner_id", currentClient.econ_dev_company_id).eq("active", true).order("sort_order").order("created_at"),
      // Either flag counts as picked. They move together now, but a row
      // written by some path that predates 210 shouldn't render as unticked
      // and quietly invite someone to "fix" it by ticking it off.
      sb.from("client_partner_contacts").select("partner_contact_id, on_cc_list, on_client_team")
        .eq("client_id", currentClient.id).or("on_cc_list.eq.true,on_client_team.eq.true"),
    ]);

    if (contactsErr || pickErr) {
      container.innerHTML = `<div class="field-hint">Couldn't load the Program's contacts: ${escapeHtml((contactsErr || pickErr).message)}</div>`;
      return;
    }

    const pickedIds = new Set((picks || []).map((r) => r.partner_contact_id));
    const named = (contacts || []).filter((c) => (c.name || "").trim());

    if (!named.length) {
      container.innerHTML = `<div class="field-hint">No contacts on file for ${escapeHtml(partner ? partner.name : "this Program")} yet. Add them from the <a href="econ_dev_partners_admin.html" target="_blank">Programs</a> page.</div>`;
      return;
    }

    // Program Administrators first -- they're who this list is normally
    // drawn from, and the accept screen offers them first too.
    const ordered = named.slice()
      .sort((a, b) => (b.is_program_administrator ? 1 : 0) - (a.is_program_administrator ? 1 : 0));

    // Program Administrators are ticked and locked, exactly as on the
    // Application: "PA will always be copied on all customer
    // correspondence" (Greg, 9/25/26). Locked only when they're actually on
    // the list -- an engagement accepted before their flag was set would
    // otherwise show a tick for something not stored, with no way to
    // correct it from here.
    const pas = ordered.filter((c) => c.is_program_administrator);
    const note = (pas.length
      ? `${pas.length === 1 ? "The Program Administrator is" : "Program Administrators are"} included automatically.`
      : `No Program Administrator is set for ${escapeHtml(partner ? partner.name : "this Program")}, so nobody is included automatically.`)
      + ` Ticking someone copies them on this engagement's correspondence and puts them on the client's team list. Same list as the one at the end of the Application.`;

    renderContactPicker(container, {
      contacts: ordered,
      pickedIds,
      write: setProgramContactPicked,
      emptyText: "Nobody from this Program is on this engagement yet",
      failText: "Couldn't save that change",
      noteHtml: `<div class="cpick-note">${note}</div>`,
      isLocked: (c) => c.is_program_administrator && pickedIds.has(c.id),
    });
  }

''', "js")

# ------------------------------------------------- helper: write callback
sub(u'''    const { contacts, pickedIds, flag, emptyText, failText, noteHtml, isLocked } = opts;''',
u'''    const { contacts, pickedIds, write, emptyText, failText, noteHtml, isLocked } = opts;''', "opts")

sub(u'''        const { error } = await setPartnerContactFlag(box.dataset.pickId, flag, want);''',
u'''        const { error } = await write(box.dataset.pickId, want);''', "write")

# the picker header and preamble no longer describe two sections
sub(u"  // ---------- One tickbox picker, shared by both contact lists ----------",
    u"  // ---------- The tickbox picker ----------", "pickhead")

sub(u"""  // Replaces the chosen-list-plus-select-plus-Add control both sections had,
  // whose height grew with the number of people picked. Both get the same
  // new control on purpose -- they answer neighbouring questions and, per
  // the note below, shouldn't look like two different features. Changing
  // one and not the other would have made them exactly that.""",
u"""  // Replaces the chosen-list-plus-select-plus-Add control this had, whose
  // height grew with the number of people picked.
  //
  // Written as a shared helper when it served two sections. 210 merged them
  // into one, and it stays general -- it takes a write callback rather than
  // a column name -- because the next list of people to tick will want the
  // same control, not a copy of it.""", "preamble")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
