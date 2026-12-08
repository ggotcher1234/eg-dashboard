# Research pages

Client-facing HTML deliverables, one file per piece of research.

Greg (8/12/26): "Engagement research is often provided as both research files
(PDF, DOC, PPT) or HTML Links. When creating HTML never use artifacts as all
research must end up on the public engagement dashboard."

## How a page gets here

1. The specialist (or their assistant) produces a self-contained `.html` file.
   Not an artifact, not a canvas, not a preview inside a chat -- none of those
   can be linked from the dashboard, which is the only place a deliverable
   counts.
2. The file is named `<client-slug>-<topic>.html`, lowercase with hyphens, so
   that every engagement's pages are distinguishable in one flat folder.
   For example `cargosense-competitor-landscape.html`.
3. It goes in this folder and gets pushed. netlify.toml declares no build, so
   Netlify publishes the repo root as-is and the file is live at
   `https://dashboard.economicgardening.org/research/<file>.html`.
4. That URL is added as a link on Upload Research, against the question it
   answers, and from there it appears on the client's dashboard.

## Why a folder rather than the repo root

The root already holds 37 application pages. A research file dropped beside
them would sit in the same namespace, and a deliverable named
`client_profile.html` would shadow a real page of the app. The folder makes
that impossible and keeps client material visibly separate from the product.

## These pages are public

Anyone with the URL can read them -- there is no sign-in in front of this
folder. They are written for the CEO. Working notes, internal reasoning and
anything out of the engagement brief that is not the client's own material do
not belong in them.
