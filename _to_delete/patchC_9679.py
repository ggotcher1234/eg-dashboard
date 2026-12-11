# -*- coding: utf-8 -*-
import io, sys, re
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---------------------------- CSS ----------------------------
sub('''  .ccc-summary-chat {
    flex: 0 1 330px; min-width: 260px; display: flex; flex-direction: column;
    max-height: 150px; border: 1px solid var(--border); border-radius: 10px;
    background: #fbfcfd; overflow: hidden;
  }''',
'''  /* Collapsed is the resting state. Greg's condition was that the header
     must not grow, and a chat window cannot honour that: the title bar and
     the input alone are 79px of the 122px the header has, leaving 43px for
     messages, which is a sliver rather than a window.
     So the strip IS the notification -- newest message and an unread count
     on one line -- and opening it is for when there is something to read.
     Expanded it is 178px, and the header goes to 208px while it is open,
     which is a cost paid only by the person who asked for it. */
  .ccc-summary-chat {
    flex: 0 1 330px; min-width: 260px; display: flex; flex-direction: column;
    border: 1px solid var(--border); border-radius: 10px;
    background: #fbfcfd; overflow: hidden; align-self: flex-start;
  }
  .ccc-summary-chat.is-open { max-height: 178px; }''', "css-shell")

sub('''  .chat-head {
    display: flex; align-items: center; gap: 8px; padding: 8px 11px;
    border-bottom: 1px solid var(--border); background: #f1f5f8; flex-shrink: 0;
  }''',
'''  /* The whole head is the toggle, so the hit area is the strip rather than a
     caret somebody has to aim at. */
  .chat-head {
    display: flex; align-items: center; gap: 8px; padding: 8px 11px;
    background: #f1f5f8; flex-shrink: 0; width: 100%; border: none;
    font-family: inherit; text-align: left; cursor: pointer;
  }
  .chat-head:hover { background: #e8eef3; }
  .chat-head:focus-visible { outline: 2px solid var(--navy-light); outline-offset: -2px; }
  .ccc-summary-chat.is-open .chat-head { border-bottom: 1px solid var(--border); }
  .chat-caret { font-size: 9px; color: var(--muted); transition: transform 0.15s; flex: none; }
  .ccc-summary-chat.is-open .chat-caret { transform: rotate(180deg); }
  /* The preview only exists while collapsed -- open, the messages themselves
     are right there and a summary of them would be noise. */
  .chat-peek {
    font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; min-width: 0; flex: 1;
  }
  .chat-peek b { color: var(--navy); font-weight: 600; }
  .ccc-summary-chat.is-open .chat-peek { display: none; }
  .chat-unread {
    flex: none; background: var(--accent); color: #fff; font-size: 10px; font-weight: 700;
    padding: 1px 7px; border-radius: 999px; letter-spacing: 0.2px;
  }
  .ccc-summary-chat:not(.is-open) .chat-log,
  .ccc-summary-chat:not(.is-open) .chat-form { display: none; }''', "css-head")

sub('''  .chat-count { font-size: 11px; color: var(--muted); margin-left: auto; }''',
'''  .chat-count { font-size: 11px; color: var(--muted); flex: none; }''', "css-count")

sub('''  .chat-msg { display: flex; gap: 8px; align-items: flex-start; }''',
'''  .chat-msg { display: flex; gap: 8px; align-items: flex-start; }
  /* Two messages in a row from one person share a name and an avatar. In a
     panel this size the repeated header costs more than it tells you. */
  .chat-msg.chat-run { margin-top: -5px; }
  .chat-msg.chat-run .chat-avatar { visibility: hidden; height: 0; }
  .chat-msg.chat-run .chat-meta { display: none; }
  .chat-text a { color: var(--navy-light); overflow-wrap: anywhere; }''', "css-run")

sub('''  @media (max-width: 980px) {
    .ccc-summary-chat { flex: 1 1 100%; max-height: 220px; }
  }''',
'''  @media (max-width: 980px) {
    .ccc-summary-chat { flex: 1 1 100%; }
    .ccc-summary-chat.is-open { max-height: 220px; }
  }''', "css-mq")

# ---------------------------- markup ----------------------------
sub('''              <div class="chat-head">
                <span class="chat-title">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
                  Team Chat
                </span>
                <span class="chat-count" id="cm-chat-count"></span>
              </div>''',
'''              <button type="button" class="chat-head" id="cm-chat-toggle" aria-expanded="false" aria-controls="cm-chat-log">
                <span class="chat-title">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
                  Team Chat
                </span>
                <span class="chat-peek" id="cm-chat-peek"></span>
                <span class="chat-unread hidden" id="cm-chat-unread"></span>
                <span class="chat-count" id="cm-chat-count"></span>
                <span class="chat-caret">&#9660;</span>
              </button>''', "markup-head")

io.open(p, "w", encoding="utf-8").write(s)
print("patched css+markup")
