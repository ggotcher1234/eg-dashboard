# -*- coding: utf-8 -*-
import io, sys, re
p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

# ---- lift the chat block out of the summary row ----
m = re.search(r'\n            <!-- The third column\..*?\n            </div>\n', s, re.S)
assert m, "chat block not found"
chat = m.group(0)
s = s.replace(chat, "\n")

# ---- drop it inside the notes column, under the status box ----
inner = chat.replace("\n            ", "\n              ").strip("\n")
inner = re.sub(r'<!-- The third column\..*?-->',
'''<!-- Greg (12/11/26): "by putting it in the left column you have
                   needlessly expanded the header box. move it under the In
                   Progress box so that the header can shrink back to the
                   size it was."
                   It was never in the left column -- it was a third flex
                   child that WRAPPED onto its own line, because three
                   columns would not fit his pane width, and a wrapped row
                   is exactly as tall as a column. Inside the notes column
                   it cannot wrap away from the status box, so the header is
                   the height of its tallest column again. -->''', inner, flags=re.S)

anchor = '''              </div>
            </div>
          </div>

          <div id="cc-pane-team" class="cc-pane-inner">'''
assert s.count(anchor) == 1, s.count(anchor)
s = s.replace(anchor, '''              </div>

''' + inner + '''
            </div>
          </div>

          <div id="cc-pane-team" class="cc-pane-inner">''')

# ---- it is a block in a column now, not a flex child of the row ----
sub('''  .ccc-summary-chat {
    flex: 0 1 330px; min-width: 260px; display: flex; flex-direction: column;
    border: 1px solid var(--border); border-radius: 10px;
    background: #fbfcfd; overflow: hidden; align-self: flex-start;
  }''',
'''  .ccc-summary-chat {
    width: 100%; margin-top: 10px; display: flex; flex-direction: column;
    border: 1px solid var(--border); border-radius: 10px;
    background: #fbfcfd; overflow: hidden;
  }''', "css-shell")

sub('''  @media (max-width: 980px) {
    .ccc-summary-chat { flex: 1 1 100%; }
    .ccc-summary-chat.is-open { max-height: 220px; }
  }''',
'''  @media (max-width: 980px) {
    .ccc-summary-chat.is-open { max-height: 220px; }
  }''', "css-mq")

# ---- the column must not hide itself out from under the chat ----
sub('''  function syncNotesColumn() {
    const col = $("cm-notes-col");
    if (!col) return;
    const anyVisible = ["cm-wizard-hint", "cm-delay-note"]
      .some((id) => $(id) && !$(id).classList.contains("hidden"));
    col.classList.toggle("is-empty", !anyVisible);
  }''',
'''  function syncNotesColumn() {
    const col = $("cm-notes-col");
    if (!col) return;
    // Team Chat lives in this column now and is there on every engagement,
    // so the column is only ever empty before a client has loaded. Without
    // this the chat would vanish on any engagement with no wizard hint and
    // no delay note -- which is most of them.
    const chatShown = $("cm-chat-col") && !$("cm-chat-col").classList.contains("hidden");
    const anyVisible = chatShown || ["cm-wizard-hint", "cm-delay-note"]
      .some((id) => $(id) && !$(id).classList.contains("hidden"));
    col.classList.toggle("is-empty", !anyVisible);
  }''', "sync")

# the chat becomes visible after load, so the column has to be re-evaluated
sub('''    col.classList.remove("hidden");
    chatOpen = readChatPref();''',
'''    col.classList.remove("hidden");
    syncNotesColumn();
    chatOpen = readChatPref();''', "resync")

io.open(p, "w", encoding="utf-8").write(s)
print("moved")
