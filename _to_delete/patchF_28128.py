# -*- coding: utf-8 -*-
import io, sys, re
p = sys.argv[1]
L = io.open(p, encoding="utf-8").read().split("\n")

# --- locate the chat block: its comment, its opening div, its matching close
i_open = next(i for i, l in enumerate(L) if 'id="cm-chat-col"' in l)
indent = len(L[i_open]) - len(L[i_open].lstrip())
i_start = i_open
while i_start > 0 and L[i_start - 1].strip().startswith(("<!--", "loads,", "still", "needlessly", "It was", "columns", "is exactly", "Progress", "the size", "child that", "row is", "cannot wrap", "the height")):
    i_start -= 1
# also swallow a blank line above the comment
close = " " * indent + "</div>"
i_end = next(i for i in range(i_open + 1, len(L)) if L[i] == close)
chat = L[i_start:i_end + 1]
del L[i_start:i_end + 1]
while i_start < len(L) and L[i_start].strip() == "" and L[i_start - 1].strip() == "":
    del L[i_start]

# --- find where the notes column closes, and put the chat just inside it
i_notes = next(i for i, l in enumerate(L) if 'id="cm-notes-col"' in l)
n_indent = len(L[i_notes]) - len(L[i_notes].lstrip())
n_close = " " * n_indent + "</div>"
i_nclose = next(i for i in range(i_notes + 1, len(L)) if L[i] == n_close)

NOTE = [
  "",
  "              <!-- Greg (12/11/26): \"by putting it in the left column you have",
  "                   needlessly expanded the header box. move it under the In",
  "                   Progress box so that the header can shrink back to the size",
  "                   it was.\"",
  "                   It was never in the left column -- it was a third flex child",
  "                   that WRAPPED onto its own line, because three columns did not",
  "                   fit his pane width, and a wrapped row is exactly as tall as a",
  "                   column. Inside the notes column it cannot wrap away from the",
  "                   status box, so the header is the height of its tallest column",
  "                   again. -->",
]
body = [("  " + l) if l.strip() else l for l in chat if not l.strip().startswith(("<!--", "loads,", "still")) or l.strip().startswith("<div")]
# keep only from the opening div onward
j = next(k for k, l in enumerate(body) if 'id="cm-chat-col"' in l)
body = body[j:]

L[i_nclose:i_nclose] = NOTE + body
io.open(p, "w", encoding="utf-8").write("\n".join(L))
print("moved chat inside the notes column")
