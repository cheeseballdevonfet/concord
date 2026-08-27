# Pooja - "Motor Calculation - Additional Parameters" (received 2026-08-27)

> **RECEIVED**, 2026-08-27 19:53 IST. From Pooja Shedge (Manager - Operations
> and Data Science, Shrigoda Insurance Brokers Limited) to Tanish and Rashi.
> New subject line, not a reply to anything we asked.
>
> Tanish replied "Acknowledged" at 19:56 IST. That is an acknowledgement of
> receipt only - no commitment on scope or timing was given, and none should
> be read into it.
>
> This is a REQUEST FROM THE CLIENT, not an answer. The four asks of
> `2026-08-27-followup-asks-SENT.md` are still open.

---

## Her mail, verbatim

**Subject:** Motor Calculation - Additional Parameters

Hi Tanish,

Please note that the following columns need to be included in the code for
future Motor calculations. We are not using these columns currently, but we
may require them in the future, so please ensure they are available in the
system:

- Vehicle Make/Model
- Vehicle Age
- GVW
- Vehicle Zone
- Total Passengers
- Vehicle CC

Currently, the Motor calculations are based on Type of Policy, Vehicle Type,
and Company Name. The above parameters should also be considered for future
calculations when required.

Please refer to the **Motor Grid for July** shared earlier for July. Let me
know if you have any questions.

Thanks & Regards,

Pooja Shedge
Manager - Operations and Data Science
Shrigoda Insurance Brokers Limited

---

## What we checked before writing anything down

Measured 2026-08-27 by opening the real files with openpyxl and reading row 1.
Not from the column map, not from memory.

### 1. Do these six columns exist in any book we hold?

| Column she named | July master (47 cols) | Tanish_July_test (29) | June master (12) | Aug test data (27) |
|---|---|---|---|---|
| Vehicle Make/Model | **PRESENT** (col N) | **PRESENT** | absent | **PRESENT** |
| Vehicle Age | absent | absent | absent | absent |
| GVW | absent | absent | absent | absent |
| Vehicle Zone | absent | absent | absent | absent |
| Total Passengers | absent | absent | absent | absent |
| Vehicle CC | absent | absent | absent | absent |

**One of the six is already here and already captured.**
`source_templates.JULY_HEADERS` maps `vehicle_make_model` -> `Vehicle
Make/Model` (col N), and ingestion writes it into
`Policy.product_attributes`. Nothing is owed on that one.

**The other five are in no file she has ever sent.** So "ensure they are
available in the system" cannot be satisfied from data we hold - the platform
can only carry a column the sheet carries.

### 2. Is this new?

No - it is a firming-up. `docs/CLIENT_ANSWER_INDEX.jsonl` already carries a
2026-07-15 domain-review row: *"Future Consideration: accommodate Vehicle Age,
Vehicle Weight (CV), Pincode, Total Passenger/Seating Capacity"*. Her new list
drops Pincode, adds Vehicle Zone and Vehicle CC, and names GVW where the old
row said "Vehicle Weight (CV)" (the same thing - gross vehicle weight).

### 3. Does her statement of the current basis match ours?

Yes. She writes that motor is calculated on **Type of Policy, Vehicle Type and
Company Name**. Our motor grid resolves on exactly that shape: a `vehicle_row`
token whose labels combine those three (`CV - GCV - Go Digit`, `PCV - 3
Wheeler - Royal Sundaram`, `CV- PCV(4 to 6 Passengers)`), plus a `category`
dimension (Cat A / Cat B) from `motor_insurer_category`. See
`grid_parse_specs._MOTOR_DIMENSIONS`.

**This confirms us. It changes nothing, and it settles nothing that was open.**

### 4. Does it unblock motor?

**NO, and it must not be read that way.** D-03 holds motor because finance has
not settled the **OD/TP basis matrix** - which premium figure the rate is
applied to. Her mail is about which INPUT COLUMNS the grid may key on. Those
are different questions, and she has not answered the basis one. Motor stays
platform-held on all three gates (the engine hold, both motor grid versions
DRAFT, `MotorBasisRule` 0 rows).

---

## What this actually asks of us

Two separate pieces, and only one of them is ours alone:

**OURS (small, safe, no money path).** Map the five missing column names in
`source_templates.JULY_HEADERS` now, so that the day she adds them to the
sheet they land in `product_attributes` with no code change and no human in
the loop. `ingestion._get()` returns None for a header the file does not
have, so mapping a column ahead of its arrival costs nothing and cannot
break an existing load. **There is a precedent in that very file**: s98
mapped `Remark` ahead of the column existing, for exactly this reason, and
the comment explaining why is still there. Backlog item **MOTOR-PARAMS-1**.

**HERS.** The columns have to exist in the sheet before anything can carry
them. She should be told plainly that five of the six are not in any file we
have received - not as a correction, as the thing she needs to know to make
her own request land.

Not built and not asked as of this file's writing. See the WORKLOG backlog.
