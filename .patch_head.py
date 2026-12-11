# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

def span(a, b):
    i = s.index(a); j = s.index(b)
    return s[i:j]

def sub(old, new, label):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit("ANCHOR %s matched %d" % (label, n))
    s = s.replace(old, new)

# ------------------------------------------------------------------ CSS
old_css = span(u"  .cpick { position: relative; }", u"  /* Greg (9/6/26): \"hide the dropdowns") if False else None
start = s.index(u"  .cpick { position: relative; }")
end   = s.index(u"\n", s.index(u"  .cpick-meta { grid-column: 2;")) + 1
sub(s[start:end], u'''  /* Greg (12/11/26): "the company info heading should say Copy on
     Correspondence and have square checkboxes that can be checked just like
     the ones on the application. it should roll up under the heading until
     you click the heading and it roles down to show the checkboxes."
     The rows below are the Application's .cc-row geometry and accent colour,
     copied rather than approximated: this IS that list, and the two reading
     differently is what sent people hunting for a second copy of it. */
  .cpick-head {
    display: flex; align-items: center; gap: 8px; width: 100%;
    margin: 0 0 10px; padding: 0; border: 0; background: none; cursor: pointer;
    font-family: inherit; font-size: 11px; font-weight: 700; text-align: left;
    text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted);
  }
  .cpick-head:hover { color: var(--text); }
  .cpick-head:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; border-radius: 3px; }
  .cpick-head-label { flex: none; }
  .cpick-head-rule { flex: 1; height: 1px; background: var(--border); }
  .cpick-count {
    flex: none; padding: 1px 7px; border-radius: 999px;
    background: var(--navy); color: #fff;
    font-size: 10px; font-weight: 700; letter-spacing: 0;
  }
  .cpick-caret { flex: none; font-size: 9px; transition: transform .12s ease; }
  .cpick-head[aria-expanded="true"] .cpick-caret { transform: rotate(180deg); }
  .cpick-note { font-size: 12px; color: var(--muted); margin: 0 0 8px; }
  .cpick-list { display: flex; flex-direction: column; gap: 2px; }
  .cpick-row {
    display: grid; grid-template-columns: 18px minmax(0, 1fr) minmax(0, 1.4fr);
    align-items: center; gap: 10px; padding: 6px 8px; border-radius: 6px; cursor: pointer;
  }
  .cpick-row:hover { background: #f6f8f5; }
  /* The Program Administrator row: on, and not yours to turn off. Held apart
     from the choices rather than looking like one of them (Greg, 9/25/26). */
  .cpick-row-locked { background: #eef3f8; }
  .cpick-row-locked:hover { background: #eef3f8; cursor: default; }
  .cpick-row input { margin: 0; width: auto; accent-color: var(--navy); }
  .cpick-row input:disabled { cursor: not-allowed; }
  .cpick-name { font-size: 13px; font-weight: 600; color: var(--text); }
  .cpick-tag {
    display: inline-block; margin-left: 7px; padding: 1px 7px; border-radius: 999px;
    background: #dbe6f0; color: var(--navy); font-size: 10px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.4px; vertical-align: middle;
  }
  .cpick-meta { font-size: 12px; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  @media (max-width: 640px) {
    .cpick-row { grid-template-columns: 18px minmax(0, 1fr); }
    .cpick-meta { grid-column: 2; }
  }
''', "css")

# ------------------------------------------------------------------ JS
start = s.index(u"  // ---------- The tickbox picker ----------")
end   = s.index(u"  // Who's on this engagement from the Program")
sub(s[start:end], u'''  // ---------- The tickbox picker ----------
  // Greg (12/11/26): "it should roll up under the heading until you click
  // the heading and it roles down to show the checkboxes."
  //
  // So the heading IS the control -- no separate toggle row underneath it,
  // which would have been a second thing to click for the same job. Closed
  // is one line; the count stays on the heading so you can see somebody is
  // on the list without opening it.
  //
  // Rows are the Application's, down to the navy accent colour and the
  // three-column grid: Greg asked for checkboxes "just like the ones on the
  // application" because this is literally that list, and the two reading
  // differently is what had people looking for a second copy of it.
  //
  // Ticks save one at a time and do NOT re-render: a reload would roll the
  // panel back up, and nobody ticks only one name.
  function renderContactPicker(container, opts) {
    const { heading, contacts, pickedIds, write, failText, noteHtml, isLocked } = opts;
    const locked = (c) => (typeof isLocked === "function" ? isLocked(c) : false);
    const countPicked = () => contacts.filter((c) => pickedIds.has(c.id)).length;

    container.innerHTML = `
      <button type="button" class="cpick-head" aria-expanded="false">
        <span class="cpick-head-label">${escapeHtml(heading)}</span>
        <span class="cpick-count${countPicked() ? "" : " hidden"}">${countPicked()}</span>
        <span class="cpick-head-rule"></span>
        <span class="cpick-caret">&#9662;</span>
      </button>
      <div class="cpick-body hidden">
        ${noteHtml || ""}
        <div class="cpick-list">
          ${contacts.map((c) => `
            <label class="cpick-row${locked(c) ? " cpick-row-locked" : ""}">
              <input type="checkbox" data-pick-id="${c.id}" ${pickedIds.has(c.id) ? "checked" : ""}${locked(c) ? " disabled" : ""} />
              <span class="cpick-name">${escapeHtml(c.name)}${locked(c) ? ` <span class="cpick-tag">always copied</span>` : ""}</span>
              <span class="cpick-meta">${metaFor(c) || "No email on file"}</span>
            </label>`).join("")}
        </div>
      </div>`;

    const head = container.querySelector(".cpick-head");
    const body = container.querySelector(".cpick-body");

    head.addEventListener("click", () => {
      const open = body.classList.toggle("hidden") === false;
      head.setAttribute("aria-expanded", open ? "true" : "false");
    });

    container.querySelectorAll("[data-pick-id]").forEach((box) => {
      box.addEventListener("change", async () => {
        const want = box.checked;
        box.disabled = true;
        const { error } = await write(box.dataset.pickId, want);
        box.disabled = false;
        if (error) {
          // Put the tick back where it was. What's on screen has to match
          // what's stored, or the next person to open this reads a lie.
          box.checked = !want;
          showBanner(failText + ": " + error.message, "error");
          return;
        }
        if (want) pickedIds.add(box.dataset.pickId); else pickedIds.delete(box.dataset.pickId);
        const badge = container.querySelector(".cpick-count");
        badge.textContent = countPicked();
        badge.classList.toggle("hidden", countPicked() === 0);
      });
    });
  }

  // The PA badge already says "always copied", and "Program Administrator"
  // is also the literal job title on a number of these people, so showing
  // both reads as a bug.
  function metaFor(c) {
    const title = (c.title || "").trim();
    const dupe = c.is_program_administrator && title.toLowerCase() === "program administrator";
    return [dupe ? "" : title, c.email, c.phone].filter(Boolean).map(escapeHtml).join(" \\u00b7 ");
  }

''', "js")

# ------------------------------------------------- loader passes a heading
sub(u'''    renderContactPicker(container, {
      contacts: ordered,
      pickedIds,
      write: setProgramContactPicked,
      emptyText: "Nobody from this Program is on this engagement yet",
      failText: "Couldn't save that change",''',
u'''    renderContactPicker(container, {
      heading: "Copy on Correspondence",
      contacts: ordered,
      pickedIds,
      write: setProgramContactPicked,
      failText: "Couldn't save that change",''', "call")

# ---------------------------------------------- markup: heading moves in
sub(u'''            <div class="wizard-subcard">
              <div class="subcard-title">Program Contacts</div>
              <div id="program-contacts-section"><div class="field-hint">Loading&hellip;</div></div>
            </div>''',
u'''            <div class="wizard-subcard">
              <!-- No subcard-title here: the picker renders its own heading,
                   because the heading is what rolls the list up and down. -->
              <div id="program-contacts-section"><div class="field-hint">Loading&hellip;</div></div>
            </div>''', "markup")

io.open(p, "w", encoding="utf-8").write(s)
print("patched")
