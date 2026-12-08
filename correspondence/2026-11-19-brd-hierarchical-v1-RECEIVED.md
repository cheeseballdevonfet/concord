# BRD Version 1.0 - Hierarchical Commission Distribution Module (received)

Source: `client_data/BRD_Hierarchical_Commission_Distribution_v1.0_2026-11-19.docx`
(Downloads name `BeyondSure_Concord_Hierarchical_Commission_Distribution_BRD.docx`,
md5 0cb97492cb154e5721fd95a306bdb96d), attached to Pooja's mail of 2026-11-19
14:07 (`2026-11-19-pooja-mail-hierarchical-brd-RAW.md`). Dated in the document
19 November 2026, status "Draft for Business Review". Covers a Generic Partner
model and an XLNC model. The text below is the document's, extracted by
program from the docx XML; only the rupee sign, dashes, quotes and the
multiplication sign are made plain. Style names in [brackets]; tables as
pipe rows. No pictures in the file.

## The document

[] BUSINESS REQUIREMENTSDOCUMENT
[] Hierarchical Commission Distribution Module
[] Concord Platform | BeyondSure
TABLE:
  | Document attribute | Details
  | Document status | Draft for Business Review
  | Version | 1.0
  | Prepared for | BeyondSure - Business, Operations, Finance, Product and IT
  | Document purpose | Define business requirements for Generic Partner and XLNC hierarchical commission distribution
  | Date | 19 November 2026
[] CONFIDENTIAL - INTERNAL BUSINESS DOCUMENT
[Heading1] Document Control
TABLE:
  | Version | Date | Author / Owner | Change description | Status
  | 1.0 | 19-Nov-2026 | Business / Operations - BeyondSure | Initial BRD covering Generic Partner and XLNC models | Draft
[Heading2] Review and Approval
TABLE:
  | Stakeholder group | Review responsibility | Approval status
  | Business / Operations | Validate business process, hierarchy and commission rules | Pending
  | Finance | Validate commission, GST, TDS, invoice and payout requirements | Pending
  | Product | Validate scope and user journeys | Pending
  | IT / Engineering | Review feasibility, dependencies and estimates after BRD sign-off | Pending
[Heading1] Contents
[ListBullet] 1. Executive Summary
[ListBullet] 2. Business Background and Objectives
[ListBullet] 3. Scope and Out of Scope
[ListBullet] 4. Stakeholders and User Roles
[ListBullet] 5. Business Models
[ListBullet] 6. Hierarchy Management
[ListBullet] 7. Commission Calculation and Distribution
[ListBullet] 8. End-to-End Business Workflows
[ListBullet] 9. Functional Requirements
[ListBullet] 10. Business Rules and Validations
[ListBullet] 11. Operational Reports and MIS
[ListBullet] 12. Finance, GST and TDS Requirements
[ListBullet] 13. Integration and Access Requirements
[ListBullet] 14. Exceptions and Reversals
[ListBullet] 15. Non-Functional Requirements
[ListBullet] 16. Acceptance Criteria
[ListBullet] 17. Assumptions, Dependencies and Open Questions
[ListBullet] 18. Glossary
[Heading1] 1. Executive Summary
[] BeyondSure requires hierarchical commission distribution functionality within Concord to support partners that distribute their commission entitlement through downstream sub-brokers, hierarchy members and POSPs.
[] The BRD defines two business models: (a) a Generic Partner Model, where the partner determines the portion of its commission entitlement to distribute and configures its downstream hierarchy; and (b) an XLNC Model, where distribution percentages are configured separately for each Insurance Company x Product Type combination and applied through XLNC's hierarchy.
[] Both models share core requirements for hierarchy management, user access, policy-level commission calculation, tentative-to-actual reconciliation, approvals, payout tracking and auditability. Their configuration rules must remain distinct.
[] This document records confirmed requirements from the business discussion and separately identifies unresolved decisions. Any illustrative rates and amounts are examples only and are not approved commercial terms.
[Heading2] 1.1 Key Design Principles (Business Level)
[ListBullet] Support both Generic and XLNC models within the Concord business scope without treating XLNC as a flat POSP distribution model.
[ListBullet] Maintain parent-child hierarchy relationships and member-level identity.
[ListBullet] Keep commission entitlement, distribution percentage, retention, tax deductions and net payout as separate business concepts.
[ListBullet] Prevent total downstream distribution from exceeding the available commission entitlement.
[ListBullet] Preserve the configuration and hierarchy applicable to historical policies, subject to approved adjustments.
[ListBullet] Provide role-based access to operational functions and statements. No dashboards or dashboard designs are in scope.
[Heading1] 2. Business Background and Objectives
[Heading2] 2.1 Background
[] BeyondSure receives commission from insurance companies based on applicable commercial grids and distributes the agreed entitlement to its partners. Certain partners operate multi-level distribution networks and require the ability to allocate commission to downstream members.
[Heading2] 2.2 Objectives
[ListBullet] Enable partner-wise hierarchical commission distribution.
[ListBullet] Support a configurable Generic Partner Model and a separate XLNC insurer-product-specific model.
[ListBullet] Provide traceability from policy premium and commission entitlement through each hierarchy allocation.
[ListBullet] Allow authorized users to manage hierarchy membership and distribution configurations within defined permissions.
[ListBullet] Support tentative commission, actual insurer commission reconciliation, approval and payout tracking.
[ListBullet] Provide reliable operational MIS statements and audit records.
[Heading2] 2.3 Success Measures
[ListBullet] Every commission allocation can be traced to a policy, applicable commission rate, configuration version and hierarchy member.
[ListBullet] Distribution and retention reconcile to the relevant available entitlement.
[ListBullet] Authorized users can retrieve policy-wise and member-wise commission statements.
[ListBullet] Configuration changes are effective-dated and auditable.
[Heading1] 3. Scope and Out of Scope
[Heading2] 3.1 In Scope
[ListBullet] Assignment of a commission distribution model to a partner.
[ListBullet] Generic partner hierarchy and distribution configuration.
[ListBullet] XLNC hierarchy, initially supporting approximately 20 levels, with controlled extension subject to business approval.
[ListBullet] Insurer-wise and product-wise commission configuration for XLNC.
[ListBullet] Level-wise and permitted member-level distribution overrides.
[ListBullet] Policy-level tentative and actual commission calculations.
[ListBullet] Commission reconciliation, approvals, payout status and adjustments.
[ListBullet] User roles, permissions, operational reports, audit trail and exception handling.
[Heading2] 3.2 Out of Scope
[ListBullet] Building or specifying source code, database schemas, APIs or detailed technical architecture.
[ListBullet] Creating dashboards, KPI cards, charts, graphical analytics or dashboard mockups.
[ListBullet] Changing insurer commercial agreements or approving commission rates as part of this BRD.
[ListBullet] Replacing the existing insurer commission reconciliation or finance processes except where integration or hand-off requirements are identified.
[ListBullet] Automated tax/legal interpretation; Finance must confirm applicable treatment and rates.
[Heading1] 4. Stakeholders and User Roles
TABLE:
  | Role | Primary responsibilities | Access boundary
  | BeyondSure Admin | Assign model; set defaults; manage partner permissions; review/approve configurations; view partner hierarchy and audit information. | All partners, subject to internal authorization.
  | Partner Admin | Manage own hierarchy and permitted distribution rules; review commission statements; maintain member assignments. | Own partner and authorized downstream hierarchy.
  | XLNC Admin | Manage XLNC hierarchy and configure distribution by insurer and product; manage permitted overrides. | XLNC hierarchy and authorized insurer-product configurations.
  | Sub-broker / Hierarchy Member | View own business and commission; manage own downstream members if granted authority. | Own account and permitted descendants only.
  | POSP | View own policy and commission statements. | Own policies and commission only.
  | Finance / Payout User | Reconcile approved commission, tax deductions, invoices and payout status. | Finance-authorized records.
  | Operations User | Maintain business records, resolve exceptions and support reconciliation. | Assigned operational scope.
[] Access must be role-based and hierarchy-aware. A POSP must not be able to view another unrelated POSP's policy or commission information.
[Heading1] 5. Business Models
[Heading2] 5.1 Model A - Generic Partner Hierarchical Distribution
[] BeyondSure provides an agreed commission rate to the partner. The partner determines what percentage of its commission entitlement is available for downstream distribution and what portion it retains. The partner may distribute its available amount through one or more hierarchy levels.
[Heading3] 5.1.1 Illustrative Example
TABLE:
  | Particulars | Illustrative value
  | Eligible premium | Rs 1,00,000
  | Commission rate provided by BeyondSure | 15%
  | Total commission entitlement | Rs 15,000
  | Partner distribution percentage | 70%
  | Partner retention percentage | 30%
  | Amount available for downstream distribution | Rs 10,500
  | Partner retained amount | Rs 4,500
[] The partner may configure how the Rs 10,500 available amount is allocated through its hierarchy. This example does not establish whether the allocation is a fixed share of a common pool or a recursive allocation from each parent's entitlement; that rule must be confirmed.
[Heading3] 5.1.2 Generic Model Requirements
[ListBullet] BeyondSure may provide default hierarchy levels and default distribution percentages.
[ListBullet] Partner Admin may customize permitted levels and percentages.
[ListBullet] Partner may define its distribution pool and retention, subject to configured controls.
[ListBullet] Downstream members may distribute their own allocated entitlement further where enabled.
[ListBullet] Member-level overrides may be permitted by role and approval policy.
[ListBullet] Configuration changes must have effective dates and version history.
[Heading2] 5.2 Model B - XLNC Hierarchical Distribution
[] XLNC also operates a parent-child hierarchy. Its distinguishing requirement is that commission distribution percentages are configured separately for each Insurance Company x Product Type combination. The selected insurer-product configuration governs the applicable distribution rules through XLNC's hierarchy.
[] The initial expected hierarchy depth is approximately 20 levels. The BRD requires the ability to manage these levels and, subject to authorization and business rules, add or modify levels.
[Heading3] 5.2.1 Illustrative Commission Rates
TABLE:
  | Insurance company | Product type | Illustrative commission rate from BeyondSure
  | ICICI Lombard | Health | 15%
  | ICICI Lombard | Motor | 12%
  | HDFC ERGO | Health | 18%
  | HDFC ERGO | Motor | 14%
  | Care Health | Health | 20%
[] All rates above are hypothetical examples and must not be treated as approved commercial rates.
[Heading3] 5.2.2 XLNC Configuration Requirements
[ListBullet] XLNC Admin selects an insurance company and product type and configures the applicable hierarchy-wise distribution percentages.
[ListBullet] The same hierarchy may be reused for multiple insurer-product combinations.
[ListBullet] Each insurer-product combination may have its own distribution configuration.
[ListBullet] Different hierarchy levels may have different percentages.
[ListBullet] Individual POSP/member-level overrides may be supported where authorized.
[ListBullet] Retention at relevant levels must be represented separately from downstream distribution.
[ListBullet] Downstream members may distribute their own allocated entitlement further where enabled.
[ListBullet] Configuration must support effective dates, versioning and historical traceability.
[Heading3] 5.2.3 Illustrative XLNC Matrix Structure
TABLE:
  | Insurer | Product | Hierarchy level | Parent member | Child member | Distribution % | Retention % | Effective date
  | ICICI Lombard | Health | Level 1 | XLNC | Member A | To be configured | To be configured | To be set
  | ICICI Lombard | Health | Level 2 | Member A | Member B | To be configured | To be configured | To be set
  | ICICI Lombard | Motor | Level 1 | XLNC | Member A | To be configured | To be configured | To be set
  | HDFC ERGO | Health | Level 1 | XLNC | Member A | To be configured | To be configured | To be set
[] The percentage base must be explicitly confirmed: gross commission entitlement, the parent member's allocated entitlement, or another agreed base. Do not treat this illustrative matrix as an approved calculation rule.
[Heading1] 6. Common Hierarchy Management
[ListBullet] Each hierarchy member must have a unique identifier and an assigned role/type.
[ListBullet] Each member must have a defined parent, except the top-level partner/admin node.
[ListBullet] A member may have multiple children, subject to business rules.
[ListBullet] The hierarchy must prevent circular reporting relationships and invalid parent-child assignments.
[ListBullet] Member status must support at least active and inactive states.
[ListBullet] Hierarchy changes must record who made the change, when it was made, the old relationship, the new relationship and the effective date.
[ListBullet] Historical policies must retain the hierarchy/configuration reference applicable at the time of the policy or commission event, subject to approved adjustment.
[ListBullet] Reassignment must not silently transfer already-earned commission to a new parent.
[Heading2] 6.1 Member Lifecycle Scenarios
TABLE:
  | Scenario | Required business behaviour
  | POSP deactivated | Prevent new allocations to the inactive member from the effective date; retain historical statements and records.
  | Parent removed or deactivated | Require an approved reassignment or defined treatment for existing children; do not orphan members silently.
  | Member moves to another parent | Record effective date and preserve historical parent mapping for earlier policies.
  | Member changes hierarchy level | Apply the new level from the approved effective date; preserve historical calculations.
  | New member added | Allow allocation only from the member's activation/effective date and after required onboarding.
  | Member transferred between partners | Require controlled approval and define treatment of existing policies and outstanding commission.
[Heading1] 7. Commission Calculation and Distribution
[Heading2] 7.1 Required Calculation Stages
[ListNumber] Identify the policy and eligible premium.
[ListNumber] Identify the applicable partner, insurer and product.
[ListNumber] Determine the applicable BeyondSure commission rate and effective date.
[ListNumber] Calculate the total tentative commission entitlement.
[ListNumber] Identify the applicable distribution model and configuration version.
[ListNumber] Calculate the amount available for distribution and any retention, according to the approved model rules.
[ListNumber] Allocate commission to eligible hierarchy members according to the applicable configuration.
[ListNumber] Record the tentative commission at each relevant member/level.
[ListNumber] Reconcile with commission received or recognized from the insurer.
[ListNumber] Record actual commission and any required adjustment to downstream allocations.
[ListNumber] Route eligible amounts for approval.
[ListNumber] Record payable and paid amounts, including applicable tax and deduction treatment.
[Heading2] 7.2 Calculation Controls
[ListBullet] Total downstream distribution plus retention must not exceed the applicable available commission entitlement.
[ListBullet] An allocation must be unique for the relevant policy, commission component, member and configuration version.
[ListBullet] Inactive members must not receive new allocations after their effective deactivation date.
[ListBullet] Expired or future-dated configurations must not be applied outside their effective period.
[ListBullet] Every allocation must be traceable to the originating policy and calculation basis.
[ListBullet] Partial insurer receipts must be distinguishable from the full expected commission.
[ListBullet] Any adjustment must retain the original calculation and record the reason, approver and adjustment date.
[Heading2] 7.3 Tentative, Actual and Payout Statuses
TABLE:
  | Status / stage | Business meaning
  | Tentative | Estimated commission based on the applicable rate/grid and policy data; subject to insurer reconciliation.
  | Received / recognized | Commission amount recorded as received or recognized from insurer, according to the confirmed business trigger.
  | Reconciled | Insurer amount has been matched or reviewed against the policy and expected commission.
  | Approved | Amount has passed the required business/finance approval.
  | Payable | Amount is eligible for payout after required checks, invoices and deductions.
  | Paid | Payout has been processed and payment reference/UTR recorded where applicable.
  | Held / pending | Amount is not currently eligible for payout due to pending insurer receipt, discrepancy or another defined hold reason.
  | Reversed / adjusted | Previously calculated or paid commission has been reduced, reversed or corrected with an audit trail.
[] The business must confirm the exact event that changes tentative commission to actual/recognized commission. Insurer receipt, reconciliation approval and payout approval are separate milestones and should not be conflated.
[Heading1] 8. End-to-End Business Workflows
[Heading2] 8.1 Partner onboarding and model assignment
[ListNumber] BeyondSure creates or identifies the partner record.
[ListNumber] BeyondSure assigns the Generic or XLNC model.
[ListNumber] Required partner, tax and user information is verified through the existing onboarding process.
[ListNumber] BeyondSure applies default settings and defines the partner's permitted configuration actions.
[ListNumber] The partner administrator is activated and mapped to the partner.
[Heading2] 8.2 Generic hierarchy configuration
[ListNumber] Partner Admin reviews the default hierarchy and distribution settings.
[ListNumber] Partner Admin creates or updates permitted levels and parent-child mappings.
[ListNumber] Partner Admin sets distribution and retention values under the approved calculation basis.
[ListNumber] System validations check that the configuration does not exceed the permitted entitlement.
[ListNumber] Configuration is submitted for approval if maker-checker control applies.
[ListNumber] Approved configuration becomes effective on its configured date.
[Heading2] 8.3 XLNC insurer-product configuration
[ListNumber] XLNC Admin selects an insurer and product type.
[ListNumber] XLNC Admin views the applicable commission rate supplied by BeyondSure.
[ListNumber] XLNC Admin configures distribution and retention values for the relevant hierarchy levels/members.
[ListNumber] XLNC Admin repeats the configuration for other insurer-product combinations as required.
[ListNumber] Validations and approval checks are performed.
[ListNumber] Approved configuration is versioned and becomes effective on its configured date.
[Heading2] 8.4 Policy commission processing
[ListNumber] Policy data is recorded or received from the relevant business process.
[ListNumber] Eligible premium, insurer, product, partner and policy identifiers are established.
[ListNumber] The applicable commission rate and configuration version are identified.
[ListNumber] Tentative commission entitlement and hierarchy allocations are calculated.
[ListNumber] Policy-level and member-level commission records are made available to authorized users.
[Heading2] 8.5 Insurer reconciliation and payout
[ListNumber] Insurer commission statement/receipt is recorded through the existing reconciliation process.
[ListNumber] Expected and actual commission are compared.
[ListNumber] Discrepancies, partial receipts and held amounts are identified.
[ListNumber] Required adjustments are calculated and recorded with reason codes.
[ListNumber] Eligible commission is submitted for approval.
[ListNumber] Finance processes payout after applicable invoice, tax and control checks.
[ListNumber] Payment status and reference are recorded.
[Heading2] 8.6 Configuration or hierarchy change
[ListNumber] Authorized user submits a proposed change with reason and effective date.
[ListNumber] System validates the change against hierarchy and distribution rules.
[ListNumber] Required approver reviews the change.
[ListNumber] Approved change is versioned and applied from the effective date.
[ListNumber] Historical policy allocations remain linked to the prior version unless an approved adjustment is recorded.
[Heading1] 9. Functional Requirements Register
TABLE:
  | ID | Requirement | Business requirement | Model | Primary role | Priority
  | FR-001 | Model assignment | BeyondSure Admin assigns Generic or XLNC model to a partner. | Both | BeyondSure Admin | Must Have
  | FR-002 | Default configuration | BeyondSure can define default hierarchy and distribution settings for a partner/model. | Generic | BeyondSure Admin | Must Have
  | FR-003 | Partner hierarchy | Authorized partner user can create and maintain parent-child members. | Both | Partner Admin | Must Have
  | FR-004 | XLNC hierarchy depth | Support the initial XLNC requirement of approximately 20 hierarchy levels, with controlled extension. | XLNC | XLNC Admin | Must Have
  | FR-005 | Insurer-product configuration | Authorized XLNC user configures distribution separately by insurer and product type. | XLNC | XLNC Admin | Must Have
  | FR-006 | Level-wise allocation | Configure distribution percentages at relevant hierarchy levels. | Both | Partner/XLNC Admin | Must Have
  | FR-007 | Member override | Allow member-level override where explicitly permitted. | Both | Partner/XLNC Admin | Should Have
  | FR-008 | Retention | Record retained portion separately from downstream allocation. | Both | Partner/XLNC Admin | Must Have
  | FR-009 | Effective dating | Configurations and hierarchy changes have effective dates. | Both | Authorized Admin | Must Have
  | FR-010 | Version history | Retain prior configuration versions and change audit. | Both | BeyondSure Admin | Must Have
  | FR-011 | Tentative commission | Calculate tentative commission using applicable policy and commission inputs. | Both | System / Operations | Must Have
  | FR-012 | Hierarchy allocation | Allocate tentative commission according to the applicable model configuration. | Both | System / Operations | Must Have
  | FR-013 | Actual reconciliation | Record actual insurer commission and identify variances. | Both | Operations / Finance | Must Have
  | FR-014 | Partial receipt and hold | Support partial, pending and held commission states. | Both | Operations / Finance | Must Have
  | FR-015 | Approval | Support configured approval controls for distribution changes and payout stages. | Both | Approver | Must Have
  | FR-016 | Payout status | Record payable, paid and payment reference information. | Both | Finance | Must Have
  | FR-017 | Role-based access | Restrict data and actions by role, partner and hierarchy. | Both | Admin | Must Have
  | FR-018 | Operational statements | Generate authorized policy/member/hierarchy commission reports. | Both | Authorized Users | Must Have
  | FR-019 | Reversal and adjustment | Record commission reversals and adjustments with reason and audit history. | Both | Operations / Finance | Must Have
  | FR-020 | Tax separation | Keep commission distribution logic separate from GST/TDS calculations. | Both | Finance | Must Have
  | FR-021 | Member lifecycle | Support activation, deactivation and reassignment with effective dates. | Both | Partner/XLNC Admin | Must Have
  | FR-022 | Export | Allow authorized users to download relevant operational reports. | Both | Authorized Users | Should Have
[Heading1] 10. Business Rules and Validations
TABLE:
  | Rule ID | Business rule | Model | Validation / expected outcome
  | BR-001 | A partner must have one assigned commission distribution model for the applicable business scope. | Both | Prevent processing where model is missing or ambiguous.
  | BR-002 | Generic model uses partner-level distribution and retention settings. | Generic | Validate configured distribution against the confirmed entitlement base.
  | BR-003 | XLNC configuration is separately maintained for each insurer-product combination. | XLNC | Do not reuse another insurer-product configuration unless explicitly configured as a default.
  | BR-004 | A member must have a valid parent relationship, except the top-level node. | Both | Prevent orphaned or circular hierarchy relationships.
  | BR-005 | Distribution plus retention must not exceed the applicable available entitlement. | Both | Block or route invalid configuration for correction.
  | BR-006 | Only active and eligible members can receive new commission allocations. | Both | Validate member status and effective dates.
  | BR-007 | Configuration must be effective on the relevant policy/commission date according to the approved date basis. | Both | Use the approved effective-date rule and retain version reference.
  | BR-008 | Member-level overrides apply only where permitted and approved. | Both | Validate override authority and audit the exception.
  | BR-009 | Tax deductions are calculated separately from gross commission distribution. | Both | Use Finance-approved tax status and rate inputs.
  | BR-010 | A reversal must reference the original commission allocation. | Both | Prevent untraceable negative or duplicate adjustments.
[Heading1] 11. Operational Reports and MIS
[] Dashboards, graphical analytics, KPI cards and visual summary panels are explicitly excluded. The following operational reports and downloadable statements are in scope.
TABLE:
  | Report ID | Report name | Minimum fields / content
  | RPT-001 | Partner-wise commission distribution | Partner, policy count, premium, entitlement, distributed, retained, pending, approved and paid amounts.
  | RPT-002 | Insurer-wise and product-wise commission | Insurer, product, policy, premium, commission rate, tentative and actual commission.
  | RPT-003 | Hierarchy-wise distribution statement | Hierarchy member, parent, level, policy, allocated amount, retention and status.
  | RPT-004 | Member-wise commission statement | Member ID/name, policy details, premium, gross entitlement, allocation, tax and net payable.
  | RPT-005 | Policy-wise calculation report | Policy identifiers, insurer, product, eligible premium, rate, configuration version and allocation breakdown.
  | RPT-006 | Tentative versus actual reconciliation | Expected amount, received/recognized amount, variance, hold reason and adjustment.
  | RPT-007 | Insurer receipt and pending report | Insurer, statement/receipt reference, policy, amount received, pending amount and date.
  | RPT-008 | Retained versus distributed report | Partner/member, entitlement, retained amount and downstream allocation.
  | RPT-009 | Approved versus paid report | Approved amount, payable amount, deductions, paid amount, date and payment reference.
  | RPT-010 | Configuration audit report | Old and new values, user, timestamp, approver, reason and effective date.
  | RPT-011 | Exception and reversal report | Policy, member, exception/reversal type, amount, reason, approval and status.
[] Reports must support relevant date, partner, insurer, product, member, hierarchy level and status filters where applicable. Access and export must follow role and hierarchy permissions.
[Heading1] 12. Finance, GST and TDS Requirements
[ListBullet] Maintain PAN and GSTIN details and GST registration status for relevant payout entities/members.
[ListBullet] Keep gross commission entitlement and hierarchy distribution separate from tax deductions and net payout.
[ListBullet] Apply GST and TDS treatment based on Finance-approved rules, entity status and applicable law.
[ListBullet] Do not hardcode tax rates as permanent business rules; maintain configurable and effective-dated tax inputs as confirmed by Finance.
[ListBullet] Support invoice requirement, invoice receipt/status and payout eligibility checks where applicable.
[ListBullet] Record gross amount, applicable GST treatment, TDS, other approved deductions and net payable separately.
[ListBullet] Provide reconciliation between commission entitlement, hierarchy allocations, finance-approved payout and actual payment.
[] Finance must confirm the tax treatment for each type of hierarchy member and whether the member is paid directly or through an upstream partner. This BRD does not determine legal or tax treatment.
[Heading1] 13. Integration and Access Requirements
[ListBullet] The BeyondSure portal should provide an access path to the relevant Concord commission functionality.
[ListBullet] User identity and assigned role must be recognized when the user enters Concord from the portal.
[ListBullet] Users must see only permitted partner, hierarchy, policy and commission records.
[ListBullet] Existing policy, partner, insurer, product, commission grid, reconciliation and payout data sources should be assessed for required business hand-offs.
[ListBullet] Business and IT teams must confirm which existing records are authoritative for partner identity, policy status, insurer commission receipt and payout status.
[Heading1] 14. Exceptions, Reversals and Adjustments
TABLE:
  | Scenario | Required business treatment / control
  | Insurer pays less than expected | Record variance; calculate adjusted actual entitlement; determine downstream adjustment and hold/approval treatment.
  | Insurer pays more than expected | Record additional receipt; confirm whether and how the additional amount is distributed under the applicable rules.
  | Partial insurer receipt | Distinguish received and pending portions; avoid treating the full expected amount as paid/available.
  | Commission held | Record hold reason, amount and release condition; carry forward until resolved.
  | Policy cancellation | Reverse or adjust related commission allocations based on insurer reversal and approved business rules.
  | Endorsement / premium change | Reassess eligible premium and commission components; retain link to original policy and adjustment.
  | Refund / reversal | Create traceable negative adjustment against the original allocation.
  | Renewal | Apply the applicable renewal eligibility and commission configuration; do not assume fresh-business rules.
  | Commission grid change | Use approved effective-date rules; do not silently recalculate prior policies.
  | Hierarchy change after policy issuance | Preserve original hierarchy mapping unless an authorized retrospective adjustment is approved.
[Heading1] 15. Non-Functional Requirements
TABLE:
  | Area | Business expectation | Owner / confirmation
  | Security and access | Only authorized users can view or change partner, hierarchy and commission information. | IT / Product
  | Data privacy | Member and policy information must be restricted to legitimate business access. | IT / Compliance
  | Auditability | Changes to hierarchy, configuration, commission and payout must be traceable. | Product / IT
  | Accuracy | Commission calculations and reconciliation must be reproducible from source inputs and configuration version. | Business / IT
  | Scalability | The solution should accommodate partner growth and XLNC's initial 20-level hierarchy requirement. | IT
  | Performance | Processing and report generation must meet operational needs; numeric targets to be confirmed. | IT / Operations
  | Availability | Availability expectations and support windows to be confirmed. | IT / Operations
  | Usability | Configuration workflows should be understandable to authorized business users and minimize manual ambiguity. | Product
  | Maintainability | Business-controlled configuration changes should not require routine IT intervention where permissions allow. | Product / IT
  | Integration | Existing Concord and BeyondSure portal dependencies must be identified and validated. | IT
[Heading1] 16. Business Acceptance Criteria
TABLE:
  | ID | Scenario | Acceptance condition
  | AC-001 | Partner model assignment | An authorized BeyondSure user can assign Generic or XLNC to a partner and the assigned model governs applicable configuration.
  | AC-002 | Generic distribution | A Generic partner can configure its permitted distribution and retention settings and the calculation can be traced to those settings.
  | AC-003 | XLNC insurer-product rules | XLNC can maintain distinct distribution configurations for different insurer-product combinations.
  | AC-004 | Hierarchy depth | XLNC can represent its initial approximately 20-level hierarchy and valid parent-child relationships.
  | AC-005 | Member access | A POSP can access only their own permitted policy and commission information.
  | AC-006 | Over-allocation prevention | Invalid configurations that exceed the applicable entitlement are rejected or routed for correction.
  | AC-007 | Effective dating | A policy calculation uses the configuration applicable under the approved effective-date rule.
  | AC-008 | Actual reconciliation | Tentative and actual commission are distinguishable and variances are traceable.
  | AC-009 | Partial receipt | Partial receipts and pending balances are separately identifiable.
  | AC-010 | Reversal | A cancellation or reversal is linked to the original allocation and recorded with reason and approval.
  | AC-011 | Tax separation | Gross commission allocation, taxes/deductions and net payout are separately represented.
  | AC-012 | Audit | A configuration or hierarchy change records actor, date, old value, new value, effective date and approval where applicable.
  | AC-013 | Operational MIS | Authorized users can generate and download relevant operational statements without dashboard functionality.
[Heading1] 17. Assumptions, Dependencies and Open Questions
[] The following items are not treated as approved business rules. They require confirmation before functional specifications and development estimates are finalized.
TABLE:
  | ID | Open question | Question for confirmation | Business impact | Owner
  | OQ-01 | Generic distribution base | Are level percentages fixed shares of one common distribution pool, or does each parent distribute from its own allocated entitlement? | Changes calculation sequence and total allocation logic. | Business / Operations
  | OQ-02 | XLNC percentage base | Are XLNC percentages applied to gross commission entitlement or the parent member's allocated entitlement? | Determines how commission flows through all XLNC levels. | Business / XLNC
  | OQ-03 | Percentage granularity | Are percentages configured by level, member, or both? Which takes precedence? | Determines override and validation rules. | Business / XLNC
  | OQ-04 | Further distribution | Can every hierarchy member distribute onward, or only selected roles/levels? | Determines hierarchy permissions and allocation behaviour. | Business
  | OQ-05 | Multiple hierarchies | Can a member belong to more than one hierarchy or partner? | Affects member identity and allocation controls. | Business / Product
  | OQ-06 | Actual commission trigger | Which event defines actual commission: insurer receipt, reconciliation approval, or another milestone? | Affects status and payout eligibility. | Operations / Finance
  | OQ-07 | Approval workflow | Which configuration changes and payout actions require maker-checker approval? | Affects governance and user roles. | Business / Finance
  | OQ-08 | Historical changes | Can a hierarchy or rate change ever be applied retrospectively? Who can authorize it? | Affects historical recalculation and audit. | Business / Finance
  | OQ-09 | Insurer-product mapping | Who owns the master mapping of insurer and product types for XLNC configuration? | Affects configuration completeness and consistency. | Operations / Product
  | OQ-10 | Actual commission variance | How should excess or short insurer commission be distributed or recovered across the hierarchy? | Affects adjustment and recovery rules. | Business / Finance
  | OQ-11 | Tax and invoice treatment | How do GST, TDS and invoicing apply to each hierarchy member and payment route? | Affects net payout and compliance. | Finance / Compliance
  | OQ-12 | Multiple commission components | How should policies with separate OD/TP or multiple product components be treated? | Affects commission basis and reporting. | Operations
  | OQ-13 | Member transfer | What happens to earned, pending and future commission when a member changes parent or partner? | Affects ownership of historical and future allocations. | Business / Operations
  | OQ-14 | Configuration defaults | Can XLNC copy an existing insurer-product configuration as a starting template? | Affects setup efficiency but must not imply shared live rules. | XLNC / Product
  | OQ-15 | Payout route | Is each hierarchy member paid directly or does payout flow through an upstream partner? | Affects invoicing, tax and payout controls. | Finance / Business
[Heading2] 17.1 Assumptions and Dependencies
[ListBullet] Existing partner, policy, insurer, product and commission grid records are available or can be mapped for use by Concord.
[ListBullet] BeyondSure will define which commission rate is applicable for each partner/policy and the effective-date basis.
[ListBullet] Finance will confirm tax, invoice and payout treatment before those rules are finalized.
[ListBullet] Business owners will approve the distribution base and hierarchy allocation methodology for each model.
[ListBullet] Portal and Concord user identity mapping will be validated by Product and IT.
[ListBullet] Illustrative commission rates and amounts in this BRD are not commercial commitments.
[Heading1] 18. Glossary
TABLE:
  | Term | Meaning
  | BeyondSure commission rate | Commission rate applicable to the partner as provided/approved by BeyondSure.
  | Commission entitlement | Gross commission amount calculated using the applicable eligible premium and commission rate.
  | Distribution pool | Portion of commission entitlement made available for downstream allocation under the applicable model.
  | Distribution percentage | Percentage used to determine the amount allocated to a hierarchy member, based on the confirmed calculation base.
  | Retention percentage | Portion retained by the partner or hierarchy member rather than distributed further.
  | Hierarchy level | A position in the parent-child distribution structure.
  | Parent member | Member responsible for one or more downstream child members.
  | Child member | Member mapped below a parent in the hierarchy.
  | Sub-broker | A downstream insurance distribution partner/member.
  | POSP | Point of Sales Person operating under the relevant partner/hierarchy.
  | Tentative commission | Estimated commission based on current policy and commission inputs, subject to reconciliation.
  | Actual commission | Commission amount recognized after the agreed insurer reconciliation milestone.
  | Approved commission | Commission amount approved under the applicable business/finance controls.
  | Payable commission | Approved amount eligible for payout after required checks.
  | Paid commission | Amount for which payout has been processed and recorded.
  | Effective date | Date from which a hierarchy or commission configuration is applicable.
  | Member-level override | A permitted exception to the standard level-wise distribution configuration for a specific member.
[Heading1] Document Sign-off
TABLE:
  | Function | Name | Comments / Conditions | Sign-off date
  | Business / Operations |  |  | 
  | Finance |  |  | 
  | Product |  |  | 
  | IT |  |  | 
[] End of document.
