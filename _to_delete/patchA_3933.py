# -*- coding: utf-8 -*-
import io, sys
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ----------------------------- CSS -----------------------------
sub('''  .ccc-summary-main { flex: 1 1 200px; min-width: 0; }''',
'''  .ccc-summary-main { flex: 1 1 200px; min-width: 0; }

  /* Team Chat (Greg, 12/11/26): "I'd like to add a team chat to the dashboard
     without making the header any bigger... a three-column header with a
     compact engagement status panel in the middle and a dedicated Team Chat
     panel on the right."
     The header is already a two-column flex card, so this is a third child
     rather than a rebuild. Its height is capped at what the left column needs
     anyway (name, Program, Team Lead, Contact, the hold button) and the log
     scrolls inside, so a thread of any length leaves the header exactly the
     size it is today -- which was the condition. */
  .ccc-summary-chat {
    flex: 0 1 330px; min-width: 260px; display: flex; flex-direction: column;
    max-height: 178px; border: 1px solid var(--border); border-radius: 10px;
    background: #fbfcfd; overflow: hidden;
  }
  .chat-head {
    display: flex; align-items: center; gap: 8px; padding: 8px 11px;
    border-bottom: 1px solid var(--border); background: #f1f5f8; flex-shrink: 0;
  }
  .chat-title { font-size: 12.5px; font-weight: 700; color: var(--navy); display: flex; align-items: center; gap: 6px; }
  .chat-title svg { width: 15px; height: 15px; }
  .chat-count { font-size: 11px; color: var(--muted); margin-left: auto; }
  .chat-log { flex: 1 1 auto; overflow-y: auto; padding: 8px 11px; display: flex; flex-direction: column; gap: 9px; }
  .chat-empty { font-size: 11.5px; color: var(--muted); line-height: 1.5; margin: auto 0; }
  .chat-msg { display: flex; gap: 8px; align-items: flex-start; }
  .chat-avatar {
    flex-shrink: 0; width: 24px; height: 24px; border-radius: 50%; color: #fff;
    font-size: 9.5px; font-weight: 700; display: flex; align-items: center; justify-content: center;
    letter-spacing: 0.3px;
  }
  .chat-body { min-width: 0; flex: 1; }
  .chat-meta { display: flex; align-items: baseline; gap: 6px; flex-wrap: wrap; }
  .chat-who { font-size: 11.5px; font-weight: 700; color: var(--navy); }
  .chat-when { font-size: 10.5px; color: var(--muted); }
  .chat-text { font-size: 12.5px; line-height: 1.45; color: var(--text); overflow-wrap: anywhere; white-space: pre-wrap; }
  /* Remove only shows on the message you wrote, and only on hover, so the
     thread does not read as a row of buttons. There is deliberately no edit:
     a changed message in a shared record is a different thing from a typo
     fix, since somebody may already have read it. */
  .chat-del {
    background: none; border: none; color: var(--muted); cursor: pointer; font-size: 13px;
    line-height: 1; padding: 1px 4px; border-radius: 4px; opacity: 0; flex-shrink: 0;
  }
  .chat-msg:hover .chat-del, .chat-del:focus-visible { opacity: 1; }
  .chat-del:hover { background: #fdf2f1; color: var(--danger); }
  .chat-form { display: flex; gap: 6px; padding: 8px 9px; border-top: 1px solid var(--border); background: #fff; flex-shrink: 0; }
  .chat-form input {
    flex: 1; min-width: 0; font-family: inherit; font-size: 12.5px; padding: 7px 10px;
    border: 1px solid var(--border); border-radius: 16px; background: #fff; color: var(--text);
  }
  .chat-form input:focus { outline: none; border-color: var(--navy-light); }
  .chat-send {
    flex-shrink: 0; width: 30px; height: 30px; border: none; border-radius: 50%; cursor: pointer;
    background: var(--accent); color: #fff; display: flex; align-items: center; justify-content: center;
  }
  .chat-send:hover { background: var(--accent-dark); }
  .chat-send:disabled { opacity: 0.45; cursor: default; }
  .chat-send svg { width: 14px; height: 14px; }
  /* Below the header's own breakpoint the chat drops under the other two and
     is allowed to be a little taller, since it is no longer sharing a line. */
  @media (max-width: 980px) {
    .ccc-summary-chat { flex: 1 1 100%; max-height: 220px; }
  }''', "css")

# ----------------------------- markup -----------------------------
sub('''          <div class="ccc-summary">
            <div class="ccc-summary-main">''',
'''          <div class="ccc-summary">
            <div class="ccc-summary-main">''', "anchor-noop")

sub('''            <div class="ccc-summary-notes is-empty" id="cm-notes-col">''',
'''            <!-- The third column. Rendered empty and hidden until a client
                 loads, so it never flashes an empty box on a page that is
                 still deciding whether it has an engagement to show. -->
            <div class="ccc-summary-chat hidden" id="cm-chat-col">
              <div class="chat-head">
                <span class="chat-title">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
                  Team Chat
                </span>
                <span class="chat-count" id="cm-chat-count"></span>
              </div>
              <div class="chat-log" id="cm-chat-log"></div>
              <form class="chat-form" id="cm-chat-form">
                <input type="text" id="cm-chat-input" placeholder="Message the team&hellip;"
                       maxlength="4000" autocomplete="off" aria-label="Message the engagement team" />
                <button type="submit" class="chat-send" id="cm-chat-send" aria-label="Send message">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
                </button>
              </form>
            </div>

            <div class="ccc-summary-notes is-empty" id="cm-notes-col">''', "markup")

io.open(p, "w", encoding="utf-8").write(s)
print("patched css+markup")
