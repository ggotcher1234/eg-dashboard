// admin-create-team-member
//
// Supabase Edge Function — the one piece that has to run somewhere other
// than the browser. Creating a login account requires the project's
// service_role secret key, and that key must never be embedded in a web
// page (anyone could view-source and steal full database access). This
// function holds that secret safely on Supabase's side instead, and only
// does one thing: given a Super Admin's request, create a new team
// member's login account AND their directory profile row, in one step,
// with no email sent (matches "stealth dev mode" — nobody gets notified).
//
// Role can be 'consultant', 'team_lead', 'super_admin' or 'program_admin'
// -- creating a new Super Admin this way is intentionally allowed (Greg,
// 8/17/26): the
// caller must already BE a Super Admin to reach this function at all (see
// the check below), so a Super Admin minting another Super Admin is a
// trusted, in-bounds action, not a privilege-escalation hole. Before this
// change, role was hard-restricted to consultant/team_lead only, which
// meant there was no way to create a working Super Admin login through
// the app -- someone would end up with a directory-only row (no real
// Supabase Auth account behind it, so it could never sign in) if they
// tried to work around that some other way, e.g. inserting a row directly
// in the Supabase Table Editor.
//
// HOW TO DEPLOY (no CLI, no Terminal)
//   1. Supabase Dashboard -> Edge Functions -> admin-create-team-member
//   2. Click to edit / deploy a new version
//   3. Paste this whole file in, replacing the existing content
//   4. Click Deploy
//   That's it — SUPABASE_URL, SUPABASE_ANON_KEY, and SUPABASE_SERVICE_ROLE_KEY
//   are already available to every Edge Function automatically; you don't
//   need to configure any secrets by hand.
//
// WHAT CALLS THIS
//   team_directory.html's "+ Add Team Member" button (POST), and its
//   "Set Password", "Archive Member" and "Restore" actions in the profile
//   modal (PATCH, Super Admin only) — via normal fetch() calls using the
//   signed-in Super Admin's own session token — never the service role key,
//   which never leaves this function.
//
//   Also econ_dev_partners_admin.html's Access controls, which invite,
//   re-invite and revoke Program Administrators. Those accounts are NOT
//   roster members and never appear in team_directory.html, which is why
//   they are managed from the partner they belong to instead.
//
// ARCHIVE / RESTORE (PATCH with { user_id, archived: true | false })
//   Greg (9/23/26): "we will never delete just archive... archived members
//   will lose all access to any EG information... i do not want anyone to have
//   to do any data entry on archive, only admins can archive or hide. archive
//   auto saves the data and the admin that archived them."
//
//   So archiving takes no input beyond who to archive. It stamps
//   users.archived_at / archived_by (125_archive_roster_members.sql) and BANS
//   the person's Supabase Auth account, which is what actually takes their
//   access away -- they cannot sign in, and their session cannot refresh.
//   One caveat, stated plainly because it is easy to assume otherwise: an
//   access token already in a browser stays valid until it expires, an hour by
//   default. Somebody signed in at the moment you archive them is out within
//   the hour, not that second.
//
//   Nothing is deleted. Assignments and logged hours stay exactly where they
//   are, so past invoices and Team & Hours rows still resolve the name.
//   Restore is the same call with archived: false -- it clears both columns
//   and lifts the ban. This is also how a Program Administrator's access is
//   revoked and given back.
//
//   Two refusals, both about not locking the org out of itself: an admin
//   cannot archive their own account, and the last active super_admin cannot
//   be archived.
//
// WHY THERE IS NO LONGER A DELETE
//   Greg (9/23/26): "delete - no". Hard delete was the only way to take
//   somebody off the Roster, which meant the irreversible action was also the
//   everyday one. Archive replaces it outright and the DELETE branch is gone --
//   the method is refused with a message rather than quietly 404ing, in case an
//   older cached copy of team_directory.html is still calling it.
//
// SET PASSWORD (PATCH)
//   Supabase's built-in email sender (used by "Forgot your password?" and
//   the Dashboard's "Send password recovery") is rate-limited to just a
//   few emails per hour on the default relay — meant for testing, not real
//   use (Greg, 8/17/26). Rather than fight that limit, a Super Admin can
//   set someone's password directly here, no email involved at all.
//
// WHAT THE OLD DELETE SAFETY CHECK WAS PROTECTING
//   client_assignments.user_id and time_entries.consultant_id both cascade off
//   users(id), so a raw delete of a team member silently wiped their client
//   assignments AND logged hours. The old DELETE branch checked for both and
//   refused. Archiving makes that whole class of accident impossible: it never
//   removes a row, so there is nothing to check for and nothing to lose.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, PATCH, OPTIONS",
};

// The invite body interpolates a name, an address and a signed URL. Only the
// URL is trusted, and a name with an ampersand in it would break the markup
// around it even without anyone trying.
function escapeHtml(s: string) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] as string));
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

// Greg (12/9/26): Program Administrators get a real login. They are NOT
// roster members -- they never appear in team_directory.html -- so they are
// created here with a partner_id, which is the only thing that decides what
// they can see. See the create branch below.
const VALID_ROLES = ["consultant", "team_lead", "super_admin", "program_admin"];

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }
  // DELETE used to remove a team member outright. Roster members are archived
  // now, never deleted (Greg, 9/23/26), so it is answered rather than dropped --
  // a stale cached page calling it should say something useful.
  if (req.method === "DELETE") {
    return jsonResponse({
      error: "Roster members are archived, not deleted. Reload the Roster page and use Archive Member.",
    }, 405);
  }
  if (req.method !== "POST" && req.method !== "PATCH") {
    return jsonResponse({ error: "Method not allowed." }, 405);
  }

  try {
    const authHeader = req.headers.get("Authorization") ?? "";

    // This client acts AS the caller (their own JWT, not the service role) —
    // used only to confirm who's asking and that they're a Super Admin.
    const callerClient = createClient(
      Deno.env.get("SUPABASE_URL")!,
      Deno.env.get("SUPABASE_ANON_KEY")!,
      { global: { headers: { Authorization: authHeader } } },
    );

    const { data: userData, error: userErr } = await callerClient.auth.getUser();
    if (userErr || !userData?.user) {
      return jsonResponse({ error: "Not signed in." }, 401);
    }

    const { data: callerProfile, error: profileErr } = await callerClient
      .from("users")
      .select("role, organization_id, archived_at")
      .eq("id", userData.user.id)
      .single();

    if (profileErr || !callerProfile || callerProfile.role !== "super_admin") {
      return jsonResponse({ error: "Only an Admin can add, invite, archive or restore roster members." }, 403);
    }
    // Belt and braces. An archived admin should never get this far -- their
    // auth account is banned, so they cannot hold a session -- but a token
    // issued just before the ban stays valid for up to an hour, and archiving
    // people is not something to leave open during that window.
    //
    // The sentence here used to be "This account has been archived." -- no
    // subject, so on the invite panel it read as though the person ON SCREEN
    // were archived. Greg (10/8/26), inviting Julie Dreyer: "when i clicked
    // to send the invitation i got a message that her roster had been
    // archived. that's bad. i don't know if she got the invitation and i had
    // to check and see if she had been moved to archive. she had not." She
    // had not; his own account had been, by the 10/6 duplicate cleanup. The
    // message cost him a hunt through the wrong person's record and left him
    // believing an invite had gone out when the request never got past this
    // line. So it now names whose account it means, and says what to do.
    if (callerProfile.archived_at) {
      return jsonResponse({
        error: `Your own Roster account (${userData.user.email ?? "this login"}) is archived, `
          + "so it can't add, invite, archive or restore anyone. Nothing was sent or changed. "
          + "Another Admin needs to restore your account first.",
      }, 403);
    }

    // From here on we use the service role client — this is the one place
    // in the whole app that key is allowed to be used, and it never leaves
    // this server-side function.
    const adminClient = createClient(
      Deno.env.get("SUPABASE_URL")!,
      Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
      { auth: { autoRefreshToken: false, persistSession: false } },
    );

    const body = await req.json().catch(() => ({}));

    if (req.method === "PATCH") {
      const targetId = body.user_id;

      // ---- Archive / Restore ----
      // Checked before the password branch because it is the only PATCH that
      // carries no password, and `archived` is an explicit boolean rather than
      // a truthy flag so that a malformed body can't be read as "archive".
      if (typeof body.archived === "boolean") {
        if (!targetId) {
          return jsonResponse({ error: "user_id is required." }, 400);
        }

        const { data: target, error: targetErr } = await adminClient
          .from("users")
          .select("id, full_name, role, archived_at")
          .eq("id", targetId)
          .single();

        if (targetErr || !target) {
          return jsonResponse({ error: "That roster member no longer exists." }, 404);
        }

        if (body.archived) {
          if (targetId === userData.user.id) {
            return jsonResponse({
              error: "You can't archive your own account. Ask another Admin to do it.",
            }, 400);
          }

          // Archiving the last working Admin would leave nobody able to
          // restore anyone -- including the person who just did it.
          if (target.role === "super_admin") {
            const { count: activeAdmins } = await adminClient
              .from("users")
              .select("id", { count: "exact", head: true })
              .eq("role", "super_admin")
              .is("archived_at", null);
            if ((activeAdmins || 0) <= 1) {
              return jsonResponse({
                error: "This is the only active Admin left. Make someone else an Admin first.",
              }, 400);
            }
          }

          const { error: archErr } = await adminClient
            .from("users")
            .update({ archived_at: new Date().toISOString(), archived_by: userData.user.id })
            .eq("id", targetId);
          if (archErr) {
            return jsonResponse({ error: archErr.message }, 400);
          }

          // What actually takes their access away. 876000h is 100 years --
          // Supabase has no "forever", and Restore lifts it anyway.
          const { error: banErr } = await adminClient.auth.admin.updateUserById(targetId, {
            ban_duration: "876000h",
          });
          if (banErr) {
            // The row is already stamped, so say what did and didn't happen
            // rather than reporting a clean success or rolling back a record
            // that is, on its own, correct.
            return jsonResponse({
              error: `Archived on the Roster, but their sign-in could not be blocked: ${banErr.message}`,
            }, 500);
          }

          return jsonResponse({ ok: true, archived: true });
        }

        // ---- Restore ----
        const { error: unArchErr } = await adminClient
          .from("users")
          .update({ archived_at: null, archived_by: null })
          .eq("id", targetId);
        if (unArchErr) {
          return jsonResponse({ error: unArchErr.message }, 400);
        }

        const { error: unbanErr } = await adminClient.auth.admin.updateUserById(targetId, {
          ban_duration: "none",
        });
        if (unbanErr) {
          return jsonResponse({
            error: `Restored on the Roster, but their sign-in could not be re-enabled: ${unbanErr.message}`,
          }, 500);
        }

        return jsonResponse({ ok: true, archived: false });
      }

      // ---- Invite ----
      // Greg (10/6/26): "Is there a way to invite a Roster member to join the
      // team... i'd hate to have to open Supabase." Adding somebody already
      // creates their auth account, but nothing ever told them, so the only
      // way in was for an Admin to type a password here and pass it along out
      // of band. This mints a set-your-own-password link and emails it.
      //
      // generateLink rather than inviteUserByEmail, and Resend rather than
      // Supabase's own sender, for the reason the note at the top of this file
      // already gives: the built-in relay is rate-limited to a few messages an
      // hour and is not meant for real mail. generateLink only mints the link;
      // it sends nothing itself, so the send is ours to make.
      //
      // Type "recovery", not "invite": the account already exists with
      // email_confirm true, and an invite link for an existing confirmed user
      // is refused. Recovery lands on reset_password.html, which already picks
      // the token out of the URL and swaps it for a set-password form.
      if (body.invite === true) {
        if (!targetId) {
          return jsonResponse({ error: "user_id is required." }, 400);
        }
        const resendKey = Deno.env.get("RESEND_API_KEY");
        if (!resendKey) {
          return jsonResponse({ error: "RESEND_API_KEY is not set, so the invite cannot be sent." }, 500);
        }

        const { data: target, error: targetErr } = await adminClient
          .from("users")
          .select("email, full_name, archived_at, role")
          .eq("id", targetId)
          .single();
        if (targetErr || !target) {
          return jsonResponse({ error: "Couldn't find that roster member." }, 404);
        }
        if (!target.email) {
          return jsonResponse({ error: "That person has no email address on file." }, 400);
        }
        if (target.archived_at) {
          return jsonResponse({ error: "That person is archived. Restore them before inviting." }, 400);
        }

        // Greg (11/9/26), once dashboard.economicgardening.org went live:
        // "revise the roster invitation email to reflect this URL as the
        // primary location." The branded host is the fallback now, so an
        // unset PUBLIC_SITE_URL can no longer send a new teammate to the
        // netlify.app address on their very first contact with the system.
        // egdb.netlify.app still serves and redirects here, so nothing
        // already sent is broken.
        const siteUrl = (Deno.env.get("PUBLIC_SITE_URL") || "https://dashboard.economicgardening.org").replace(/\/+$/, "");
        const { data: linkData, error: linkErr } = await adminClient.auth.admin.generateLink({
          type: "recovery",
          email: target.email,
          options: { redirectTo: `${siteUrl}/reset_password.html` },
        });
        const actionLink = linkData?.properties?.action_link;
        if (linkErr || !actionLink) {
          return jsonResponse({ error: linkErr?.message || "Couldn't generate the sign-in link." }, 400);
        }

        // Greg: "and cc's admins." Same set every other internal notice from
        // this system uses -- active super admins -- so whoever did not press
        // the button still sees that it went out, and to which address.
        const { data: admins } = await adminClient
          .from("users").select("email").eq("role", "super_admin").is("archived_at", null);
        const cc = [...new Set(
          (admins ?? [])
            .map((u: { email: string | null }) => (u.email ?? "").trim().toLowerCase())
            .filter((e: string) => e && e !== String(target.email).toLowerCase()),
        )];

        const firstName = String(target.full_name || "").trim().split(/\s+/)[0] || "there";

        // Greg (12/9/26): a Program Administrator gets a different letter.
        // The roster version sends people to the ROSTER tab to fill in a
        // profile and tick their specializations, and on to the Specialist
        // and Team Lead FAQs -- none of which a PA has or needs. What a PA
        // needs is the one page they can open and what is on it.
        const isProgramAdmin = target.role === "program_admin";
        let partnerLabel = "your program";
        if (isProgramAdmin) {
          const { data: paPartners } = await adminClient
            .from("program_admin_partners")
            .select("econ_dev_companies(name)")
            .eq("user_id", targetId);
          const names = (paPartners ?? [])
            .map((r: { econ_dev_companies: { name: string | null } | null }) =>
              (r.econ_dev_companies?.name ?? "").trim())
            .filter(Boolean);
          if (names.length) partnerLabel = names.join(", ");
        }
        const inviteRes = await fetch("https://api.resend.com/emails", {
          method: "POST",
          headers: { Authorization: `Bearer ${resendKey}`, "Content-Type": "application/json" },
          body: JSON.stringify({
            from: "NCEG Dashboard <noreply@send.economicgardening.org>",
            reply_to: "egdashboard@economicgardening.org",
            to: [target.email],
            cc,
            subject: isProgramAdmin
              ? "Your access to the NCEG Dashboard"
              : "Welcome to the NCEG Dashboard",
            // Chris, via Greg (10/24/26), supplied this wording and shape:
            // one opening line and then five numbered steps. It replaces
            // eight paragraphs that had each been added for a good reason
            // and together read as a wall. Everything the old version said
            // survives as a step except the 24-hour warning -- see below.
            //
            // The ROSTER step is two bullets in Chris's draft, profile and
            // specializations. Kept as two, because the second is the one
            // with a consequence attached: a work area's Person dropdown
            // offers only the people who ticked that work area, so an
            // unticked profile is invisible to every Team Lead staffing an
            // engagement.
            // ---------------------------------------------------------
            // The notes that used to sit inside this template as HTML
            // comments now live here. They shipped in every message: 1,977
            // of the Program Administrator letter's 4,688 characters were
            // internal commentary, and anyone viewing the source of their
            // welcome email -- a Program Administrator at a partner
            // organisation -- could read Chris quoted and a named
            // specialist's password trouble. Caught 12/21/26 by rendering
            // the template rather than reading it.
            //
            // ON THE EXPIRY BOX. Chris: "We can delete the time limit for
            // changing passwords." The limit is not ours to delete -- it is
            // the project's Email OTP Expiration in Supabase Auth, which has
            // a 24-hour ceiling and cannot be switched off. The sentence
            // naming a number went away in October, and then Brian (via
            // Greg, 10/28/26) opened his welcome note a day later: "I can't
            // create an account, as it says the password reset link has
            // expired." Saying nothing did not remove the limit, it just
            // meant nobody saw it coming. So step 1 says the link is
            // single-use and perishable without naming a number, and the
            // recovery is a box on the page the dead link lands on.
            //
            // ON THE TWO FAQ LINKS in the roster letter. Greg (11/6/26):
            // "for now let's add them both as links in their welcome email
            // when they sign up for the Dashboard roster." Both, not the one
            // matching their role: the roster holds people who do both jobs,
            // and a specialist reading how a Team Lead works the engagement
            // does no harm.
            //
            // ON THE SIGNATURE. Greg (12/21/26), Program Administrator
            // letter only. It goes to somebody outside NCEG and its whole
            // purpose is "click this link and set a password" -- the exact
            // shape people are taught to distrust, arriving from a noreply
            // address on a domain their organisation has never had mail
            // from. A named person at the bottom does more about that than
            // anything else in the message. Chris because he is the
            // relationship with the Programs. Not on the roster letter:
            // different audience, internal. Reply-to deliberately stays
            // egdashboard@ rather than Chris -- a shared box gets answered,
            // an individual inbox is a single point of failure.
            // ---------------------------------------------------------
            html: `
              <p>Hi ${escapeHtml(firstName)},</p>
              ${isProgramAdmin ? `
              <p>You have been given access to the NCEG Dashboard, where we run the Economic
                 Gardening engagements for ${escapeHtml(partnerLabel)}. Your account is ready; you
                 just need a password.</p>
              <ol style="padding-left:20px; line-height:1.7;">
                <li><a href="${escapeHtml(actionLink)}" style="font-weight:700;">Set your password</a>
                    &nbsp;&mdash; do this one first, today: the link is single-use and stops working after a while.</li>
                <li>Bookmark this: <a href="${escapeHtml(siteUrl)}/program_dashboard.html" style="font-weight:700;">${escapeHtml(siteUrl)}/program_dashboard.html</a></li>
                <li>Sign in with this email address: <strong>${escapeHtml(String(target.email))}</strong></li>
                <li>You will see every engagement in your program with the hours allotted, used and
                    remaining on each, and your program&rsquo;s own client application link to pass
                    along to companies you want to put forward.</li>
              </ol>` : `
              <p>Welcome aboard &ndash; you have been added to the NCEG Dashboard, where we run our
                 Economic Gardening engagements. Your account is ready; you just need a password.</p>
              <ol style="padding-left:20px; line-height:1.7;">
                <li><a href="${escapeHtml(actionLink)}" style="font-weight:700;">Set your password</a>
                    &nbsp;&mdash; do this one first, today: the link is single-use and stops working after a while.</li>
                <li>Bookmark this: <a href="${escapeHtml(siteUrl)}" style="font-weight:700;">${escapeHtml(siteUrl)}</a><br />
                    It is where you sign in from now on. Our older address, egdb.netlify.app, still
                    works and brings you to the same place.</li>
                <li>Sign in with this email address: <strong>${escapeHtml(String(target.email))}</strong></li>
                <li>Click the <a href="${escapeHtml(siteUrl)}/team_directory.html"><strong>ROSTER</strong></a> tab and fill in your profile.</li>
                <li>Also check your specialization(s). Team leaders use this when picking their teams.</li>
                <li>Two short FAQs, worth a skim before your first engagement:
                    <a href="${escapeHtml(siteUrl)}/faq_specialists.html"><strong>Specialists</strong></a>
                    &nbsp;&middot;&nbsp;
                    <a href="${escapeHtml(siteUrl)}/faq_team_leads.html"><strong>Team Leads</strong></a></li>
              </ol>`}
              <div style="border:1px solid #d9e0e6; border-left:4px solid #5c7248; border-radius:6px;
                          padding:14px 16px; margin:20px 0; background:#fbfcfa;">
                <p style="margin:0 0 8px; font-weight:700; color:#14304d;">If that link says it has expired</p>
                <p style="margin:0 0 8px;">That is normal &mdash; it works once, and not for long. You do not
                   need to ask anyone for a new one:</p>
                <ol style="margin:0 0 8px; padding-left:20px; line-height:1.7;">
                  <li>Go to <a href="${escapeHtml(siteUrl)}">${escapeHtml(siteUrl)}</a></li>
                  <li>Click <strong>Forgot your password?</strong></li>
                  <li>Enter <strong>${escapeHtml(String(target.email))}</strong></li>
                </ol>
                <p style="margin:0;">A fresh link lands in a minute or two. Open that one straight away and it
                   takes you to the same place. Nothing is lost, and you can do this as many times as you need.</p>
              </div>
              <p>Glad to have you with us.</p>
              ${isProgramAdmin ? `
              <p style="margin-top:18px;">
                Chris Gibbons<br />
                <span style="color:#6b7280;">Founder, National Center for Economic Gardening</span>
              </p>` : ``}
            `,
          }),
        });
        if (!inviteRes.ok) {
          const errText = await inviteRes.text().catch(() => "");
          return jsonResponse({ error: `The link was created but the email failed to send: ${errText}` }, 502);
        }
        return jsonResponse({ ok: true, invited: target.email, cc });
      }

      // ---- Set password ----
      const password = body.password || "";
      if (!targetId || !password) {
        return jsonResponse({ error: "user_id and password are required." }, 400);
      }
      if (password.length < 6) {
        return jsonResponse({ error: "Password must be at least 6 characters." }, 400);
      }

      const { error: pwErr } = await adminClient.auth.admin.updateUserById(targetId, { password });
      if (pwErr) {
        return jsonResponse({ error: pwErr.message }, 400);
      }
      return jsonResponse({ ok: true });
    }

    const email = (body.email || "").trim().toLowerCase();
    const full_name = (body.full_name || "").trim();
    const title = (body.title || "").trim() || null;
    const company_name = (body.company_name || "").trim() || null;
    const phone = (body.phone || "").trim() || null;
    const secondary_email = (body.secondary_email || "").trim() || null;
    const address = (body.address || "").trim() || null;
    const time_zone = (body.time_zone || "").trim() || null;
    const role = body.role;
    const default_specialty = body.default_specialty || null;

    if (!email || !full_name || !role) {
      return jsonResponse({ error: "Email, full name, and role are required." }, 400);
    }
    if (!VALID_ROLES.includes(role)) {
      return jsonResponse({ error: "Role must be 'consultant', 'team_lead', 'super_admin', or 'program_admin'." }, 400);
    }

    // A Program Administrator belongs to a program, not to the roster, so the
    // partner is required and is checked BEFORE an auth account exists --
    // a bad id should not leave a login behind to clean up.
    const partner_id = (body.partner_id || "").trim() || null;
    let partnerName = "";
    if (role === "program_admin") {
      if (!partner_id) {
        return jsonResponse({ error: "A Program Administrator needs a program (partner_id)." }, 400);
      }
      const { data: partner, error: partnerErr } = await adminClient
        .from("econ_dev_companies").select("id, name").eq("id", partner_id).single();
      if (partnerErr || !partner) {
        return jsonResponse({ error: "That program could not be found." }, 400);
      }
      partnerName = partner.name || "";
    }

    const { data: created, error: createErr } = await adminClient.auth.admin.createUser({
      email,
      email_confirm: true, // no email sent
    });

    if (createErr || !created?.user) {
      return jsonResponse({ error: createErr?.message || "Couldn't create the account." }, 400);
    }

    // A Program Administrator gets the caller's organization_id like anyone
    // else -- users.organization_id is NOT NULL, so there is no choice -- and
    // it is not what keeps them out of everything.
    //
    // is_org_member(organization_id) is the one RLS helper that never looked
    // at role, and nine policies call it: every partner's budget, hourly rate
    // and set-up fee; every partner contact at all 38 programs; the whole team
    // roster; specialties, resource templates and org settings. It now
    // excludes 'program_admin' outright, so the role is what closes those, not
    // a null column somebody could fill in later by hand. These pages ship the
    // anon key in their source, so RLS is the only wall there is.
    //
    // What a PA can see comes from get_program_admin_view() and nowhere else.
    const { error: insertErr } = await adminClient.from("users").insert({
      id: created.user.id,
      organization_id: callerProfile.organization_id,
      role,
      full_name,
      title,
      company_name,
      email,
      phone,
      secondary_email,
      address,
      time_zone,
      default_specialty,
    });

    if (insertErr) {
      // Don't leave an orphaned login with no profile behind — clean it up
      // so a retry with the same email doesn't collide with "already exists".
      await adminClient.auth.admin.deleteUser(created.user.id);
      return jsonResponse({ error: insertErr.message }, 400);
    }

    // The link that decides what this PA can see. Without it the account
    // signs in and sees an empty program list, so a failure here rolls the
    // whole thing back rather than leaving a login that looks broken.
    if (role === "program_admin") {
      const { error: linkRowErr } = await adminClient.from("program_admin_partners").insert({
        user_id: created.user.id,
        partner_id,
        created_by: userData.user.id,
      });
      if (linkRowErr) {
        await adminClient.from("users").delete().eq("id", created.user.id);
        await adminClient.auth.admin.deleteUser(created.user.id);
        return jsonResponse({ error: `Couldn't link them to ${partnerName}: ${linkRowErr.message}` }, 400);
      }
    }

    return jsonResponse({ id: created.user.id });
  } catch (e) {
    return jsonResponse({ error: e instanceof Error ? e.message : "Unexpected error." }, 500);
  }
});
