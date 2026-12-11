# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

sub('''    activeClient = client;
    recordRecent(client);''',
'''    activeClient = client;
    recordRecent(client);
    loadMessages();''', "hook")

JS = r'''
  // ---------------- Team Chat (Greg, 12/11/26) ----------------
  // "I'd like to add a team chat to the dashboard without making the header
  // any bigger... it gives the Team Lead and specialists a central place to
  // communicate about an engagement without having to dig through email
  // threads."
  //
  // In-app only to start, his call, made with the sign-in figures in front of
  // him: of 27 active roster members, one had signed in within two days,
  // eight were 16-31 days out, and eight had never signed in at all. So a
  // message can sit unread for a while, and the thread -- not the delivery --
  // is what this earns its place on. Email on post is the obvious next step
  // if that turns out to matter.
  //
  // Who can see it is RLS, not this file: client_messages_select is
  // is_super_admin() OR is_assigned_to_client(), the same helper the hours
  // use. So the thread follows the engagement's team with no second list to
  // keep -- somebody added can read what came before, somebody removed stops
  // seeing it. And it is deliberately NOT in get_client_public_view: the
  // client must never see this.
  let messages = [];

  // A stable colour per person so the same name is the same dot every time.
  // Hue only -- saturation and lightness are fixed, which keeps white text
  // legible on all of them without checking each one.
  function avatarColor(name) {
    const str = String(name || "?");
    let h = 0;
    for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 360;
    return `hsl(${h}, 32%, 42%)`;
  }

  function initials(name) {
    const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "?";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  // Today gets a bare time, because that is the common case and the date
  // would be noise. Anything older says which day, because "9:15 AM" on a
  // three-week-old message reads as this morning.
  function messageWhen(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return "";
    const time = d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    const today = new Date();
    const sameDay = d.toDateString() === today.toDateString();
    if (sameDay) return time;
    const yesterday = new Date(today); yesterday.setDate(today.getDate() - 1);
    if (d.toDateString() === yesterday.toDateString()) return `Yesterday ${time}`;
    return `${d.toLocaleDateString("en-US", { month: "short", day: "numeric" })} ${time}`;
  }

  async function loadMessages() {
    const col = $("cm-chat-col");
    if (!col || !activeClient) return;
    col.classList.remove("hidden");
    // One foreign key to users on this table, so the embed needs no
    // constraint name -- unlike program_admin_partners, which has two and
    // broke silently for a day because of it.
    const { data, error } = await sb
      .from("client_messages")
      .select("id, body, created_at, author_id, users(full_name)")
      .eq("client_id", activeClient.id)
      .order("created_at", { ascending: true });
    if (error) {
      $("cm-chat-log").innerHTML =
        `<div class="chat-empty">Couldn’t load the chat: ${escapeHtml(error.message)}</div>`;
      return;
    }
    messages = data || [];
    renderMessages();
  }

  function renderMessages(keepScroll) {
    const log = $("cm-chat-log");
    const count = $("cm-chat-count");
    if (!log) return;
    if (count) count.textContent = messages.length ? `${messages.length}` : "";

    if (!messages.length) {
      log.innerHTML = `<div class="chat-empty">No messages yet. Anything posted here is seen by this
        engagement’s team and NCEG admins — never by the client.</div>`;
      return;
    }

    const mine = currentUser && currentUser.id;
    log.innerHTML = messages.map((m) => {
      const who = (m.users && m.users.full_name) || "Someone";
      return `
        <div class="chat-msg">
          <div class="chat-avatar" style="background:${avatarColor(who)}">${escapeHtml(initials(who))}</div>
          <div class="chat-body">
            <div class="chat-meta">
              <span class="chat-who">${escapeHtml(who)}</span>
              <span class="chat-when">${escapeHtml(messageWhen(m.created_at))}</span>
            </div>
            <div class="chat-text">${escapeHtml(m.body)}</div>
          </div>
          ${m.author_id === mine
            ? `<button type="button" class="chat-del" data-del-msg="${escapeHtml(m.id)}"
                       title="Remove this message" aria-label="Remove your message">&times;</button>`
            : ""}
        </div>`;
    }).join("");

    log.querySelectorAll("[data-del-msg]").forEach((b) => {
      b.addEventListener("click", () => removeMessage(b.dataset.delMsg));
    });

    // Newest last, so the useful end is the bottom. Only jump there when the
    // reader was already at the bottom, or this is a fresh load -- yanking
    // somebody out of older history they are reading is rude.
    if (!keepScroll) log.scrollTop = log.scrollHeight;
  }

  async function postMessage(text) {
    const body = String(text || "").trim();
    if (!body || !activeClient || !currentUser) return false;
    const { error } = await sb.from("client_messages").insert({
      client_id: activeClient.id,
      author_id: currentUser.id,
      body,
    });
    if (error) {
      // RLS answers a refused insert with a real error here rather than a
      // silent 0 rows, because an insert has nothing to return -- but say
      // what it was either way.
      showBanner("Couldn’t post that: " + error.message, "error");
      return false;
    }
    await loadMessages();
    return true;
  }

  async function removeMessage(id) {
    const m = messages.find((x) => x.id === id);
    if (!m) return;
    if (!confirm("Remove your message?\n\nThere is no edit — somebody may have read it already.")) return;
    const { error } = await egWrite(sb.from("client_messages").delete().eq("id", id));
    if (error) { showBanner("Couldn’t remove it: " + error.message, "error"); return; }
    await loadMessages();
  }

  (function wireChat() {
    const form = $("cm-chat-form");
    if (!form) return;
    const input = $("cm-chat-input");
    const send = $("cm-chat-send");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value;
      if (!text.trim()) return;
      send.disabled = true;
      // Cleared up front: the message is almost always accepted, and leaving
      // the text sitting there invites a second press. Put back on failure.
      input.value = "";
      const ok = await postMessage(text);
      if (!ok) input.value = text;
      send.disabled = false;
      input.focus();
    });
  })();

'''

# put it just before the closing of the main script -- anchored on a function
# that is definitely near the end of the module
anchor = "  function showBanner(message, type) {"
assert s.count(anchor) == 1
s = s.replace(anchor, JS + anchor)

io.open(p, "w", encoding="utf-8").write(s)
print("patched js")
