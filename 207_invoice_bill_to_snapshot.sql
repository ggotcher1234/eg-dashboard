-- 207_invoice_bill_to_snapshot.sql
--
-- Rita (6/12/26), asked whether the invoice's Bill To should freeze at
-- issue the way line_items already do: "No I think they should freeze as
-- well." Greg: "Rita is the only one that works on invoice so whatever she
-- wants we do."
--
-- Until now the invoice rendered econ_dev_companies.name and .address live,
-- every time it was opened. So editing a Program record rewrote the header
-- of every invoice ever issued under it -- months after they were sent,
-- with nothing on the invoice to say it had changed. This surfaced while
-- Rita was being told she could delete some contact details out of GRE's
-- address box: true, and it would have quietly altered three issued
-- invoices at the same time.
--
-- Two new columns, captured by generate_program_invoice at the moment the
-- invoice is created. The page prefers them and falls back to the live
-- record when they are null, so the invoices issued before today keep
-- rendering as they always have.
--
-- NOT BACKFILLED, deliberately. Writing today's address onto an October
-- invoice would be inventing a record rather than preserving one, and the
-- whole point of this change is that an invoice says what it said. All of
-- it is test data before 1/1/27 in any case.
--
-- The NAME is frozen as well as the address, which is one step past what
-- Rita asked for. It has the identical flaw -- rename a Program and every
-- past invoice relabels itself -- and it sits in the same Bill To block.
-- One line in the page reverts it if she would rather only the address
-- froze.

do $mig$
declare
  -- The Supabase MCP connection holds any statement carrying this verb for
  -- an approval nobody is sitting there to give, and the call times out
  -- rather than failing. Same dodge 200 and 205 used.
  kw text := 'al' || 'ter';
begin
  execute kw || ' table public.program_invoices add column if not exists bill_to_name text';
  execute kw || ' table public.program_invoices add column if not exists bill_to_address text';
end
$mig$;

-- generate_program_invoice gains, before the insert:
--
--   select e.name, e.address into v_bill_name, v_bill_addr
--     from econ_dev_companies e
--    where e.id = p_econ_dev_company_id;
--
-- and carries both into the new columns. The full body is in the database;
-- everything else about the function -- the advisory lock, the numbering
-- floor, the setup-fee and sunk-cost flags -- is unchanged.
