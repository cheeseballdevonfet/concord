# WhatsApp nudge - the last two document fields (to Deepak Sir)

> **STATUS: SENT 2026-08-12 by Tanish from his own WhatsApp, TO DEEPAK SIR**
> - confirmed in-session, verbatim: "the whatsapp msg is sent" + "to deepak"
> (WORKLOG s93 follow-on 6). Filename, header, outbound record and ledger
> updated together in one commit (AUD-G4-001: the signals must never
> disagree).
> Authored s93 (2026-08-12) at his request ("make me a whatsappp nudge msg
> for this Chase item 14 with Sir").
>
> **Recipient: Deepak Sir (finance), direct - not routed via Pooja.** The
> draft offered either route; Tanish chose the direct one.
>
> **Answers go in**
> `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md`
> against item 14, which this nudge NARROWS (see below). This file records
> what was ASKED and is not edited again.
>
> SEAM (b): sent by Tanish from his own WhatsApp. The platform dispatched
> nothing - no send path exists.

## Read this before sending - the ask is NARROWER than item 14 was

Item 14 of the 2026-08-12 mail opened with "Which state is BeyondSure
registered in for GST?". **That was already answered and should not have
been asked.** Pooja answered it on WhatsApp 2026-08-05 21:25 ("kolkatta
GST") and sent the GST certificate the same minute; the certificate was
read first-hand on 2026-08-06 (GSTIN 19ABHCS7367M1ZF, prefix 19 = West
Bengal) and the value was applied to the hosted platform under runbook act
5. Verified again today: hosted `HOME_STATE_CODE = '19'`.

So this nudge deliberately does NOT re-ask the state - it says out loud that
the state is settled, so nobody goes hunting for an answer they already
gave. What is genuinely still owed, and unset on BOTH instances 21 days
after being requested (audit AUD-D3-001):

1. `HSN_SAC_CODE` - the HSN/SAC code the payout advice prints
2. `PAYMENT_TERMS` - the payment-terms line

Plus one question the certificate itself raised and which has never been
put to them directly: the certificate's legal name is **SHRIGODA INSURANCE
BROKERS LIMITED**, not BeyondSure. Which name should the outbound documents
carry? (This is the U-10 branding follow-up, still open.)

None of the three changes a single rupee - they decide what the document
SAYS, not what it pays.

## Recipient

Deepak Sir (finance decisions have been routed to him throughout - the
rounding decision, the MIS format, the motor deferral). Send to Pooja
instead if she is the faster route to him; the wording works either way.

---

## The message (copy from here)

Good morning Deepak Sir.

One small thing pending from our side, whenever you get a moment.

We are ready to generate the July partner payout documents. To print them we need two lines that only you can confirm:

1. The HSN/SAC code to show on the document
2. The payment terms line (for example, "payable within 30 days")

And one check - the GST certificate we have is in the name SHRIGODA INSURANCE BROKERS LIMITED. Should the payout documents print that name, or BeyondSure?

The GST state is already settled from Pooja's earlier reply (Kolkata, West Bengal) - nothing needed there.

None of this changes any amount, only what appears on the document. Once we have it, the July payout advices are ready.

Thanks Sir.

---

## After the answer lands

- Log it in
  `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md`
  (item 14), then apply via `manage.py set_document_config` - the ONLY
  write path - on BOTH instances.
- SEPARATELY, and needing no answer from anyone: **local
  `HOME_STATE_CODE` is still the dev fixture `'27'` (Maharashtra), which
  the audit calls not merely different but WRONG** (AUD-G1-010). The
  correct certificate-verified `'19'` is already on hosted. Applying it
  locally is a one-command act on an answer received a week ago.
