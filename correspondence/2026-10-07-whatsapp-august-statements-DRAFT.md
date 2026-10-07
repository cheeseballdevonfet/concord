# WhatsApp to Pooja - August statements and five partner names - draft

> **STATUS: DRAFT - SUPERSEDED, never sent. Folded into
> `2026-10-07-whatsapp-august-all-DRAFT.md` the same day (Tanish asked for
> one message).** Follows her reply of 2026-10-07 15:49
> (`2026-10-07-pooja-whatsapp-august-pending-RAW.md`).
>
> **ASK 1 - WHY IT IS NOT A RE-ASK.** She wrote "I gave you a topup for the
> same . We have already shared those". Measured the same day: every
> statement file on disk and every loaded statement run is July's; the two
> zips are one package; 12 of the August file's 217 payable-partner
> policies appear on a loaded statement. Her answer and what we hold do
> not agree (C-10), so the message says what we hold and asks for the
> August set.
>
> **ASK 2 - WHERE IT COMES FROM.** Five of the 13 August names not
> resolving are partners ALREADY in the master (from the partner API)
> under a longer name: ids 60, 79, 27, 58, 75 on local. The partner type
> agrees between the master and her August rows on all five; GST status
> and TDS agree on four (the fifth is ROTARY, below). A name is never
> matched by guess, so each pair is put to her as a yes / no. Her Partner Naming sheet has one name column - it lists the
> short names and maps none of them to the long ones.
>
> **NOT ASKED - ROTARY's GST status.** The master (from the API, with a
> GSTIN) holds the RI Zones partner as GST registered; her August rows and
> her Partner Naming sheet say Non-GST. That is settled by her own rule -
> GST status rides the API's "GST Registered" column (2026-08-03) and the
> API is the source of truth going forward (D-67). Its TDS is the same
> shape: her rows are blank, her sheet says 1%, the master holds an
> organisation (2%) - the entity test (finance 2.10) and the API govern. So it is TOLD to her in
> one line, not asked: she can correct the API if it is the one that is
> wrong.
>
> NOT ASKED: the other 8 names (not in the master) - the partner API pull
> answers them (D-67, her "okay" of today).

---

Thanks Pooja. Two quick ones:

**1. August statements.** What we have from you is the July set - the 17
files of 27-Aug, plus Manipal and Raheja. Only 12 of the 217 August
policies are on them. If an August set was sent, it has not reached us -
could you send it again? If it is not ready yet, tell us when.

**2. Same partner? Yes or no for each.**
a) ROTARY = Beyondsure - An initiative by RI Zones 4, 5, 6 and 7
b) RDS Fintech LLP (RDSFIN) = RDS Fintech LLP
c) ASP Financial Services = ASP FINSERV PRIVATE LIMITED
d) Centrum = Centrum Insurance Brokers Limited
e) EZY MONEY = Ezymoneydeals Capital Private Limited

FYI: the partner API shows ROTARY as GST registered, so Concord adds GST
for it. Your August file shows Non-GST. If the API is wrong, please get it
corrected there.

Thanks!

---

## ask_check stamp

Command: `python scripts/ask_check.py
correspondence/2026-10-07-whatsapp-august-statements-DRAFT.md`, run
2026-10-07 on this text: **2 asks vs 459 recorded answers, 1 flagged (ask
2).** Every cited line opened and read.

- Ask 1 (August statements): not flagged. Her answer of today is on the
  index as AMBIGUOUS, with the measurement; the message quotes what we
  hold and asks for the August set (C-10).
- Ask 2 (five name pairs): three flags, and all three matched on the FYI
  line the checker reads as part of this ask (GST / partner API): her
  11-Aug note that six partners' GST status was "yet to be updated in our
  API", the Shrigoda Mumbai GSTIN line, and her 3-Aug "GST Registered"
  column. None maps a short name to a long one. The FYI line itself
  applies those answers (the API governs) and asks nothing. SURVIVES.
