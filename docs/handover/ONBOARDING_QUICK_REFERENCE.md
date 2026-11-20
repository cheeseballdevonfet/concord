# Concord - Quick Reference: something is wrong, what to press

Every refusal in Concord says why. Find what you see below. The full list
is in the User Guide, Part 3.

## Loading the policy file (Business Closure)

| You see | Do this |
|---|---|
| Rows held: name not known | Map to existing (a known partner spelled differently) or Create partner (truly new), then **Re-check batch** |
| Create partner warns "looks like ... already in Concord" | Use **Map to existing** instead |
| Code refused "has brackets or spaces" | Type the code alone: HOOG, not (HOOG) |
| Rows say In-house (Tirupati) | Nothing - never paid |
| Row Error (missing value, bad date, long policy number) | Fix the cell in Excel, upload those rows as a new file |
| Rows held: issued after the month | Wrong month at the top - check it |
| Row held: listed again | Same policy: nothing. Two policies: Finance presses **Two different policies** |
| Consolidate is greyed | No Valid row yet - fix names first |
| Wrong file loaded | **Withdraw this upload** (before anything is calculated) |
| File refused "could not parse" | Wrong layout picked, or the file changed shape - send it to Tanish |

## Holds (Master Payout - open the record; the reason is at the top)

| Reason | Do this |
|---|---|
| Zero net premium | Nil by rule: **Confirm nil**. Missing: correct the file |
| Motor OD above net premium | **Pay on this OD**, or correct the file |
| Multi-year policy | **Pay on premium / term** or **Pay on the full premium** |
| Same policy under two partners | **Pay this copy** on the one that is paid |
| Premium loaded wrong | **Correct premium** |
| No grid / no slab / name not in grid | Finance: Grid loads or Partners; else Tanish |
| After any fix | **Run calculation** again |

## Statements (Reconciliation)

| You see | Do this |
|---|---|
| "do not fit layout - upload one insurer at a time" | One insurer per upload, its own layout |
| Old Excel file (.xls, .xlsb) "could not be read" | The file is damaged: open it in Excel, save as .xlsx, upload again |
| No layout for an insurer | Send one sample statement to Tanish |
| Insurer Pending | Upload it, or **Record no statement** |
| Mismatch | Correct our premium, get a corrected statement, or Finance **Release** with a note |
| Wrong statement uploaded | Statement uploads, open it, **Withdraw this upload** |
| Which statement rows matched nothing? | Reports, **Unmatched** tab, Export Excel |

## Approvals and payouts

| You see | Do this |
|---|---|
| "Segregation of duties" | Someone else signs this step |
| "needs a second pair of eyes" | You edited it - someone else gives the final sign-off |
| Zero payout will not approve | Check it; type ZERO-CONFIRMED in the note only if nil is right |
| Generate refused: reconcile first | Upload the statement, or Record no statement and release |
| Stage refused | Finish the sign-offs; or Regenerate, then Stage |
| Payment recorded wrongly | Ledger: **Reset payment record**, then record again |
| A partner created twice | Partners: **Merge into another partner** |
| A partner's type / GST / TDS wrong | Partners: **Edit payout details**, then run the calculation again |

**Two rules:** the same person never signs two steps in a row. Concord
never sends or pays - you do, then record it.
