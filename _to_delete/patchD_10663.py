# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

sub('''  let messages = [];''',
'''  let messages = [];
  let lastSeenAt = null;      // this person's watermark on this engagement
  let chatOpen = false;

  // Remembered per engagement, not globally: somebody who opens the chat on
  // one engagement is not thereby asking for it open on all thirty-three.
  function chatPrefKey() {
    return activeClient ? `eg-chat-open:${activeClient.id}` : null;
  }
  function readChatPref() {
    try { const k = chatPrefKey(); return k ? localStorage.getItem(k) === "1" : false; }
    catch (e) { return false; }
  }
  function writeChatPref(open) {
    try { const k = chatPrefKey(); if (k) localStorage.setItem(k, open ? "1" : "0"); }
    catch (e) { /* private window, blocked storage -- the panel still works */ }
  }''', "state")

sub('''  function initials(name) {''',
'''  // Research links, Zoom recordings and dashboard URLs are most of what will
  // get pasted here, so they have to be clickable. Escaped FIRST and then
  // linkified, never the other way round -- the text is somebody else's and
  // the only safe order is to neutralise it before adding any markup.
  function linkify(text) {
    const safe = escapeHtml(text);
    return safe.replace(/\\bhttps?:\\/\\/[^\\s<]+/g, (url) => {
      // Trailing punctuation is almost always the sentence, not the link.
      const trimmed = url.replace(/[.,;:!?)\\]]+$/, "");
      const tail = url.slice(trimmed.length);
      return `<a href="${trimmed}" target="_blank" rel="noopener noreferrer">${trimmed}</a>${tail}`;
    });
  }

  function initials(name) {''', "linkify")

sub('''  async function loadMessages() {
    const col = $("cm-chat-col");
    if (!col || !activeClient) return;
    col.classList.remove("hidden");''',
'''  async function loadMessages() {
    const col = $("cm-chat-col");
    if (!col || !activeClient) return;
    col.classList.remove("hidden");
    chatOpen = readChatPref();
    col.classList.toggle("is-open", chatOpen);
    const toggle = $("cm-chat-toggle");
    if (toggle) toggle.setAttribute("aria-expanded", chatOpen ? "true" : "false");

    // The watermark. Missing simply means never opened, which reads as
    // everything unread -- correct for somebody seeing the thread first time.
    if (currentUser) {
      const { data: seen } = await sb
        .from("client_message_reads")
        .select("last_seen_at")
        .eq("client_id", activeClient.id)
        .eq("user_id", currentUser.id)
        .maybeSingle();
      lastSeenAt = seen ? seen.last_seen_at : null;
    }''', "load-open")

sub('''    messages = data || [];
    renderMessages();
  }''',
'''    messages = data || [];
    renderMessages();
    if (chatOpen) markChatSeen();
  }

  // Counting only other people's messages: your own are not news to you, and
  // a badge that lights up because you posted is just wrong.
  function unreadCount() {
    const mine = currentUser && currentUser.id;
    return messages.filter((m) =>
      m.author_id !== mine && (!lastSeenAt || new Date(m.created_at) > new Date(lastSeenAt))
    ).length;
  }

  async function markChatSeen() {
    if (!activeClient || !currentUser) return;
    const now = new Date().toISOString();
    const { error } = await sb.from("client_message_reads")
      .upsert({ user_id: currentUser.id, client_id: activeClient.id, last_seen_at: now },
              { onConflict: "user_id,client_id" });
    // Not fatal. A failed watermark means the badge is stale, which is worth
    // far less than interrupting somebody reading a message.
    if (!error) { lastSeenAt = now; renderHead(); }
  }

  // The strip: newest message, who said it, and how much is new. This is the
  // whole justification for the panel being shut by default -- if the strip
  // said nothing you would have to open it to find out there was nothing.
  function renderHead() {
    const peek = $("cm-chat-peek");
    const badge = $("cm-chat-unread");
    const count = $("cm-chat-count");
    if (count) count.textContent = messages.length ? String(messages.length) : "";
    const n = unreadCount();
    if (badge) {
      badge.classList.toggle("hidden", n === 0);
      badge.textContent = `${n} new`;
    }
    if (!peek) return;
    if (!messages.length) { peek.textContent = "No messages yet"; return; }
    const last = messages[messages.length - 1];
    const who = (last.users && last.users.full_name) || "Someone";
    const first = String(who).trim().split(/\\s+/)[0];
    peek.innerHTML = `<b>${escapeHtml(first)}:</b> ${escapeHtml(last.body)}`;
  }''', "head")

sub('''    const log = $("cm-chat-log");
    const count = $("cm-chat-count");
    if (!log) return;
    if (count) count.textContent = messages.length ? `${messages.length}` : "";

    if (!messages.length) {''',
'''    const log = $("cm-chat-log");
    if (!log) return;
    renderHead();

    if (!messages.length) {''', "render-head-call")

sub('''    const mine = currentUser && currentUser.id;
    log.innerHTML = messages.map((m) => {
      const who = (m.users && m.users.full_name) || "Someone";
      return `
        <div class="chat-msg">''',
'''    const mine = currentUser && currentUser.id;
    log.innerHTML = messages.map((m, i) => {
      const who = (m.users && m.users.full_name) || "Someone";
      // A run is the same author within five minutes. Longer than that and
      // the gap is worth showing even from one person.
      const prev = i > 0 ? messages[i - 1] : null;
      const run = prev && prev.author_id === m.author_id &&
        (new Date(m.created_at) - new Date(prev.created_at)) < 5 * 60 * 1000;
      return `
        <div class="chat-msg${run ? " chat-run" : ""}">''', "run")

sub('''            <div class="chat-text">${escapeHtml(m.body)}</div>''',
'''            <div class="chat-text">${linkify(m.body)}</div>''', "linkify-use")

sub('''  (function wireChat() {
    const form = $("cm-chat-form");
    if (!form) return;''',
'''  (function wireChat() {
    const toggle = $("cm-chat-toggle");
    if (toggle) {
      toggle.addEventListener("click", () => {
        chatOpen = !chatOpen;
        const col = $("cm-chat-col");
        col.classList.toggle("is-open", chatOpen);
        toggle.setAttribute("aria-expanded", chatOpen ? "true" : "false");
        writeChatPref(chatOpen);
        if (chatOpen) {
          const log = $("cm-chat-log");
          if (log) log.scrollTop = log.scrollHeight;
          markChatSeen();
          const input = $("cm-chat-input");
          if (input) input.focus();
        }
      });
    }

    const form = $("cm-chat-form");
    if (!form) return;''', "toggle")

sub('''      const ok = await postMessage(text);
      if (!ok) input.value = text;''',
'''      const ok = await postMessage(text);
      if (!ok) input.value = text;
      // Posting counts as having seen everything above it.
      else await markChatSeen();''', "seen-on-post")

io.open(p, "w", encoding="utf-8").write(s)
print("patched js")
