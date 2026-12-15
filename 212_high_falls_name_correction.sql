-- 212_high_falls_name_correction.sql
--
-- Greg, forwarding Rita's go-ahead (12/15/26): the GRE engagement entered as
-- "Hill Falls Print Solutions" is really "High Falls Print Solutions".
--
-- Greg to Rita, 12/15/26: "Travin Shelton asked me to work on 'NEW EG Project
-- - (GRE) - High Falls Print Solutions' engagement. The dashboard lists this
-- account as Hill Falls Print Solutions. The website and all the supporting
-- documents from the client including their corporate PPT and the discovery
-- discussion refer to the company as High Falls Print Solutions."
-- Rita: "Go ahead and have AI change it."
--
-- Typed wrong on the application, which is where the engagement's name comes
-- from, so it had propagated. Every text column in every base table was
-- scanned for it -- twice, because the first pass searched "Hill Falls" with
-- a space and missed the two columns that store it squashed together.
--
-- Changed:
--   clients.name                      Hill Falls -> High Falls
--   client_applications.company_name  Hill Falls -> High Falls   (the source)
--   notifications.message             the "New Application:" line, so the
--                                     notification and the record it points
--                                     at do not name two different companies
--
-- NOT changed, on Greg's call (12/15/26):
--   clients.slug                 hillfallsprintsolutions
--   client_share_links.subdomain hillfallsprintsolutions
--
-- That subdomain is the client's live dashboard address
-- (dashboard.economicgardening.org/c/<subdomain>; get_client_public_view
-- resolves by client_share_links, not by clients.slug). client_share_links
-- has a UNIQUE index on client_id, so there is no way to add the corrected
-- address alongside the old one -- changing it would retire the old URL
-- outright, and nothing records whether that link has already been emailed:
-- the composers hand off to Outlook and no view is logged. The page itself
-- now reads "High Falls Print Solutions", which is the part the client sees.
--
-- Applied 12/15/26. Safe to re-run.

update clients
   set name = 'High Falls Print Solutions'
 where name = 'Hill Falls Print Solutions';

update client_applications
   set company_name = 'High Falls Print Solutions'
 where company_name = 'Hill Falls Print Solutions';

update notifications
   set message = replace(message, 'Hill Falls Print Solutions', 'High Falls Print Solutions')
 where message like '%Hill Falls Print Solutions%';
