# -*- coding: utf-8 -*-
import io, sys
f = sys.argv[1]
s = io.open(f, encoding="utf-8").read()
def sub(old, new, label):
    global s
    assert s.count(old) == 1, (label, s.count(old))
    s = s.replace(old, new)

if f.endswith("program_dashboard.html"):
    sub('''    { field: "include_on_cc",            label: "Can be copied in",
      note: "Not copied on anything by ticking this \\u2014 it puts them on the list your NCEG Team Lead chooses from when an engagement starts." },
  ];''',
'''  ];''', "tag")

    sub('''  const ROLE_TAGS = [
    { field: "is_program_administrator", label: "Program Administrator", cls: " ppl-tag-pa",''',
'''  // Greg (12/11/26), after reviewing this page with Chris and Rita: "we are
  // just going to remove the term 'Can be copied in'. the new default is that
  // everyone can be copied in so no need to track it."
  //
  // So the fourth flag is gone from here, from the Programs page, and from
  // the picker Rita uses when accepting an application -- that picker now
  // offers every contact on the program. The column itself is left in the
  // database, untouched: nothing reads it, and leaving it costs nothing while
  // making the decision reversible.
  const ROLE_TAGS = [
    { field: "is_program_administrator", label: "Program Administrator", cls: " ppl-tag-pa",''', "tags-note")

    sub('''          p_include_on_cc: vals.roles.include_on_cc });''',
'''          p_include_on_cc: null });''', "save")

    sub('''          <p class="note"><strong>Can be copied in</strong> does not copy anyone on anything. It marks
             who your NCEG Team Lead may choose from when an engagement starts &mdash; they pick per
             engagement. Your <strong>Program Administrator</strong> is always copied, and only NCEG
             can change who that is. <strong>Finance</strong> is where invoices go and
             <strong>Contract Signer</strong> signs the program agreement; both are yours to
             reassign. Click the pencil on any row to change them.</p>''',
'''          <p class="note">Everyone on this list can be copied on correspondence about an
             engagement &mdash; your NCEG Team Lead picks who, per engagement. Your
             <strong>Program Administrator</strong> is always copied, and only NCEG can change who
             that is. <strong>Finance</strong> is where invoices go and <strong>Contract
             Signer</strong> signs the program agreement; both are yours to reassign. Click the
             pencil on any row to change them.</p>''', "note")

elif f.endswith("econ_dev_partners_admin.html"):
    sub('''    { field: "include_on_cc",            short: "CC",      label: "Offer as a CC option when an engagement is accepted" },''',
'''    // Greg (12/11/26), with Chris and Rita: "we are just going to remove the
    // term 'Can be copied in'. the new default is that everyone can be copied
    // in so no need to track it." The CC tickbox that stood here is gone --
    // the Accept form offers every contact on the Program now. The column
    // stays in the database, unread, so this is reversible.''', "roles")

elif f.endswith("client_applications.html"):
    sub('''    const optional = all.filter((c) => c.include_on_cc && !c.is_program_administrator);''',
'''    // Greg (12/11/26): every contact on the Program is offered now. The CC
    // flag that used to narrow this is gone -- 44 of the 139 contacts had it
    // switched off, including several Executive Directors and Katie Bresnan
    // herself, which is the sort of list nobody was maintaining on purpose.
    // Program Administrators are still handled above: always copied, ticked
    // and disabled, so they are excluded here to avoid offering them twice.
    const optional = all.filter((c) => !c.is_program_administrator);''', "optional")

io.open(f, "w", encoding="utf-8").write(s)
print("patched", f)
