// team-chat-notify -- emails a new Team Chat message to that engagement's team.
//
// Greg (29/12/26): "Can we set it up so that if someone enters a new Team Chat
// the client name and the message update gets emailed to the EG Team. Not the
// admins."
//
// client_control_center.html, where Team Chat was built on 12/11/26, already
// said this would come: "In-app only to start, his call, made with the sign-in
// figures in front of him: of 27 active roster members, one had signed in
// within two days, eight were 16-31 days out, and eight had never signed in at
// all... Email on post is the obvious next step if that turns out to matter."
// It mattered.
//
// WHO GETS IT. Everyone assigned to that engagement, minus the person who
// wrote it, minus every Admin -- Greg's "not the admins" is taken literally,
// so Chris, Rita and Greg are skipped even on engagements where they hold the
// Admin or QC slot. That audience deliberately matches the RLS on
// client_messages (is_super_admin() OR is_assigned_to_client()), less the
// admins: nobody is emailed a message they could not open in the app. The
// author is the one exception, copied at the bottom -- see the cc below.
//
// WHY THE BROWSER CALLS THIS, rather than a database trigger. A trigger would
// need pg_net and a shared secret living in two places. This is called right
// after the insert with the poster's own session, exactly like
// admin-approve-application, and it proves who is calling by requiring that
// the caller BE the message's author -- you can only announce your own
// message. The cost is that a tab closed in the half-second after posting
// sends no email. The message itself is already saved, and a missed
// notification is not a missed message.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

// The message body is whatever a colleague typed, and it goes into an HTML
// email. A stray ampersand would break the markup around it without anyone
// trying; anything worse is why this is not optional.
function escapeHtml(s: string) {
  return String(s ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] as string));
}

const DASHBOARD = "https://dashboard.economicgardening.org";

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (req.method !== "POST") return jsonResponse({ error: "POST only" }, 405);

  let messageId = "";
  try {
    const body = await req.json();
    messageId = String(body?.message_id ?? "");
  } catch {
    return jsonResponse({ error: "Expected JSON with message_id." }, 400);
  }
  if (!messageId) return jsonResponse({ error: "message_id is required." }, 400);

  const url = Deno.env.get("SUPABASE_URL")!;
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;

  // Who is calling. verify_jwt has already rejected anything unsigned; this
  // turns the token into a user id.
  const authHeader = req.headers.get("Authorization") ?? "";
  const asCaller = createClient(url, Deno.env.get("SUPABASE_ANON_KEY")!, {
    global: { headers: { Authorization: authHeader } },
  });
  const { data: { user } } = await asCaller.auth.getUser();
  if (!user) return jsonResponse({ error: "Not signed in." }, 401);

  const sb = createClient(url, serviceKey);

  const { data: message, error: msgErr } = await sb
    .from("client_messages")
    .select("id, client_id, author_id, body, created_at")
    .eq("id", messageId)
    .maybeSingle();
  if (msgErr) return jsonResponse({ error: msgErr.message }, 500);
  if (!message) return jsonResponse({ error: "No such message." }, 404);

  // The whole authorisation model: announce your own message, nobody else's.
  // Without this, knowing a message id would let anyone replay a notification
  // at that engagement's team.
  if (message.author_id !== user.id) {
    return jsonResponse({ error: "You can only send a notice for your own message." }, 403);
  }

  const [{ data: client }, { data: author }] = await Promise.all([
    sb.from("clients").select("id, name").eq("id", message.client_id).maybeSingle(),
    sb.from("users").select("id, full_name, email").eq("id", message.author_id).maybeSingle(),
  ]);
  if (!client) return jsonResponse({ error: "No such engagement." }, 404);

  // The engagement's own team. A person can hold more than one work area on
  // the same engagement, hence the dedupe by id further down.
  const { data: assigned, error: asgErr } = await sb
    .from("client_assignments")
    .select("user_id, users(id, full_name, email, role, archived_at, is_house_account)")
    .eq("client_id", message.client_id)
    .not("user_id", "is", null);
  if (asgErr) return jsonResponse({ error: asgErr.message }, 500);

  const seen = new Set<string>();
  const recipients: { name: string; email: string }[] = [];
  for (const row of assigned ?? []) {
    const u = (row as Record<string, unknown>).users as
      | { id: string; full_name: string; email: string; role: string; archived_at: string | null; is_house_account: boolean | null }
      | null;
    if (!u || !u.email) continue;
    if (u.id === message.author_id) continue;      // you know what you wrote
    if (u.role === "super_admin") continue;        // "Not the admins"
    if (u.archived_at) continue;                   // off the roster
    if (u.is_house_account) continue;              // nobody reads it
    if (seen.has(u.id)) continue;                  // two work areas, one person
    seen.add(u.id);
    recipients.push({ name: u.full_name, email: u.email });
  }
  if (!recipients.length) return jsonResponse({ sent: 0, reason: "No one else to tell." });

  // Greg (29/12/26): "i've done a couple of them and i don't get a copy to
  // confirm that the email went out and that i typed it correctly. we should
  // also copy the sender of a team chat."
  //
  // Copied rather than addressed, so it reads as a receipt rather than as mail
  // sent to yourself. Taken from the author row rather than from the loop
  // above, which drops the author twice over -- once for being the author and
  // again if they are an Admin, which is how Greg and Rita posting on an
  // engagement would otherwise get nothing at all.
  const cc = author?.email ? [author.email] : [];

  const resendKey = Deno.env.get("RESEND_API_KEY");
  if (!resendKey) return jsonResponse({ error: "RESEND_API_KEY is not set." }, 500);

  const authorName = author?.full_name || "A team member";
  const when = new Date(message.created_at as string).toLocaleString("en-US", {
    timeZone: "America/New_York",
    month: "long", day: "numeric", hour: "numeric", minute: "2-digit",
  });
  const link = `${DASHBOARD}/client_control_center.html?client=${client.id}`;

  // Plain and short on purpose. The message itself is the point, and it is
  // quoted in full so nobody has to sign in to find out whether it concerns
  // them -- which, given how little the roster signs in, is the reason this
  // function exists at all.
  const html = `
<div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.6;color:#1f2937;">
  <p style="margin:0 0 4px;color:#6b7280;font-size:13px;">Team Chat &middot; ${escapeHtml(client.name as string)}</p>
  <p style="margin:0 0 14px;"><strong>${escapeHtml(authorName)}</strong> <span style="color:#6b7280;">&middot; ${escapeHtml(when)} ET</span></p>
  <div style="border-left:3px solid #5c7248;padding:2px 0 2px 14px;margin:0 0 18px;white-space:pre-wrap;">${escapeHtml(message.body as string)}</div>
  <p style="margin:0 0 18px;">
    <a href="${link}" style="background:#5c7248;color:#fff;text-decoration:none;padding:10px 18px;border-radius:6px;display:inline-block;font-weight:600;font-size:14px;">Reply in the Dashboard</a>
  </p>
  <p style="margin:0;color:#6b7280;font-size:12.5px;">
    You are getting this because you are on the ${escapeHtml(client.name as string)} engagement.
    Replying to this email reaches ${escapeHtml(authorName)} and the rest of the team, but it will not
    appear in the Team Chat &mdash; use the button so the thread stays with the engagement.
  </p>
</div>`;

  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${resendKey}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from: "NCEG Dashboard <noreply@send.economicgardening.org>",
      // So a reply lands on the person who wrote it rather than a no-reply
      // box. Reply-all then mirrors the thread's own audience.
      reply_to: author?.email || "egdashboard@economicgardening.org",
      to: recipients.map((r) => r.email),
      cc,
      subject: `[Team Chat] ${client.name} \u2014 ${authorName}`,
      html,
    }),
  });

  if (!res.ok) {
    const detail = await res.text();
    return jsonResponse({ error: "Resend refused it.", detail }, 502);
  }
  return jsonResponse({ sent: recipients.length, to: recipients.map((r) => r.email), cc });
});
