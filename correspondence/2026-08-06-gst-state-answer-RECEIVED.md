# GST registration state - ANSWER RECEIVED (WhatsApp, 2026-08-05 evening)

Ask: correspondence/2026-08-05-gst-state-whatsapp-DRAFT.md (sent 2026-08-05).

## The answer

Pooja Shedge, WhatsApp 2026-08-05 21:25: "kolkatta GST", followed 21:26 by
the GST registration certificate PDF ("GST-Certificate-Shrigoda-Kolkata
(5) (1).pdf"), saved by Tanish into the protected `client_data/` drop
(gitignored - real client document, never tracked).

## First-hand verification (certificate text layer read 2026-08-06)

- GSTIN: 19ABHCS7367M1ZF -> state prefix 19 = West Bengal
  (models.IndianState WB = '19' - the platform's own statutory list)
- Registered address on the certificate: Kolkata, West Bengal, 700072
- Legal Name on the certificate: SHRIGODA INSURANCE BROKERS LIMITED
  (the client group's broking entity; the payout documents' branding
  question is a separate, already-recorded U-10 follow-up)

The chat answer and the certificate agree; no assumption was needed and
Maharashtra was never defaulted (the s47 no-safe-default design held:
until tonight the hosted document printed "Not on record").

## The act taken on this basis (runbook act 5, session 68)

Tanish ran, over the external DATABASE_URL per the runbook vector:

    set_document_config --key HOME_STATE_CODE --value 19
      --effective 2026-07-01 --note "Finance-confirmed: Pooja WhatsApp
      2026-08-05 21:25 'kolkatta GST' + GST certificate 19ABHCS7367M1ZF
      (SHRIGODA INSURANCE BROKERS LIMITED, Kolkata, West Bengal) in
      client_data"

Output: `Set HOME_STATE_CODE = '19' effective 2026-07-01 (row 1, audited).`
Row 1 = the FIRST DocumentConfig row on the hosted DB (no dev fixture to
supersede there).

Consequence: partner payout advices resolve place-of-supply from West
Bengal - a West Bengal partner prints CGST+SGST, any other state prints
IGST, a partner with no state on record still prints the WITHHELD marker
loudly. The runbook's remaining act-5 evidence item (an advice preview
showing the split actually rendering) lands with act 6's first real
generate - no payout batch exists on the hosted DB to preview yet
(fixtures retired s68).

Also on the same chat (recorded, no act): the vendor-API three money keys
(GST Registered / Partner Type / Status for TDS) are STILL not live -
Pooja is checking with IT ("Okay let me check with them", 12:09); the
June closure file was requested for testing alongside July.
