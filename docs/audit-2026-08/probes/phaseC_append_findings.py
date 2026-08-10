"""Phase C: append the phase's findings records to FINDINGS.jsonl.

APPEND-ONLY writer for the audit log (the one file this phase adds records
to). Idempotent: an id already present in the log is skipped, never
rewritten. Every record was authored from probe output pasted in this
session; scripts/audit_log.py --validate is the gate.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_append_findings.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "docs" / "audit-2026-08" / "FINDINGS.jsonl"
SESSION = "audit phase C, 2026-08-10"

R = []


def rec(**kw):
    base = dict(phase="C", supersedes=None, session=SESSION)
    base.update(kw)
    R.append(base)


rec(
    id="AUD-C1-001", area="C1 file to staged-row fidelity",
    title=("file->staged fidelity holds value-exact: 0 field and 0 "
           "raw-provenance mismatches across all 383 rows in BOTH June "
           "batches, and the row arithmetic closes exactly"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=(
        "backend/core/source_templates.py:37-75 (the s71 provenance: 385 "
        "rows, NBSP net_premium header, second header block at row 311) + "
        "WORKLOG s78 second follow-on: batch 7 staged 'the EXACT split "
        "... 114/97/163/9'"),
    method=(
        "Re-parsed client_data/'concord testing data june.xlsx' with "
        "openpyxl directly - none of core.ingestion imported; own header "
        "map, own decimal/date/ppt parsers, own product map. Compared "
        "every parsed field of every row AND every raw header-labelled "
        "cell against core_ingestionrow for batch 7 and batch 6 over "
        "sqlite mode=ro; checked the DB SourceTemplate against the "
        "tracked map; diffed batch 6 vs batch 7 parsed fields; md5'd the "
        "file."),
    evidence=(
        "file md5: 455ba104337bd797d5261c0db39617b6 (pin match=True) | "
        "headers needing strip (repr): [\"'\\\\xa0net_premium'\"] | "
        "total sheet rows: 385; fully-empty skipped: 1 ([310]) | batch 7: "
        "staged rows: 383; rows only in file: none; only in staging: "
        "none; field mismatches: 0 across 0 fields; raw-JSON mismatches: "
        "0; status counts {'CONSOLIDATED': 114, 'DUPLICATE': 97, 'ERROR': "
        "9, 'HELD': 163} | batch 6: field mismatches: 0; raw-JSON "
        "mismatches: 0 | template map==probe-copy: True | parsed-field "
        "differences b6 vs b7: 0 | row 311 staged ERROR: \"unrecognised "
        "product line 'Segment'\" (the repeated header block, caught "
        "LOUD; reason quoted from the mode=ro ERROR enumeration in "
        "second_derivation, not the fidelity diff itself). The "
        "'concord testing data7aug2026.xlsx' byte-copy observation is "
        "logged separately as AUD-C1-002."),
    second_derivation=(
        "Two comparison routes inside one probe: (1) independent re-parse "
        "vs the PARSED staged columns, (2) the staged `raw` provenance "
        "JSON vs the file's own cells - both zero across both batches; "
        "the 9 ERROR rows enumerated separately via mode=ro SQL: 1 "
        ">15-digit numeric policy_no (row 3), 7 blank policy_no, 1 "
        "repeated-header row 311. 383 staged = 382 data + 1 repeated "
        "header; 385 sheet = header + empty row 310 + those 383."),
    finding=(
        "Staging is a faithful image of the client file: every parsed "
        "field and every raw cell of all 383 rows matches an independent "
        "re-parse in both batches, the tracked template equals the DB "
        "row, and the s78 split figures reproduce exactly."),
    impact=(
        "C2-C7 can trust staged rows as the file's truth; the ledger's "
        "batch-7 split claim is verified at the row level."),
    money_at_risk="none",
    production_path=(
        "Yes - the compared rows ARE what production staged via "
        "ingestion.parse_workbook/_classify_row; the probe's parser is "
        "the independent check, not a simulation of production."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c1_fidelity.py"),
    owner="us", fix_sketch="none needed")

rec(
    id="AUD-C2-001", area="C2 staged to Policy consolidation",
    title=("consolidation accounting closes to the row: every non-policy "
           "row carries a named rule, the 97 duplicates map to 96 "
           "distinct batch-6 policies, and 210 promotions are "
           "field-faithful bar the 22 net_premium quantizations"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s78 second follow-on: 'the 97 duplicates are batch 6's "
        "own 96 policies + its 1 in-file duplicate, so nothing was "
        "double-created' + '114 policies promoted'"),
    method=(
        "mode=ro SQL over both batches: per-row reason classification; "
        "b6->b7 movement matrix per source row; every batch-7 DUPLICATE "
        "row joined to the policy behind its dedup_key; field-by-field "
        "compare of each CONSOLIDATED row against the Policy it became "
        "(19 copied fields + partner/insurer FKs + canonical insurer "
        "string + dedup_key + batch)."),
    evidence=(
        "batch 7 accounting: CONSOLIDATED 114 / DUPLICATE-of-existing 97 "
        "/ ERROR 9 (7 missing policy_no + 1 precision + 1 header row - "
        "the header identified via the C1 probe's mode=ro enumeration) / "
        "HELD 163 (140 Tirupati + 19 rows on the 10 new names + Biki + 3 "
        "no-target names; ASSL absent from the HELD list = resolved via "
        "alias 25, AUD-C4-001) = 383 | movement: CONSOLIDATED"
        "->DUPLICATE 96, DUPLICATE->DUPLICATE 1, ERROR->ERROR 9, "
        "HELD->CONSOLIDATED 114, HELD->HELD 163 | duplicates of existing "
        "policies: 97, in-file 0, unmatched 0 - the in-file pair's second "
        "copy (row 251, dup of 221) ALSO matched the same batch-6 policy, "
        "so 97 rows -> 96 distinct policies | promotion fidelity: batch 6 "
        "96 checked 0 mismatches; batch 7 114 checked, 22 mismatches ALL "
        "net_premium sub-paise->2dp (e.g. staged 30427.9661016949 -> "
        "policy 30427.97; see AUD-C7-001) | policies total 221, distinct "
        "dedup_keys 221, VALID strays 0."),
    second_derivation=(
        "The duplicate arithmetic was derived twice: (1) reason-string "
        "classes summed per batch, (2) each DUPLICATE row's dedup_key "
        "joined to core_policy and its batch checked. Both give 97 rows "
        "-> 96 batch-6 policies. The s78 wording ('96 + its 1 in-file "
        "duplicate') is arithmetically right; the STORED mechanism "
        "differs slightly: both copies of the in-file pair were "
        "classified against the existing policy, not one against the "
        "other."),
    finding=(
        "Every staged row lands in exactly one named bucket, nothing was "
        "double-created by the re-ingest, and promotion copies every "
        "field faithfully except the known sub-paise quantization at the "
        "Policy write."),
    impact=("The June 210 is internally consistent; the exclusion story "
            "is fully explainable to the client."),
    money_at_risk="none",
    production_path=(
        "Yes - the accounting reads exactly what ingestion.stage_batch/"
        "consolidate_batch wrote in the real batches."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c2_consolidation.py"),
    owner="us", fix_sketch="none needed")

rec(
    id="AUD-C3-001", area="C3 de-duplication", supersedes="AUD-B3-002",
    title=("the backtick pair is the visible tip of a 74-row second-block "
           "class: 7 policy pairs are BOTH consolidated under DIFFERENT "
           "partners (Rs 131,417.73 premium double-counted), and "
           "backtick-stripping alone would NOT collapse them because the "
           "copies also differ by issue date"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "AUD-B3-002 (OPEN), stitched from its title and money_at_risk "
        "fields: 'B4002618 and backtick-B4002618 are BOTH consolidated "
        "policies ... a probable single policy double-entered, "
        "unadjudicated' + 'the backtick class also touches `B4213357 and "
        "others, unquantified'"),
    method=(
        "Enumerated every staged batch-7 row whose policy_no starts with "
        "a non-alphanumeric char; matched each against undecorated twins "
        "by stripped-uppercased number; pulled both copies' partner/"
        "premium/date/customer (raw col B); classified each pair's live "
        "state against core_policy; summed the double-counted premium; "
        "swept for same insurer+customer+premium different-number groups "
        "(the beyond-decoration double-entry shape); queried the 14 "
        "policies' products."),
    evidence=(
        "74 staged rows carry a backtick-prefixed policy_no - the "
        "file's ENTIRE second block (sheet rows 312-385), attributed "
        "across six partner spellings: XLNC 28 / MFPL 23 / SIBL 18 / "
        "FINIPM 3 / Haygriv-DEV 1 / ASSL 1 (probe group-by). 9 "
        "decorated/undecorated twin pairs found; 7 have BOTH copies live "
        "as policies: B4002618 (HEALTH 28941, SIBL vs XLNC, dates 06-02/"
        "06-01, same customer 'Rabindra Namdev Ayirekar'), D272484275 "
        "(MOTOR 20531.32 vs 20531, SIBL vs Prithvi Money), B4609824 "
        "(TRAVEL 47036, SIBL vs Panam Capital), D272159039 (MOTOR "
        "12446.44 vs 12760, SIBL vs PIPL), D272168424 (MOTOR, SIBL vs "
        "XLNC), 132/02/11/0627/MTP/2410222354 (MOTOR 12138, SIBL vs "
        "XLNC), D275057614 (MOTOR, SIBL vs XLNC). 'pairs with BOTH "
        "copies live as policies: 7; duplicated premium (backtick copy): "
        "131417.73'. 2 further pairs half-live (B6186758, B6889929 - the "
        "twin is Tirupati-HELD). Dates differ 1-5 days between copies "
        "in EVERY pair. Fuzzy sweep: 'groups with SAME insurer+customer+"
        "premium but DIFFERENT numbers: 0'."),
    second_derivation=(
        "Product/premium split re-derived from core_policy directly (the "
        "probe's POLICY lines now print the product column): 5 "
        "MOTOR pairs (backtick-side premium Rs 55,440.73) both-held "
        "under the client's motor deferral, 1 HEALTH (28,941) + 1 TRAVEL "
        "(47,036) in priceable products. Mechanism cross-check: "
        "constructed-case h) in phaseC_c3_dedup.py [5] shows a decorated "
        "number forms a DISTINCT dedup key (VALID, not DUPLICATE), and "
        "case i) shows a +1-day date does the same - each pair slips on "
        "BOTH legs independently."),
    finding=(
        "The second header block re-lists policies with backtick-"
        "decorated numbers, shifted issue dates, and a DIFFERENT partner "
        "attribution (in all 9 twin pairs the decorated copy is "
        "SIBL-attributed while the first-block copy names another "
        "partner). 7 of those "
        "pairs are now two consolidated policies each; if both copies "
        "ever price, BeyondSure pays commission twice for one policy, to "
        "two different partners. The planned H-5 backtick normalisation "
        "alone changes nothing for these 7 - the dates differ, and a "
        "differing date is a legitimate renewal identity by design. "
        "Which partner (if either) earns each policy is the client's "
        "adjudication."),
    impact=(
        "7 double-created policies inside the consolidated June 210; the "
        "class re-arms with every future book carrying an addendum "
        "block."),
    money_at_risk=(
        "Rs 131,417.73 premium double-counted across 7 pairs. Priceable "
        "at July dating: HEALTH 28,941 (<= Rs 8,392.89 at the worst "
        "ACTIVE health cell, 29%) + TRAVEL 47,036 (<= Rs 5,644.32 at the "
        "worst ACTIVE travel cell, 12%) - ceilings from the probe's "
        "worst-ACTIVE-cell print; the 5 MOTOR pairs (Rs 55,440.73) stay "
        "double-held under the motor deferral."),
    production_path=(
        "Yes - the 14 policies exist in the production-path local DB "
        "now; nothing here is simulated except the labelled mechanism "
        "cases in probe section [5]."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c3_dedup.py"),
    owner="client",
    fix_sketch=(
        "Client adjudicates the 7 attributions (mail list); platform "
        "side, a suggest-only same-number-within-N-days warning at "
        "staging - never an auto-merge"))

rec(
    id="AUD-C3-002", area="C3 de-duplication", supersedes="AUD-G1-006",
    title=("the B6894857 pair is TWO CUSTOMERS, not one policy twice - "
           "and because customer_name is deliberately unmapped, the "
           "dedup key's customer leg is INERT: if the partner ever "
           "resolves, the pair collapses to ONE policy (a silent "
           "under-pay, the opposite of the feared double-pay)"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "AUD-G1-006 (OPEN): 'the un-adjudicated identical pair (B6894857 "
        "x2, Rs 762 each, Care/Tirupati) could double-pay if the partner "
        "name is mapped and both rows consolidate - whether staging "
        "de-dup catches it at revalidate is not yet established'"),
    method=(
        "Compared rows 132/133 field-by-field and raw-cell-by-raw-cell "
        "in batch 7 (mode=ro); then a DECLARED SIMULATION on a "
        "byte-identical scratch DB copy: created a 'Tirupati' partner in "
        "the COPY only (production refuses this via inhouse_entities) "
        "and re-ran ingestion._resolve_and_dedup over both rows' staged "
        "fields; verified the batch-6 in-file duplicate pair (221/251) "
        "raw customers; content-verified all 97 batch-7 DUPLICATE "
        "verdicts against their target policies."),
    evidence=(
        "rows 132/133 (B6894857, product TRAVEL via the 'Health-Travel' "
        "segment override, premium 762 each - printed by the probe's "
        "section [1] row lines): parsed-field diffs NONE - "
        "byte-identical; raw col-B (labelled 'insurer', holds the "
        "CUSTOMER): 'SAROJ GUPTA' vs 'Balmukund Agarwal ' - the ONLY "
        "raw difference. Simulation: "
        "row 132 -> VALID, row 133 -> 'DUPLICATE Duplicate of row 1 in "
        "this batch (identical).' - ONE policy for two customers' rows. "
        "Pair 221/251: both raw customers 'ASHWINI SURVE' - that "
        "DUPLICATE verdict is genuinely safe. All 97 batch-7 DUPLICATE "
        "verdicts: 'identical: 97; differing: 0'."),
    second_derivation=(
        "Mechanism route: constructed case g) in the same probe - a "
        "customer respelled beyond case/whitespace forms a DISTINCT key "
        "(both VALID), while THIS pair shares one key precisely because "
        "customer_name stages as '' under the hybrid template "
        "(source_templates.py: 'customer_name is DELIBERATELY UNMAPPED "
        "(OQ-9: PII)'). The DR-4 amendment that made same-number-"
        "different-customer a distinct identity cannot fire when the "
        "customer column is never captured."),
    finding=(
        "REFUTES the double-pay direction and CONFIRMS the opposite "
        "exposure: the file distinguishes the two rows only by customer, "
        "the platform cannot see the customer, so resolution would merge "
        "two customers' policies into one - an underpayment (one Rs 762 "
        "policy silently dropped as 'identical' DUPLICATE). Today both "
        "rows are Tirupati-held (in-house), so nothing pays either way."),
    impact=(
        "Every same-number/date/premium multi-customer group in any "
        "book collapses to one policy under this template; the DUPLICATE "
        "reason string says 'identical' while the source rows differ in "
        "the one unmapped column."),
    money_at_risk=(
        "<= Rs 91.44 on this pair (762 x 12%, the worst ACTIVE TRAVEL "
        "cell - the pair is TRAVEL; the superseded record's ~Rs 164 "
        "priced it at a health ceiling) IF Tirupati business were ever "
        "payable; the class is unbounded across books"),
    production_path=(
        "The pair compare and the 97-verdict check are production data. "
        "The collapse itself is a DECLARED SIMULATION on a scratch copy "
        "(production's in-house guardrail currently refuses the Tirupati "
        "create, so the production path today is: both rows stay HELD)."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c3_dedup.py"),
    owner="undecided",
    fix_sketch=(
        "Either capture customer_name under OQ-9 rules, or HOLD (not "
        "DUPLICATE) same-key pairs whose unmapped source columns differ"))

rec(
    id="AUD-C3-003", area="C3 de-duplication",
    title=("the de-dup mechanism matrix proven on constructed cases: "
           "identical and sub-paise collapse, one-paisa and cross-partner "
           "conflict LOUD; respelled-customer and shifted-date slip by "
           "design, the decorated number slips as an open gap"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "ingestion.py _content_sig docstring (verbatim): 'money fields "
        "compare at the paise resolution the columns store (_sig_money), "
        "so an unstorable sub-paise artifact is not a difference' + "
        "normalize.policy_dedup_key docstring (verbatim): 'a re-upload "
        "that RESPELLS the customer beyond case/whitespace stages a "
        "second policy instead of a conflict' (labelled there an "
        "'Accepted trade-off, recorded with the amendment')"),
    method=(
        "In-memory classification only (ingestion._resolve_and_dedup "
        "with a dict factory; reads the real masters read-only, writes "
        "nothing): nine constructed cases against a resolvable partner "
        "and insurer alias on a scratch DB copy."),
    evidence=(
        "a) first copy VALID; b) identical second copy DUPLICATE; c) "
        "1000.004 then 1000.00 DUPLICATE (sub-paise not a conflict); d) "
        "1000.01 after 1000.00 HELD identity conflict; e) same identity "
        "under a different partner HELD identity conflict; f) customer "
        "respelled whitespace-only HELD (same key, surfaced conflict); "
        "g) customer respelled with a new token VALID (distinct key - "
        "documented slip); h) backtick-decorated number VALID (distinct "
        "key - the observed slip class); i) same number +1 day VALID "
        "(renewal by design)."),
    second_derivation=(
        "Four constructed outcomes have direct real-data counterparts "
        "observed in this phase: b<->rows 221/251 (identical pair, "
        "DUPLICATE), c<->the 97 re-stage duplicates matching at paise "
        "resolution, h/i<->the 7 backtick pairs (decorated number + "
        "shifted date, both live). Cases a/d/e/f have no live "
        "counterpart in this book (its buckets hold no identity-conflict "
        "rows); and rows 132/133 demonstrate why case g CANNOT fire "
        "here - the customer column is unmapped, so a respell never "
        "reaches the key (see AUD-C3-002)."),
    finding=(
        "De-dup catches exactly what its key covers and surfaces every "
        "in-key conflict loudly. Of the three slip shapes: decorated "
        "number and shifted date each have live instances (the 7 "
        "backtick pairs); the respelled-customer slip is unobservable in "
        "this book because the customer column is deliberately unmapped "
        "(AUD-C3-002's inert-leg finding). The date slip is documented "
        "renewal-by-design and the customer slip a documented accepted "
        "trade-off; the decoration slip is an undocumented gap (H-5's "
        "subject)."),
    impact=("Establishes which double-entry shapes the front door can "
            "and cannot catch - the cannot-list is now explicit."),
    money_at_risk="none",
    production_path=(
        "The classification code IS production's (_resolve_and_dedup); "
        "the inputs are constructed probe rows, labelled as such."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c3_dedup.py"),
    owner="us", fix_sketch="none needed")

rec(
    id="AUD-C4-001", area="C4 name resolution",
    title=("the fresh aliases survive the false-positive hunt: 0 key "
           "collisions, 15/15 deliberate holds hold, the in-house rule "
           "matches only Tirupati itself, 11 partner mappings byte-exact "
           "to Pooja's sheet (Mega interpreted, ASSL under the recorded "
           "OK), and 210/210 resolutions are drift-stable"),
    severity="INFO", verdict="REFUTED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_DEMO_READY_PLAN.md section 2: 'C4 audits the fresh "
        "aliases for false positives (the expensive direction) as hard "
        "as for misses' + WORKLOG s78 'every spelling copied verbatim "
        "from Pooja's filled sheet / the master dump (never retyped)'"),
    method=(
        "Swept every alias key against every canonical normalized_key "
        "(both tables); resolved the 15 deliberately-unmapped names; ran "
        "inhouse_entities.is_in_house over all 80 master names + every "
        "book partner spelling; read Pooja's filled sheet directly and "
        "byte-compared every applied alias to her D-column fill; census "
        "of all distinct book spellings with resolution basis; "
        "re-resolved all 210 consolidated policies' raw spellings; "
        "checked the 7 fresh membership pairs against the book-loaded "
        "vocabulary."),
    evidence=(
        "collisions found: 0 | 15 of 15 unresolvable as required "
        "(Tirupati, Biki Banerjee, the 10 new names, BHARATSURE, "
        "INTERIORS MORE, Ketki Bhagat - Janak Bhagat) | in-house "
        "matches: only book spelling 'Tirupati' (no master partner, no "
        "other spelling) | 11 partner aliases byte-exact to the sheet; "
        "'Mega Financial Services' -> 'Sandeep Indrakant Gandhi Huf' "
        "INTERPRETED (her fill 'Sandeep Indrakant Gandhi HUF - Mega "
        "Financial Services', D9 note; confirm rides mail 3b); 'Ashika "
        "Stock Services Limited (ASSL)' not on the sheet - the s78 "
        "follow-on act under Tanish's verbatim OK | all 14 company "
        "rows: file spelling and short fill resolve to the SAME "
        "canonical row | census: 26 insurer spellings all resolve (27th "
        "= the repeated-header token 'Company Name'); partners 41 "
        "distinct -> 5 name / 20 alias / 16 unresolved = the 15 "
        "deliberate holds + 1 header token ('Partner Name') | drift: "
        "stable 210 moved 0 | the 4 "
        "CLUSTER_9 aliases land on the row whose book-loaded listings "
        "include 'Royal', 'Raheja', 'Future Generali', 'Universal "
        "Sampo'; Liberty lands on the row co-listing 'Aditya Birla', "
        "'Liberty'; Niva Bupa -> 'Nivabupa'; Manipal Cigna -> 'Manipal "
        "Cigna'; all 7 source_keys are canonical insurer names."),
    second_derivation=(
        "Two authorities compared per mapping: the alias tables (what "
        "was applied) vs the sheet read in-probe (what Pooja wrote); "
        "plus the membership pairs cross-checked against the SEPARATE "
        "book-loaded entry population rather than the alias's own "
        "claim."),
    finding=(
        "No wrong-target mapping exists in the applied state; every "
        "resolution either lands where the client's own sheet or the "
        "book's own row listing points, or refuses. The one "
        "interpretation (Mega -> the HUF master row) is recorded and "
        "awaiting the client's one-line confirm."),
    impact=("The expensive error direction (paying the wrong partner via "
            "a bad alias) has no instance in the applied state."),
    money_at_risk="none",
    production_path=(
        "Yes - resolve_insurer/resolve_partner_detail and the live alias "
        "tables are exactly what ingestion runs."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c4_names.py"),
    owner="us",
    fix_sketch="Mega stays flagged until Pooja's 3b confirm returns")

rec(
    id="AUD-C5-001", area="C5 master data vs client sources",
    title=("28 of 72 master partners disagree with the client's own "
           "2026-08-07 API on at least one field: 6 GST flips, 6 TDS "
           "flips (one with a June policy), 20 wire-zeroed TDS values, "
           "21 missing states the wire carries, 1 state conflict, 1 "
           "renamed org - plus 'Flexasst' on the wire with no master "
           "row"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s63 (partner load): 'the real 72 COMMITTED to the LOCAL "
        "master under the s63 seam-(c) green-flag' - the load was from "
        "the then-current client data; this tests it against the NEWEST "
        "wire sample"),
    method=(
        "Parsed the five 2026-08-07 partner-API sample pages (73 "
        "records, envelope 'response'); matched master rows by "
        "partner_code then normalised org name; compared name, "
        "partner_type (Regular/SAAS -> TYPE_1/TYPE_2), GST_registered "
        "(exact-string), tds_percentage_rate (2/1 -> basis, 0 -> "
        "unset), state (name -> IndianState code) per the finance-"
        "confirmed vendor_sync mappings; md5-diffed the two on-disk "
        "sub-broker exports; tallied classes and intersected with "
        "partners holding consolidated June policies."),
    evidence=(
        "master rows: 80; matched to an API record: 72; API records with "
        "NO master row: ['Flexasst'] (partner_type 0, tds 0 - "
        "incomplete on the wire too). Class tallies (n, of which with "
        "June policies): gst_flip 6 (june: -) [Arya Chanakya, Cap2H, "
        "Clement Rosario, Dhan Ensure, GNC Online, Insurance Mantri - "
        "master True vs wire 'Non-GST']; tds_flip 6 (june: Dakshata "
        "Chirag Thakkar) [master ORGANISATION vs wire 1=INDIVIDUAL]; "
        "tds_zeroed 20 (june: Marfatia, Money Mantra, Purple Finch, "
        "Sampat, Sandeep HUF); state_missing 21 (june: same five); "
        "state_conflict 1 (june: Nuarch Fintech - master 29 Karnataka "
        "vs wire Maharashtra 27); name_drift 1 (Hansol Fintech -> wire "
        "'Bima First'). Sub-broker exports: md5s differ "
        "(f1e94b8d... vs 6347c676...) but (org, code) rows identical "
        "72=72, set diff empty."),
    second_derivation=(
        "The 'Partner Data' sheet inside the client's June Master Payout "
        "V2 workbook (a third client source, phaseC_c5b probe): 118 "
        "named rows, 23 resolve into the master, GST flips on "
        "resolvable names: 1 (MMPL - see AUD-C5-002); its type "
        "vocabulary is Regular 111 / SAAS 5 / 'T' 1 / blank 1 - "
        "consistent with the API's Regular/SAAS for the overlap, so the "
        "API-vs-master disagreements are not an API-format artifact."),
    finding=(
        "The client's own newest wire disagrees with the loaded master "
        "on 28 of 72 partners (6+6 value-vs-value flips; 20+21 "
        "blank-vs-value staleness gaps; 1 state conflict; 1 name "
        "drift). Whichever side is right, one of them is "
        "stale: a wrong GST flag mis-presents 18% on the advice, a "
        "wrong TDS basis moves 1pp of gross, and 21 partners' "
        "place-of-supply is WITHHELD on documents while the wire "
        "carries their state. Vendor-sync as built would classify the "
        "changed values CONFLICT and never auto-apply them - the "
        "adjudication is the client's."),
    impact=(
        "Dakshata Chirag Thakkar (one June policy) pays at 2% TDS if "
        "the master is right, 1% if the wire is; 5 June partners' "
        "documents withhold the GST split for want of a state the wire "
        "has; the conflict list is the exact agenda for the client data "
        "call."),
    money_at_risk=(
        "1pp of gross on any record whose partner sits in the tds_flip "
        "set - Dakshata's single June policy K9848594 is LIFE, "
        "unpriceable today on the dating/membership gates, so Rs 0 "
        "until it prices; GST presentation (not amount) on the 6 "
        "gst-flip partners; unquantifiable further until the client "
        "says which side is current"),
    production_path=(
        "Yes for the master values (they are what the engine/documents "
        "read); the API samples are saved wire captures, not a live "
        "fetch - fetching live is F-phase work."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c5_masters.py"),
    owner="client",
    fix_sketch=(
        "Send the 28-row disagreement table for adjudication; on their "
        "answer run vendor-sync (additive state fill is already built)"))

rec(
    id="AUD-C5-002", area="C5 master data vs client sources",
    title=("MMPL - Naman Pansari: real June business now rides a "
           "fixture-era master row that exists on NO client list, and "
           "the one client artifact stating a commercial value for it "
           "says Non-GST while the master says GST-registered; the "
           "STEP 0 slab hold and the motor platform hold are what keep "
           "it from pricing today"),
    severity="MONEY", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s63/s77: the partner master = '72 real loaded "
        "2026-08-03, 8 synthetic' - MMPL sits in the synthetic 8, yet "
        "Pooja's sheet C16/D16 confirms mapping the real book spelling "
        "'MMPL' into it (applied s78)"),
    method=(
        "Searched all 5 API pages and both sub-broker exports for "
        "MMPL/Naman/Pansari (nothing); pulled the master row, its "
        "creating audit row, its slab state, and the policies riding "
        "it; checked the client's 'Partner Data' sheet (V2 workbook) "
        "for the name and its GST status."),
    evidence=(
        "partner id=7 code=None type=TYPE_1 gst=True tds=ORGANISATION "
        "state='' slab_fk=None created=2026-08-02 (audit 56 "
        "partner_created - before the s63 real-72 load; id range 1-8 = "
        "the synthetic block) | probe prints: 'API records mentioning "
        "MMPL/Pansari: NONE' + 'sub-broker rows mentioning MMPL/"
        "Pansari: NONE' (both exports) | Partner Data sheet: sheet 'MMPL - "
        "Naman Pansari' -> master row, sheet says 'Non-GST', master "
        "gst_registered=True | slab assignment rows: 0, legacy FK None "
        "| consolidated policies riding it: 2 ['D254304616', "
        "'D272795679'] (both Go Digit MOTOR - platform-held today)."),
    second_derivation=(
        "Resolution route re-checked from the book side: the June "
        "spelling 'MMPL' resolves via alias 19 (audit 1908, s78) into "
        "partner 7; and the C6 slab probe independently lists MMPL "
        "among the 4 partners with NO assignment row - so "
        "partner_slabs.slab_for returns None and the resolver holds at "
        "STEP 0 before any rate."),
    finding=(
        "The name mapping is right (Pooja confirmed it) but the row it "
        "lands on carries fixture-era commercial fields with no client "
        "provenance, and the only client artifact that names MMPL "
        "contradicts its GST flag. It cannot misprice TODAY - no slab "
        "plus motor-held policies - but the day someone assigns a slab, "
        "its payouts ride TYPE_1/GST-registered/ORGANISATION values "
        "nobody on the client side ever stated."),
    impact=(
        "2 consolidated June policies; the GST flag decides whether 18% "
        "is added on MMPL's advice; partner_type steers the grid arm."),
    money_at_risk=(
        "none today (STEP 0 slab hold + motor platform hold both block "
        "pricing); on slab assignment, the GST-side presentation and a "
        "fixture-provenance tier on whatever MMPL business prices"),
    production_path=(
        "Yes - partner 7 is the row production resolution lands on for "
        "the 'MMPL' spelling now."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c5b_partnerdata.py"),
    owner="client",
    fix_sketch=(
        "Add MMPL to the client detail ask (type/GST/TDS/state/slab) "
        "before any slab is assigned; do not price it on fixture "
        "values"))

rec(
    id="AUD-C6-001", area="C6 effective dating",
    title=("the dating barrier verified exactly: no grid version or "
           "membership table is effective before 2026-07-01, so 0 of "
           "the 210 June-cycle policies price on the production path "
           "(119 motor-PLATFORM / 89 VERSION / 2 DIMENSION) - and at "
           "July dating 45 health policies resolve, 21 of them via the "
           "s78 pairs"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "README standing lead 3: 'No grid version of any status is "
        "effective before 2026-07-01, and 75 of 76 slab assignments are "
        "effective 2026-07-01 - both barriers for any policy dated "
        "earlier'"),
    method=(
        "Built the full timeline (20 grid versions, 5 membership "
        "tables, 76 slab assignments, 3 CalcConfig rows, motor/recon/"
        "document config) from the scratch copy; ran rate_resolver."
        "resolve_rate over ALL 210 June-cycle policies with NO as_of "
        "(the production path); then one DECLARED as_of=2026-07-15 "
        "sweep for the July-dating outcome."),
    evidence=(
        "earliest effective_month of ANY grid version: 2026-07-01 "
        "(ACTIVE: HEALTH/LIFE/SME/TRAVEL x 2 slabs; MOTOR DRAFT x 2; 10 "
        "ARCHIVED); all 5 membership tables eff 2026-07-01; slabs "
        "2026-07-01 x 75 + outlier GreenLeaf Advisors (synthetic) "
        "2026-04-01; partners with NO assignment row: 4 (Bright "
        "Referrals, GreenCabs Mobility, MMPL - Naman Pansari, Meridian "
        "Risk Advisors); CalcConfig GST 18 / TDS 2 / TDS 1 all eff "
        "2026-01-01; MotorBasisRule rows 0; ReconConfig rows 0; "
        "DocumentConfig HOME_STATE_CODE '27'. Production-path "
        "resolution of 210: PLATFORM 119, VERSION 89, DIMENSION 2, "
        "RESOLVED 0. The June book itself carries 25 policies dated "
        "2025-11..2026-03, 2 dated 2026-07-01 (the only rows past "
        "version resolution - SME, DIMENSION-held) and 1 undated. "
        "DECLARED SIMULATION as_of=2026-07-15: HEALTH RESOLVED 45 / "
        "DIMENSION 3 / MEMBERSHIP 3; SME DIMENSION 30; TRAVEL "
        "MEMBERSHIP 9; LIFE MEMBERSHIP 1; MOTOR PLATFORM 119. Of the "
        "45, an insurer-provenance split (mode=ro) gives 21 riding the "
        "s78-added membership aliases (Raheja QBE 10 + Niva Bupa 6 + "
        "Manipal Cigna 5) and 24 riding the 2026-08-03 load-day aliases "
        "(Care 14 + Tata AIG 6 + ICICI 4). The 2 rows past version "
        "resolution are both SME dated exactly 2026-07-01 (ids "
        "150162621250027084 / 150122629110000800, product via a mode=ro "
        "query); the 1 undated policy holds VERSION - the designed "
        "route for a missing issue_date (ingestion.py: 'a missing "
        "issue_date simply routes the policy to HOLD at calc time')."),
    second_derivation=(
        "The version/slab dating was read twice: raw table dumps "
        "(timeline) and the resolver's own behaviour (a VERSION hold on "
        "every June-dated non-motor policy) - the two agree; the "
        "hold-category split also reconciles with the by-issue-month "
        "cross-tab (2026-06 rows: 108 PLATFORM + 74 VERSION)."),
    finding=(
        "Lead 3 verified and sharpened: the June cycle is entirely "
        "unpriceable on the production path today, by DESIGN (dating + "
        "motor deferral + SME/travel membership gaps), and a June "
        "--apply would write 210 HOLD-status records, not figures. The "
        "as_of simulation is the first quantified proof the s78 grid "
        "pairs steer real policies to rates: 21 of the 45 health "
        "resolutions ride the s78 aliases (the other 24 rode the "
        "2026-08-03 load-day aliases and would resolve without s78)."),
    impact=(
        "Any 'how many price' number for June is 0 until finance "
        "answers the June-dating question or the July book arrives; the "
        "45-health figure is the demo's honest headline at July "
        "dating."),
    money_at_risk="none",
    production_path=(
        "The 210-policy sweep IS the production path (no as_of); the "
        "July-dating sweep is a DECLARED SIMULATION (as_of=2026-07-15 "
        "forced) - production would only see those outcomes on "
        "July-dated policies."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c6_dating.py"),
    owner="us",
    fix_sketch=(
        "None to build; the June-dating decision (backdate grids/slabs "
        "or accept June holds) stays a finance question"))

rec(
    id="AUD-C7-001", area="C7 storage precision",
    title=("the sub-paise lead fully quantified: 43 staged net_premium "
           "values per batch carry the client's own /1.18 float tails, "
           "the Policy table holds ZERO because Django's SQLite read "
           "converter quantizes (HALF_EVEN) at consolidation, and "
           "HALF_EVEN vs the blessed HALF_UP differ on none of the 86 "
           "real values"),
    severity="CORRECTNESS", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "AUD-G1-002: 'sub-paise values confirmed in a 2dp column (the "
        "C7 lead, now observed)' - the full treatment owed by phase C"),
    method=(
        "Raw-SQL sweep (mode=ro) of every money column in "
        "core_ingestionrow (batches 6/7) and core_policy for stored "
        "values that do not equal their 2dp quantization; HALF_EVEN vs "
        "HALF_UP comparison on every sub-paise value; per-batch "
        "raw-sum vs per-row-2dp-sum drift; staged-vs-policy promotion "
        "delta; the file's own cells re-read via openpyxl; the ORM "
        "route re-read of the same rows."),
    evidence=(
        "core_ingestionrow batch 6: {'net_premium': 43} sub-paise (e.g. "
        "422281.355932203, 21109.3220338983); batch 7: identical 43; "
        "core_policy: NONE across all 221 | HALF_EVEN==HALF_UP for all "
        "86 sub-paise values (0 differ) | sum drift batch 6 all rows: "
        "raw 7851046.012033894997 vs 2dp 7851046.04 (delta "
        "0.027966...); batch 6 HELD subset delta 0.031186... (matches "
        "AUD-G1-002's 3 paise); batch 7 identical to batch 6 | "
        "promotion: 22 consolidated rows differ staged-vs-policy, total "
        "absolute delta Rs 0.044237288 | file cells: row 259 cell "
        "30427.9661016949 (43 file cells sub-paise - the values are "
        "the client's, all /1.18-shaped) | ORM route on rows "
        "259/262/272: 30427.97 / 20338.98 / 677.97 (Decimal)."),
    second_derivation=(
        "Three routes agree: raw SQL (full-precision stored bytes), the "
        "ORM (what every Django consumer sees - 2dp via the backend "
        "read converter), and the source workbook (the tails exist in "
        "the file itself, so ingestion stored faithfully rather than "
        "manufacturing noise)."),
    finding=(
        "The 2dp DecimalField declaration is not enforced at the SQLite "
        "write - staging stores the client's full-precision floats as "
        "provenance; the money base (Policy.net_premium) is quantized "
        "at consolidation by the ORM READ converter (ROUND_HALF_EVEN - "
        "library behaviour, not authored code, and not the blessed "
        "HALF_UP; on this book's 86 real values the two modes never "
        "disagree, so no rupee is moved). Postgres note (cannot be "
        "observed here because the hosted DB is out of this phase's "
        "scope): a numeric(14,2) column would quantize AT WRITE, so "
        "hosted staging will not exhibit the sub-paise storage at all - "
        "an F1 diff item."),
    impact=(
        "Bounded: at most half a paisa per row at the base; aggregates "
        "drift ~3 paise per batch depending on sum route (the "
        "AUD-G1-002 phenomenon); consumers of the ORM see 2dp "
        "everywhere."),
    money_at_risk=(
        "Rs 0.044 total across the 22 promoted rows; ~Rs 0.03 per-batch "
        "aggregate drift; zero HALF_EVEN-vs-HALF_UP effect on this "
        "book"),
    production_path=(
        "Yes - the stored bytes and the ORM conversion are exactly what "
        "production reads and wrote; the probe's ORM route runs on a "
        "byte-identical scratch copy (the mode=ro discipline), which "
        "changes nothing about the deterministic converter."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c7_precision.py"),
    owner="us",
    fix_sketch=(
        "If the mode nuance ever matters, quantize explicitly (HALF_UP) "
        "in consolidate_batch rather than relying on the backend "
        "converter; document the staging column as provenance-precision"))


rec(
    id="AUD-C1-002", area="C1 file to staged-row fidelity",
    title=("the local drop holds ONE distinct June closure file under "
           "two names: 'concord testing data7aug2026.xlsx' is a byte "
           "copy (same md5) of 'concord testing data june.xlsx'"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/audit-2026-08/README.md standing lead 5: 'Hosted and local "
        "may hold different data under the same batch id' - the F1 "
        "'batch 6 is believed to be a DIFFERENT file on hosted' premise "
        "needs the LOCAL file inventory pinned first"),
    method=(
        "md5sum over both files in client_data/; byte sizes and mtimes "
        "compared as the second property set."),
    evidence=(
        "455ba104337bd797d5261c0db39617b6 *client_data/concord testing "
        "data june.xlsx | 455ba104337bd797d5261c0db39617b6 "
        "*client_data/concord testing data7aug2026.xlsx | both 54266 "
        "bytes; mtimes differ (Aug 7 15:01 vs 17:04) - two save events, "
        "one content."),
    second_derivation=(
        "Size equality (54266 = 54266) checked independently of the "
        "hash; and the C1 fidelity probe pins the june.xlsx md5 to the "
        "s71 provenance value, so both names carry the s71-verified "
        "bytes."),
    finding=(
        "There is exactly one June closure content on local disk; any "
        "hosted-vs-local file difference F1 finds cannot be explained "
        "by a second local variant."),
    impact=("F1 (slice 3) diffs hosted batch 6 against ONE known local "
            "truth; removes a whole class of it-was-a-different-file "
            "explanations."),
    money_at_risk="none",
    production_path=(
        "Yes - these are the on-disk drops local ingestion ran from; "
        "what hosted ingested is exactly the F1 question."),
    repro=('md5sum "client_data/concord testing data june.xlsx" '
           '"client_data/concord testing data7aug2026.xlsx"'),
    owner="us", fix_sketch="none needed; feeds F1")

rec(
    id="AUD-C4-002", area="C4 name resolution",
    title=("OPEN: the Mega Financial Services alias is an INTERPRETATION "
           "awaiting Pooja's one-line confirm - 12 consolidated June "
           "rows (premium Rs 96,161.03) route to 'Sandeep Indrakant "
           "Gandhi Huf' on the strength of her D9 fill's reading"),
    severity="CONTROL", verdict="OPEN", confidence="OBSERVED",
    claim_under_test=(
        "WORKLOG s78: '12 partner aliases incl. Mega Financial Services "
        "-> Sandeep Indrakant Gandhi Huf (her D9 instruction; the "
        "one-line confirm rides mail 3b)'"),
    method=(
        "Read the filled sheet's D9/F9 cells directly (openpyxl); "
        "compared the applied alias target against the fill; counted "
        "and summed the batch-7 rows riding the alias (the probe's Mega "
        "block)."),
    evidence=(
        "Sheet D9: 'Sandeep Indrakant Gandhi HUF - Mega Financial "
        "Services'; F9 note: 'If there is any names under Mega Finance "
        "Services it should be mapped to names in cel D9'. Applied "
        "target: master row 'Sandeep Indrakant Gandhi Huf' (alias 24, "
        "audit 1913) - NOT byte-equal to the fill. Probe: 'Mega rows in "
        "batch 7: 12, statuses [CONSOLIDATED], premium sum 96161.03'."),
    second_derivation=(
        "The interpretation is corroborated but not proven by the "
        "master itself: 'Sandeep Indrakant Gandhi Huf' is the only "
        "master row containing the HUF's name (the fill's suffix '- "
        "Mega Financial Services' matches no master row), and the "
        "Partner Data sheet carries no Mega row to cross-check. The "
        "sent mail's item 3b is the confirm channel (correspondence/"
        "2026-08-10-remaining-asks-mail-SENT.md)."),
    finding=(
        "A live money-steering alias rests on a recorded interpretation "
        "of the client's fill. The reading is reasonable (and disclosed "
        "in the ledger), but until Pooja's confirm returns, the 12 "
        "rows' eventual commission routes on our reading, not her "
        "stated words. This record stays OPEN until the confirm is on "
        "file; it must not silently close."),
    impact=("12 of the 210 June policies; whichever slab/type the HUF "
            "row carries prices them when the dating gates lift."),
    money_at_risk=(
        "commission on Rs 96,161.03 premium routes to the wrong partner "
        "IF the interpretation is wrong (rate-dependent; the rows are "
        "unpriceable today on the dating gates)"),
    production_path=(
        "Yes - alias 24 is live in the production resolution path now; "
        "the 12 rows consolidated through it in batch 7."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c4_names.py"),
    owner="client",
    fix_sketch=(
        "Close on Pooja's 3b reply with a superseding record; if her "
        "answer differs, re-point the alias and re-ingest before any "
        "run"))

rec(
    id="AUD-C5-003", area="C5 master data vs client sources",
    title=("insurer master: no client artifact exists to field-compare "
           "against - coverage and provenance stand in: all 26 closure "
           "spellings resolve, every s78 create is audited to Pooja's "
           "fills, and the synthetic 'Acme Gen' is inert on real data"),
    severity="INFO", verdict="CONFIRMED", confidence="OBSERVED",
    claim_under_test=(
        "docs/SPRINT_SYSTEM_AUDIT_PLAN.md C5: 'insurer master (10 rows, "
        "one synthetic Acme Gen) against the client's Sub-Broker list, "
        "the Partner Data sheet, and the live partner API notes' - "
        "written when the master had 10 rows; it has 23 since s78"),
    method=(
        "Per-insurer provenance dump (aliases / policies / June rows / "
        "audited-create date) over mode=ro; Acme Gen's riders "
        "enumerated; the named client sources checked for insurer "
        "content (the partner API and both sub-broker exports carry "
        "partners only; the closure file carries spellings; the grid "
        "books carry rate-row labels)."),
    evidence=(
        "23 master rows: ids 1-9 seed (pre-audit-trail, from "
        "seed_reference_data), id 10 'Acme Gen' audited create "
        "2026-08-02 (the dev-era block), ids 11-23 audited creates "
        "2026-08-10 (s78, each with its Pooja-fill alias - AUD-C4-001). "
        "Acme Gen: 0 aliases, 0 policies, only 2 VALID staged rows in "
        "the SYNTHETIC batch 5 ('july_closure_unresolved_demo.xlsx') - "
        "inert on real data. Master rows with NO June row: Acme Gen + "
        "The Oriental Insurance Company Limited (a real seed row the "
        "June book never references). No client source carries insurer "
        "commercial fields to compare: the mandate's field-by-field "
        "comparison has no subject on the insurer side."),
    second_derivation=(
        "Coverage from the other direction (AUD-C4-001's census): all "
        "26 closure-file insurer spellings resolve into 21 canonical "
        "rows, so the master covers the book completely and carries "
        "exactly 2 rows the book does not use."),
    finding=(
        "The insurer master's real rows trace either to the tracked "
        "seed or to s78's audited, sheet-sourced creates; nothing rides "
        "the synthetic row; and the absence of any client insurer list "
        "IS the C5 insurer-side result - there is nothing to disagree "
        "with until the client ships one."),
    impact=("Closes the C5 insurer-side mandate honestly; the day the "
            "client sends an insurer list, this record is the baseline "
            "to diff it against."),
    money_at_risk="none",
    production_path=(
        "Yes - the dumped rows are what production resolution reads."),
    repro=(".venv\\Scripts\\python docs/audit-2026-08/probes/"
           "phaseC_c5c_insurers.py"),
    owner="us", fix_sketch="none needed")


def main():
    existing = set()
    if LOG.exists():
        for line in LOG.read_text(encoding="ascii").splitlines():
            if line.strip():
                existing.add(json.loads(line)["id"])
    added = 0
    with open(LOG, "a", encoding="ascii", newline="\n") as f:
        for r in R:
            if r["id"] in existing:
                print("skip (already logged): %s" % r["id"])
                continue
            f.write(json.dumps(r, ensure_ascii=True) + "\n")
            added += 1
            print("appended: %s" % r["id"])
    print("added %d record(s); run scripts/audit_log.py --validate" % added)


if __name__ == '__main__':
    main()
