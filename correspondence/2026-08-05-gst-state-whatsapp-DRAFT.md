# WhatsApp draft - BeyondSure GST registration state (2026-08-05)

> Purpose: the one input that gates runbook act 5 (place-of-supply on the
> partner payout advice). Tanish sends on WhatsApp to finance (Pooja).
> ASK only, per the client-mail tone rule. We print exactly what they
> confirm - never an assumed state.

---

## PASTE FROM HERE

Hi Pooja, one small detail needed for the partner payout advice document:
which state is BeyondSure's GST registration in (the state on our GSTIN)?
The document prints the place of supply based on it, so we will set exactly
what you confirm. If we hold more than one GST registration, please tell me
which one applies to partner payouts.

## PASTE END

---

Once the answer lands (screenshot or text), it becomes the written basis
for runbook act 5: `set_document_config --key HOME_STATE_CODE --value
<code> --effective 2026-07-01 --note "Finance-confirmed <date>"`.
