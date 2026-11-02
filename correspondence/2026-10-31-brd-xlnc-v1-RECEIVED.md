# BRD Version 1 - XLNC Dynamic Multi-Level Payout & RM Hierarchy (received)

Source: `client_data/BRD - XLNC Dynamic Multi-Level Payout & RM Hierarchy.docx`
(its real name has a long dash), attached to Pooja's mail of 2026-10-31 16:36.
Dated in the document Oct 31, 2026. The text below is the document's, extracted
by program; only dashes and quotes are made plain. One picture in it, a flow:
commission pool 100%, levels 1 to 20, over-cap check, cap alert or saved.

## The document

BRD Version1- XLNC Dynamic Multi-Level Payout & RM Hierarchy

Oct 31, 2026 - @BeyondSure

Background & business context

XLNC is an existing partner on BeyondSure's distribution platform, paid commission as a single entity. XLNC has asked for a Model to internally distribute that commission across their own multi-level RM/agent structure, with the split set dynamically per product and per Level.

Two gaps block this today: policy booking doesn't capture which RM sourced a customer, so there's no attribution to split against; and there is no mechanism anywhere in the platform for a partner to define a payout cascade deeper than the single partner-level commission that exists now.

This BRD turns the three work-streams in the original ask - RM integration, a dynamic commission engine, and API/MIS exposure - into functional requirements, and separately lists the open questions (below) that need answers before technical design can start, since several of them change the shape of the solution.

Objectives & scope

Objectives

Let a partner configure a dynamic, multi-level (up to 20 levels) payout-percentage structure, per product and per insurer/company and per Level.

Capture RM identity (mobile number + employee code) at policy booking and auto-map each customer to their RM via the partner's hierarchy.

Expose the RM, product and lead data through dedicated APIs or through other tagging system, and enrich MIS reports with RM-level detail for transparent tracking.

In scope: XLNC, the commission setup UI, RM mapping at the point of booking, the 2 new APIs, and the MIS report changes.

Out of scope (assumed - confirm in Open Questions): platform-wide rollout to every partner, changes to the base commission agreement between BeyondSure and XLNC, and actual fund disbursement to individual RMs (see Open Question A1 - this may turn out to be in scope depending on the answer).

FR-1 - RM Integration & Customer Mapping

Description: update the policy booking API(s) to accept RM Mobile Number /RM Employee Code as part of the booking payload, and auto-map the resulting customer/policy to that RM inside the partner's hierarchy.

Requirements

Booking payload gains two new fields: rm_mobile_number, rm_employee_code.

On submission, the system validates the employee code exists and is active under that partner's hierarchy before accepting the mapping.

The policy/customer record stores the resolved RM + their full level chain (not just the immediate RM), since downstream payout needs every level above them, not only the direct one.

An unresolved RM code (not found, inactive, or mismatched mobile/code pair) is mapped to Admin.

Acceptance criteria: a booking with a valid RM code stores the full level chain against the policy; a booking with an invalid code is rejected with a clear error, not silently accepted with blank attribution.

FR-2 - Dynamic Multi-Level Commission/Payout System

Description: a commission setup page where the partner defines a cascading payout percentage across up to 20 levels, configurable independently per product and per insurer/company.

Requirements

Dynamic levels: the partner can add or remove levels per product/company up to a ceiling of 20 - this is not a fixed-depth tree.

Per-level %: each level gets its own editable percentage; the engine resolves the cascade against whatever hierarchy depth that product/company actually uses.

Product cloning: an existing product's full level/percentage structure can be copied as the starting point for a new product, then edited independently - saves re-entering the same structure for similar products.

Payout cap alerts: the system checks the cumulative percentage across all configured levels for a product/company and raises an alert if it exceeds the allowed cap before the structure can be saved (see the flow below).

Per-product/per-company scoping: the same partner can run a different percentage structure for, say, Motor with Insurer A than for Health with Insurer B - structures are not shared globally by default.

Acceptance criteria: a partner can create a structure with any number of levels from 1 to 20, clone it to a new product, and the system blocks save when the cap is exceeded rather than silently accepting an invalid structure.

Payout hierarchy - how it works

payout hierarchy - illustrative, not XLNC's actual structure

Each level's share is configured independently per product and per insurer; the chain can be anywhere from 1 to 20 levels deep. The cap check runs before any structure is saved, not after - a partner can't put an over-cap structure into production and find out later.

FR-3 - APIs & MIS Reporting

Three new dedicated APIs

| API | Returns | Likely consumer |
| Employee API | RM/employee master - code, name, mobile, level, status | Partner's own systems and/or internal ops |
| Product API | Product list plus its configured payout structure | Partner's own systems, for reconciliation |
| Lead API | Leads attributed to each RM | Partner's own CRM/reporting |

MIS reporting

Every policy line in MIS gains RM-level detail: which RM is mapped, and (for audit purposes) the full level chain and percentage split that applied at booking time.

Business rules & validation logic

An RM employee code must be unique and active within a given partner's hierarchy; a duplicate or conflicting code is rejected at setup time, not at booking time.

The cumulative percentage across all configured levels for a product/company may not exceed the cap (assumed 100% unless a lower house-retained cap is specified - confirm in Open Question B5).

Rounding on a percentage-of-premium split across up to 20 levels needs an explicit rule (nearest paisa, with any remainder assigned to a specific level) - currently undefined

A policy whose RM code fails to resolve is mapped to XLNC admin.

Non-functional requirements

Audit trail: every change to a hierarchy or a percentage is financial configuration - log who changed it, when, and the old/new value; consider a maker-checker approval step given the direct commission impact.

Performance: the engine must resolve a 20-level cascade per policy at booking/settlement time without material added latency to the booking flow.

Security & privacy: RM mobile numbers and employee codes are personal data - access-controlled, encrypted at rest, and handled in line with the DPDP Act 2023.

Data integrity: a policy's stored level chain and percentages must remain immutable after booking, even if the live structure later changes, so MIS and payouts stay auditable against what was actually in effect.

Scalability: the data model should not hard-code assumptions that only apply to XLNC, in case this becomes a platform-wide capability .

The Customer-RM Mapping snapshotting its own level chain (rather than pointing live at the Hierarchy Level table) is what keeps historical MIS and payouts correct after a later structure change.

Assumptions, dependencies & risks

Assumptions (pending confirmation in Open Questions)

BeyondSure continues paying XLNC as today; this feature calculates and reports the internal split rather than disbursing funds to each level - to be confirmed (A1).

20 is not a hard ceiling; other products will likely use far fewer or more levels.

Only XLNC's hierarchy exists at launch; the data model should still avoid partner-specific hard-coding.

Dependencies: the policy booking API - IT team (for the new fields and XLNC itself to supply their actual RM hierarchy and employee data for build and UAT.

Risks

Regulatory (highest priority to resolve first): Indian insurance commission can generally only be paid to the licensed entity (the broker/corporate agent), not to arbitrary unlicensed individuals. If this feature is read as BeyondSure disbursing commission down to 20 individual, unlicensed RM levels, that may need IRDAI compliance review before build starts - it may need to be framed as XLNC's own internal incentive distribution rather than a BeyondSure payout. This should be the first thing confirmed, not a late-stage check.

Data quality: RM mobile number as part of the mapping key assumes it stays current; employees change numbers and leave.

Delivery complexity: a 20-level dynamic engine with cap alerts and cloning is non-trivial - recommend a phased build (see Next Steps) rather than building all 20 levels before anything ships.
