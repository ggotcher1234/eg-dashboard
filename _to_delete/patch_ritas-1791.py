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

# --- CSS: the "always copied" tag, matching the Application's cc-tag ---
sub(u'''  .cpick-name em { font-style: normal; font-weight: 500; font-size: 11.5px; color: var(--accent); }''',
u'''  .cpick-name em { font-style: normal; font-weight: 500; font-size: 11.5px; color: var(--accent); }
  .cpick-tag {
    display: inline-block; margin-left: 5px; padding: 1px 6px; border-radius: 9px;
    background: #eef1ea; color: var(--accent); font-size: 10.5px; font-weight: 600;
    text-transform: uppercase; letter-spacing: .03em; vertical-align: 1px;
  }
  .cpick-row-locked { cursor: default; }
  .cpick-row-locked:hover { background: transparent; }
  .cpick-note { font-size: 12px; color: var(--muted); margin-bottom: 7px; }''', "css-tag")

# --- helper: locked rows + a note above the control ---
sub(u'''    const { contacts, pickedIds, flag, emptyText, failText } = opts;''',
u'''    const { contacts, pickedIds, flag, emptyText, failText, noteHtml, isLocked } = opts;
    const locked = (c) => (typeof isLocked === "function" ? isLocked(c) : false);''', "opts")

sub(u'''    container.innerHTML = `
      <div class="cpick">''',
u'''    container.innerHTML = `
      ${noteHtml || ""}
      <div class="cpick">''', "note")

sub(u'''            <label class="cpick-row">
              <input type="checkbox" data-pick-id="${c.id}" ${pickedIds.has(c.id) ? "checked" : ""} />
              <span class="cpick-name">${escapeHtml(c.name)}${c.is_program_administrator ? " <em>Program Administrator</em>" : ""}</span>''',
u'''            <label class="cpick-row${locked(c) ? " cpick-row-locked" : ""}">
              <input type="checkbox" data-pick-id="${c.id}" ${pickedIds.has(c.id) ? "checked" : ""}${locked(c) ? " disabled" : ""} />
              <span class="cpick-name">${escapeHtml(c.name)}${locked(c) ? ` <span class="cpick-tag">always copied</span>` : c.is_program_administrator ? " <em>Program Administrator</em>" : ""}</span>''', "row")

# --- CC section: lock the PA, and say what this list is ---
sub(u'''    renderContactPicker(container, {
      contacts: ordered,
      pickedIds,
      flag: "on_cc_list",
      emptyText: "Nobody is copied on this engagement yet",
      failText: "Couldn't change the CC list",
    });''',
u'''    // The same list Rita ticks at the end of the Application, over the same
    // flag, kept here so somebody can be added after the fact -- a Program
    // tells us later that another person should be copied, or the PA adds
    // a new face to their own staff and wants her on an engagement. Whoever
    // is on the Program is in here the moment they're added, with no step
    // in between. Chris calls it "Rita's List"; it isn't a formal name, so
    // the heading stays plain, but the note below says where else it lives
    // so nobody hunts for a second copy of it.
    //
    // Program Administrators are ticked and locked, exactly as on the
    // Application: "PA will always be copied on all customer
    // correspondence" (Greg, 9/25/26). Locked only when they're actually on
    // the list -- an engagement accepted before their flag was set would
    // otherwise show a PA ticked who isn't stored as copied, and nobody
    // could fix it from here.
    const pas = ordered.filter((c) => c.is_program_administrator);
    const note = pas.length
      ? `${pas.length === 1 ? "The Program Administrator is" : "Program Administrators are"} copied automatically. Tick anyone else this engagement concerns \\u2014 this is the same list as the one at the end of the Application.`
      : `No Program Administrator is set for ${escapeHtml(partner ? partner.name : "this Program")}, so nobody is copied automatically. Tick whoever this engagement concerns \\u2014 this is the same list as the one at the end of the Application.`;

    renderContactPicker(container, {
      contacts: ordered,
      pickedIds,
      flag: "on_cc_list",
      emptyText: "Nobody is copied on this engagement yet",
      failText: "Couldn't change the CC list",
      noteHtml: `<div class="cpick-note">${note}</div>`,
      isLocked: (c) => c.is_program_administrator && pickedIds.has(c.id),
    });''', "cc")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
