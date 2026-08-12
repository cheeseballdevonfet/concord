# WhatsApp reply to Pooja: what we actually need on SME (item 2) and HDFC ERGO (item 3)

> **STATUS: SENT 2026-08-12 by Tanish from his own WhatsApp, TO POOJA** -
> confirmed in-session, verbatim: "sent the message 2 pooja". Filename and
> header stamped together in the same commit (AUD-G4-001: the signals must
> never disagree). The send was Tanish's own act from his own client; the
> platform dispatched nothing (seam (b) untouched).
> Authored s94 (2026-08-12).
>
> **Recipient: POOJA.** Corrected in-session by Tanish before the send,
> verbatim: "it was answered by pooja". An earlier version of this draft
> addressed Deepak Sir on the strength of the s93 follow-on 6 record (the
> item-14 nudge WAS sent to Deepak); the answers came back from Pooja. See
> the provenance note below - this correction reaches further than this file.
>
> Her two messages, verbatim (2026-08-12, 12:22 + 12:26):
> *"from this 'Could you send the mapping - which segment value corresponds
> to which SME grid row? If a single segment can map to more than one row,
> please tell us what decides it.' what do you actually want"* and
> *"The grid splits HDFC ERGO across five rows ... Let me know what info you
> wnat from me so that we can close this asap"*
>
> **Our item-2 ask was wrong and she was right to push back.** It asked which
> *segment value* maps to which SME row. Checked first-hand against the July
> book this session: the `segment` column is **empty on all 9 SME rows**
> (`Policy.segment == ''`), so there are no segment values to map. The real
> question is per-policy: which SME line is each of these 9. Do not repeat
> the original phrasing.
>
> **Part of item 2 is OURS, not hers - do not ask for it.** The SME
> insurer->category table (`sme_insurer_category`, 16 entries) is keyed on
> the rate book's short spellings ('Tata Aig', 'ICICI', 'Hdfc'); our policies
> carry the master's canonical long names, so the category leg fails on a
> name-spelling gap we close ourselves with `map_grid_names`. Only **IndusInd
> and Care Health** are genuinely absent from that table - those two are a
> real question.
>
> Tone per the standing rule: ASK, never teach. No grid internals, no row
> tokens, no explanation of why we cannot derive it. She asked what we want;
> give exactly that.

---

## PROVENANCE NOTE - this correction reaches past this file

If the same thread carried the item-14 answers (SAC 9983 / "Insurance payout
will be from shrigoda insurance brokers limited mumbai gst 27ABHCS7367M1ZI"),
then those are **Pooja's** answers too, and two records need the same fix
before they harden:

1. `correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md` -
   item 14 must be logged against Pooja, not Deepak.
2. **The same-source contradiction is now the live question.** Pooja on
   2026-08-05 21:25 sent "kolkatta GST" + the certificate `19ABHCS7367M1ZF`
   (West Bengal). Pooja on 2026-08-12 says the payout is raised from
   **Mumbai, `27ABHCS7367M1ZI`** (Maharashtra). Same person, same PAN
   `ABHCS7367M`, two registrations, opposite answers five days apart.
   The Mumbai line is payout-specific and almost certainly the operative one
   - but it flips the printed GST split on 30 of the 51 known-state partners,
   so it takes one confirming line before we change the config, NOT an
   assumption. See the separate item-14 draft; do not fold that ask into
   this message.

---

## The message (paste as-is)

Thanks Pooja, and sorry - the SME question was badly worded from our side.

Simpler version. For SME we just need to know, for each policy, **which SME
line it belongs to** - Fire, Mega, IAR, CAR/EAR, CPM, Group Mediclaim,
Liability, Marine, Burglary, Jewellers Block, and so on. The segment column
came through blank in the July file, so we have nothing to go on.

There are only **9 SME policies** in July. I'll send you the list in a moment
with policy number, insurer and premium - if you can write the line against
each one, that closes it. And if there's a column you can add to the closure
export that carries this going forward, even better - tell me which one and
we'll read it from next month.

Two of them are IndusInd and Care Health - for SME, are those Category A or
Category B?

On **HDFC ERGO health**: from the file we can tell Optima Secure from the
plan name. What we can't tell is the other two - whether a policy is
**preferred or non-preferred**, and whether it's **with or without
deductible**. Is either of those something you can add as a column, or is
there a rule we can apply? There are only 3 HDFC health policies in July, so
if it's easier just tell me which of the five HDFC rows each of those three
sits on and we'll take the rule separately.

That's everything on those two.

---

## The 9 SME policies - the fill-in list to send with it

Send as a WhatsApp table/photo or a small sheet. Figures re-derived
first-hand from the local July cycle this session; total Rs 7,06,400.94.

| # | Policy no | Insurer | Partner | Net premium | SME line? |
|---|-----------|---------|---------|------------:|-----------|
| 1 | 0239922157 | Tata AIG | Money2me Finance Private Limited | 3,89,830.51 | |
| 2 | 0239921479 | Tata AIG | Nuarch Fintech Private Limited | 1,63,668.64 | |
| 3 | NI5130007328 | Tata AIG | Sampat Investment | 85,500.00 | |
| 4 | 0239922493 | Tata AIG | Money2me Finance Private Limited | 30,508.47 | |
| 5 | 4011/E/448187453/00/000 | ICICI Lombard | Bluegrid Financial Services LLP | 30,000.00 | |
| 6 | 1030/399366857/01/000 | ICICI Lombard | Param Investopedia Private Limited | 3,000.00 | |
| 7 | 150162621240028897 | IndusInd | Prithvi Money IMF Pvt. Ltd | 2,500.00 | |
| 8 | B6366274 | Care Health | Finipm One Technologies Pvt Ltd | 834.00 | |
| 9 | 150122629110000867 | IndusInd | Prithvi Money IMF Pvt. Ltd | 559.32 | |

Note: policy 8 is stored as `` `B6366274 `` - the leading backtick is an
Excel text marker carried in from the source export. Send it to her WITHOUT
the backtick; the cleanup on our side is a separate item.

## The 3 HDFC ERGO health policies - if she prefers per-policy

| # | Policy no | Business | Sum insured | Net premium | Plan name in file |
|---|-----------|----------|------------:|------------:|-------------------|
| 1 | 2800000046893900 000 | Fresh Multi-Year | 15,00,000 | 62,221.00 | OPTIMA SECURE PLUS |
| 2 | 2856 2055 1857 5703 000 | Renewal | 25,00,000 | 58,993.00 | *(none given)* |
| 3 | 2856 2087 9206 0300 000 | Portability | 15,00,000 | 29,060.00 | Optima Secure |

Policy 1 is also the multi-year tenure question (mail item 6) - do not merge
the two asks in one message; that item is already with her separately.

## What this unblocks

- SME: Rs 7,06,400.94 of July premium, the largest single blocked line.
- HDFC ERGO health: 3 policies, Rs 1,50,274.00 of July premium. The rate
  spread across the five rows is material (8% to 21%), so a guess here is
  not acceptable - it stays held until answered.

## Deliberately NOT in this message

- The insurer->category spelling gap for Tata AIG / ICICI / HDFC. Ours to
  fix, no client input needed.
- Any grid row token or internal category name.
- The multi-year tenure ask (already open as item 6).
- The 27-vs-19 GST state. It rides the item-14 thread and now needs its own
  confirming line (see the provenance note) - not folded in here.
