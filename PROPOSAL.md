# BeyondSure — Commission Automation Platform
### Solution Proposal (approved)

> A unified, audited web platform that automates BeyondSure's commission cycle end to end — replacing today's manual Excel, Google Sheets and notebook workflow.

- **Product:** Commission Automation Platform
- **Company:** BeyondSure · Insurance4Life
- **Status:** Approved — moving to build
- **Source requirement:** BRD — Automation of Commission Model
- **Audience for this doc:** Engineering / coding agents building the platform

> **Note for implementers:** This is the approved solution proposal, transcribed from the PDF for easy machine reading. Diagrams from the PDF are represented here as structured text and tables. It defines **what** to build and **how** it fits together — not sequencing/effort. Open questions that affect implementation are listed in the final section.

---

## Table of contents

1. [Executive Summary](#1-executive-summary)
2. [Proposed Solution & Scope](#2-proposed-solution--scope)
3. [Functional Modules](#3-functional-modules)
4. [End-to-End Process Flow](#4-end-to-end-process-flow)
5. [Commission Calculation Logic](#5-commission-calculation-logic)
6. [Reconciliation & Approval Workflow](#6-reconciliation--approval-workflow)
7. [Solution Architecture & Technology](#7-solution-architecture--technology)
8. [Data Model](#8-data-model)
9. [Reports, Dashboards & Notifications](#9-reports-dashboards--notifications)
10. [Security, Roles, Audit & Compliance](#10-security-roles-audit--compliance)
11. [Risks & Mitigation](#11-risks--mitigation)
12. [Assumptions, Dependencies & Out-of-Scope](#12-assumptions-dependencies--out-of-scope)
13. [Open Questions](#13-open-questions)

---

## 1. Executive Summary

This proposal sets out a single, audited **web platform** that automates BeyondSure's commission cycle end to end — replacing today's manual spreadsheet and notebook workflow.

The platform ingests policy data from all sources, applies versioned referral grids, computes commission with full GST / TDS / partner-tier logic, reconciles against insurer MIS, routes records through a structured approval workflow, and auto-generates partner MIS, insurer invoices, dashboards and notifications — all on an auditable database with role-based access.

**At a glance**

| Metric | Value |
|---|---|
| Product lines covered | 5 — Health, Motor, Life, SME, Travel |
| Functional modules | 10 |
| User roles | 4 — Admin, Operations, Finance, Viewer |
| Auditability | 100% of calculations & approvals captured in an audit trail |

**Target outcomes**

- **Accuracy & trust** — one calculation engine replaces hand-built formulas. No more `#REF!` errors, mismatched partner names, or duplicated rows. Every figure is explainable.
- **Throughput** — bulk upload, automatic reconciliation and one-click MIS generation turn a manual close into a reviewed, repeatable cycle.
- **Control & audit** — structured approvals, old-vs-new value history and timestamped logs make every payout defensible for finance and compliance.

---

## 2. Proposed Solution & Scope

A multi-user web application with a calculation / reconciliation core, an approval workflow, and reporting. Scope is grouped into two phases — a core platform first, then partner self-service — so the riskier external integrations follow once the core is proven.

### Phase 1 — Core platform & automation
- Bulk upload of offline data + portal / online data ingestion
- Consolidated **Business Closure Sheet**
- Referral-grid upload & rate application across the dataset (product / segment / insurer)
- Commission **calculation engine** → Master Payout Sheet
- Automated **reconciliation** of insurer MIS vs. Master Payout
- Automated **partner payout MIS** generation
- **Approval workflow** management
- Email notifications & MIS sharing
- Dashboards & reporting
- Insurer invoice generation (commission receivable)

### Phase 2 — Partner self-service & payouts
- Partner portal — partners view their MIS and **upload invoices** directly
- **Direct payout execution** after final validation & approval
- Invoice status & payout tracking for partners

### Future scope
- Insurer portal / API integration for auto data pull
- Bulk NEFT & direct bank-transfer integration
- Productise as a scalable multi-tenant SaaS

---

## 3. Functional Modules

Ten modules make up the platform. Each is independently testable and maps directly to a BRD requirement.

| # | Module | Responsibility |
|---|---|---|
| **M1** | Data Ingestion & Consolidation | Bulk upload of offline data, ingestion of portal / online & lead data, validation, de-duplication, and a consolidated Business Closure Sheet. |
| **M2** | Referral Grid Management | Upload monthly rate grids per product. Versioned & archived. Rates resolved by product, segment, insurer, partner type and sum insured. |
| **M3** | Commission Calculation Engine | Applies rates across the dataset; computes gross referral, GST, TDS, net payable; handles partner tiers, motor OD / TP logic and renewal hold. |
| **M4** | Reconciliation Engine | Matches insurer MIS against the Master Payout on policy & premium; flags mismatches and `out > in` cases; holds and routes them. |
| **M5** | Approval Workflow | Multi-step approvals (Pooja → Rashi → Deepak → Finance). Approvers can edit, reject or send back; every action recorded. |
| **M6** | Partner MIS & Invoicing | Generates per-partner payout MIS (only paid-out policies) and insurer commission invoices, in the required formats. |
| **M7** | Dashboards & Reports | Payout (partner-wise), insurer-wise commission, pending & recovery tracking, plus the six BRD reports incl. GST / TDS & error reports. |
| **M8** | Notifications & Email | Automated partner MIS emails, upload success / failure alerts, and reconciliation-mismatch alerts to Financial Operations. |
| **M9** | User Management & RBAC | Roles — Admin, Operations, Finance, Viewer — with scoped permissions; partner logins added in Phase 2. |
| **M10** | Audit & Compliance | Timestamped change tracking, old-vs-new values, approval / rejection history, and a historical referral-rate archive. |

---

## 4. End-to-End Process Flow

The platform automates the BRD workflow as a guided pipeline. Operations drives ingestion and calculation; reconciliation, approval and payout follow. A record that fails reconciliation can be placed on **hold** and carried to the next cycle.

**Stage A — Ingest & Calculate**
1. **Data Upload** — offline bulk upload + portal / lead ingestion
2. **Validation** — schema, de-dup, partner-name normalisation
3. **Internal Reconcile** — consistency checks within the consolidated dataset
4. **Referral Mapping** — resolve the applicable rate from the grid per policy
5. **Commission Calc** — run the calculation engine (see §5)
6. **Master Payout MIS** — produce the Master Payout Sheet

**Stage B — Reconcile & Approve**
7. **Insurer Reconcile** — match insurer MIS against Master Payout → mismatches go to **HOLD** and carry to the next cycle
8. **Approval Workflow** — route records through the approval chain (see §6)

**Stage C — Share & Pay**
9. **Partner MIS** — generate per-partner payout MIS (paid-out policies only)
10. **Email Sharing** — send MIS to partners & internal recipients
11. **Invoice Collection** — collect / generate invoices
12. **Payment Processing** — release approved payouts

> **HOLD branch:** any record failing reconciliation (step 7) or approval (step 8) is parked on hold and automatically carried into the next payout cycle.

---

## 5. Commission Calculation Logic

The engine encodes the BRD formulas exactly and makes them **configurable**. A single policy becomes a net payable amount as follows.

### Core formula

```text
# per-policy referral
Gross Referral = Net Premium × Referral Rate
GST            = Gross Referral × 18%
Final Referral = Gross Referral + GST
Net Payable    = Final Referral − TDS
```

### Rules

| Rule | Logic |
|---|---|
| TDS — organisation / GST-registered | **2%** |
| TDS — individual partner | **1%** |
| Partner Type 1 (current) | **70%** of incoming commission |
| Partner Type 2 (SaaS) | **85%** of incoming commission |
| Renewal-only partners | Release **50%**; hold 50% until a fresh policy is booked |

### Per-policy calculation flow

```
Net Premium (Motor: OD / TP / NP basis)
        │
        ▼   × Referral Rate (from grid)          ← partner tier 70% / 85%
Gross Referral Fee
        │
        ▼   + GST 18%
Final Referral
        │
        ▼   − TDS (1% / 2%)                        ← by entity type
Net Payable                                        ← renewal-only: 50% hold?
```

### Motor — special handling

Motor must consider both **OD (Own Damage)** and **TP (Third Party)**, choosing the applicable calculation basis by vehicle category and policy structure. The engine externalises this as a configurable rule set.

| Vehicle category | Policy structures | Amount taken for calculation |
|---|---|---|
| PVT Car | Bundle · OD · Package (Comp) · TP | **OD amount** or **Net Premium**, whichever is applicable per the rule matrix — captured as a configurable "calculation basis" per row. |
| Two-Wheeler | Bundle · OD · Package · TP | ″ |
| Commercial Vehicle | Bundle · OD · Package · TP | ″ |
| MISD / PCV | Bundle · OD · Package · TP | ″ |

> **Design note (important for implementation):** All rates, TDS %, GST %, tier % and the motor basis matrix are stored as **configuration, not code** — so finance / ops can adjust them without a release, and every change is versioned for audit.

---

## 6. Reconciliation & Approval Workflow

### Reconciliation logic

Insurer portal / MIS data is matched against the Master Payout for the incoming commission. Checks include:

- Policy number match
- Premium amount match
- Incoming commission `>` outgoing commission

**Mismatch handling**
- Highlight mismatched records
- Auto-create a mismatch MIS & notify Financial Operations
- Keep such policies on **payout hold** until manual approval
- Carry unpaid policies to the next payout cycle

### Approval chain

```
Calculated record
        │
        ▼
Pooja — Operations ──┐
        │            │  edit · reject · send back
        ▼            │  (any step can send a record back up the chain)
Rashi — Review ──────┘
        │
        ▼
Deepak — Approve
        │
        ▼
Finance — Release
```

Per step, an approver can **edit data**, **reject a record**, or **send it back**.

> **Every action is recorded:** at each step the platform stores who acted, the decision, any comments, and the before / after values — giving finance and compliance a complete, defensible history of how a payout was approved.

---

## 7. Solution Architecture & Technology

A conventional, well-understood layered web architecture: a browser front-end, a services layer holding the business logic, an asynchronous worker tier for heavy jobs (imports, calculation, MIS, email), and a SQL database with file / document storage.

### Layers

- **Presentation · Web Portal** — Operations · Finance · Admin · *Partner (Phase 2)*
- **Application Services · Business Logic** — Ingestion · Rate Engine · **Commission Engine** · Reconciliation · Approvals · MIS / Reporting · Invoicing · Notifications
- **Platform · Cross-cutting** — Auth & RBAC · Audit Logging · Job Scheduler / Queue
- **Data** — SQL Database (policies · payouts) · Rate Archive (versioned grids) · Document Store (uploads · MIS · PDFs)
- **Integrations & Sources** — BeyondSure Portal (policy feed) · Lead Sheet (leads data) · Insurer MIS (import) · *Email / NEFT (future)*

*Deployment:* containerised · horizontally scalable services · regular backups · environment separation (dev / staging / prod).

### Recommended technology stack

> Chosen for fit with the finance- and data-heavy nature of the work, and for hiring familiarity. Final choice should align with BeyondSure's existing standards — see §13, Q1.

| Layer | Recommendation | Why | Alternatives |
|---|---|---|---|
| Front-end | React + TypeScript; data-grid component (e.g. AG Grid) | Heavy tabular review / edit UX; mature ecosystem | Angular, Vue |
| Back-end | Python (Django / FastAPI) | Reuses existing pandas / notebook logic; strong for financial calc & Excel I/O | Node.js, Java |
| Database | PostgreSQL (managed / cloud) | BRD asks for SQL / cloud DB; reliable, strong for reporting | MySQL, SQL Server |
| Async / jobs | Celery + Redis (or RQ) | Bulk imports, calculation runs, MIS & email run off the request path | Cloud queues |
| File / docs | Object storage (S3-compatible); `openpyxl` & PDF output | Matches current Excel formats; durable storage | Azure Blob, GCS |
| Auth | JWT + RBAC; optional Google Workspace SSO | Simple internal access; SSO if standardised | Keycloak, Auth0 |
| Hosting | Containerised (Docker) on a managed cloud | Repeatable deploys, easy scaling & backups | On-prem / VM |

---

## 8. Data Model

High-level entities and relationships (illustrative, **not** the final physical schema). The model unifies today's separate product masters into a single **Policy** table (with product-specific attributes), and adds the entities needed for rates, calculation, reconciliation, approvals, invoicing and audit.

### Entities

**Partner**
| Field | Notes |
|---|---|
| type | Type 1 (current) / Type 2 (SaaS) — drives tier % |
| gst_status | Registered / not — affects TDS basis |
| tds_basis | Organisation (2%) / individual (1%) |
| rm | Relationship manager |
| emails | Notification recipients |
| renewal_hold_flag | If renewal-only, apply 50% hold rule |
| rate_tier_mapping | Link to applicable rate tier |

**RateGrid** (versioned)
| Field | Notes |
|---|---|
| product | Health / Motor / Life / SME / Travel |
| segment | Business segment |
| insurer | Insurer |
| partner_type | Type 1 / Type 2 |
| sum_insured_band | Banding for rate resolution |
| rate | Referral rate |
| effective_month | Version key |
| — | Archived history retained for reconciliation & audit |

**Policy** (consolidates per-product masters)
| Field | Notes |
|---|---|
| policy_no | Unique |
| segment | |
| type / plan | |
| insurer | |
| net_premium | |
| od_amount / tp_amount | Motor |
| gst | |
| sum_insured | |
| dates | Issue / start / end |
| product_attributes | Product-line-specific fields |
| source | portal / lead / upload |

**CommissionRecord**
| Field | Notes |
|---|---|
| gross_referral | |
| gst | |
| final_referral | |
| tds_pct / tds | |
| net_payable | |
| incoming_vs_outgoing | For reconciliation check |
| status | calc / hold / approved |
| rate_used | Exact rate applied — for explainability |

**ReconciliationItem**
| Field | Notes |
|---|---|
| insurer_mis_value | Value from insurer MIS |
| match_result | matched / mismatch |
| variance | Difference vs Master Payout |
| hold_reason | If parked |

**Approval**
| Field | Notes |
|---|---|
| step | Which stage in the chain |
| actor | User who acted |
| decision | approve / reject / send-back / edit |
| comment | |
| timestamp | |
| before_values / after_values | Change capture |

**PayoutBatch**
| Field | Notes |
|---|---|
| month | Payout cycle |
| partner | |
| totals | |
| status | |
| mis_file_ref | Generated MIS document |

**Invoice**
| Field | Notes |
|---|---|
| party | insurer / partner |
| amount / gst | |
| status | |
| doc_ref | Document store reference |

**User & Role**
| Field | Notes |
|---|---|
| role | Admin / Operations / Finance / Viewer |
| permissions | Scoped per role |
| partner_login | Phase 2 |

**AuditLog** — append-only log spanning all entities (who / what / when, before/after).

### Relationships

- **Partner** `1 — ∞` **Policy**
- **RateGrid** `∞ : 1` **Policy** (a policy resolves to one applicable rate; a rate applies to many policies)
- **Policy** `1 — 1` **CommissionRecord**
- **CommissionRecord** `1 — 1` **ReconciliationItem**
- **Policy** `1 — ∞` **Approval**
- **PayoutBatch** `1 — ∞` **Policy** (via CommissionRecord)
- **PayoutBatch** `1 — ∞` **Invoice**
- **User** acts on **Approval**
- **AuditLog** references all entities

---

## 9. Reports, Dashboards & Notifications

### Dashboards
- **Payout — partner-wise** — per-partner commission, GST, TDS & net payable
- **Insurer-wise commission** — drives the invoices raised to insurers
- **Pending cases** — policies on hold awaiting insurer payout
- **Recovery tracking** — amounts recovered on cancelled cases

### Reports (from the BRD)

| Report | Basis |
|---|---|
| Partner Payout MIS | Commission payable from BeyondSure to partners |
| Insurance Company Commission Report | Commission receivable from insurers to BeyondSure |
| Recovery Amount Report | Amounts recovered by insurers for cancelled policies / cases |
| Pending Payout Report | Policies on hold due to non-receipt of commission from insurers |
| Error Report | Reconciliation mismatches, duplicates, and `out > in` cases |
| GST & TDS Report | GST and TDS applicable to partner payouts & commission processing |

### Notifications & email
- **Automated:** partner MIS email sharing · upload success / failure alerts · reconciliation-mismatch alerts
- **Recipients:** Pooja Shedge · Rashi Ma'am · Shrinivas Sir & team · Financial Operations team
- **Formats:** Excel MIS attachments · PDF invoices · in-app notification centre

---

## 10. Security, Roles, Audit & Compliance

### User roles (RBAC)

| Role | Access | Typical actions |
|---|---|---|
| Admin | Full access | Configuration, user management, all data |
| Operations | Upload / edit | Data upload, rate grids, calculation runs, MIS prep |
| Finance | Approval / payout | Review, approve, release payouts, invoices |
| Viewer | Read only | Dashboards & reports |

### Audit & compliance
- Track all user changes (who / what / when)
- Store old vs. new values for every edit
- Timestamped approval / rejection history
- Historical referral-rate archive

### Security practices
- Role-based access & least privilege
- Encrypted transport (TLS) & encrypted storage
- Environment separation (dev / staging / prod)
- Regular automated backups & restore drills

> **Data sensitivity:** the system holds customer PII and financial data. Access controls, audit logging and backups are first-class requirements. Data-retention and access policies to be confirmed with management (see §13, Q9).

---

## 11. Risks & Mitigation

Risks that affect the **solution** — data quality, calculation correctness and integration variability — and how the design addresses them.

| Risk | Mitigation in the design |
|---|---|
| Messy / inconsistent source data (duplicate partner names, broken cells, varied formats) | Standardised upload templates; strong validation & de-duplication; a partner master with name normalisation |
| Calculation errors or disputes on payouts | Configuration-driven rules; test cases reconciled against the existing sheets; full audit of every figure |
| Insurer MIS formats vary & change | Configurable import mappings per insurer; clear mismatch handling & a hold queue |
| Motor OD / TP rule complexity | Externalise the basis matrix as configuration; validate against historical motor data with finance |
| Scope creep across modules | Clearly grouped Phase 1 scope; defer additions to Phase 2 / future scope |
| GST / TDS compliance correctness | Finance sign-off on rules; a dedicated GST / TDS report; versioned rate & rule history |

---

## 12. Assumptions, Dependencies & Out-of-Scope

### Assumptions & dependencies
- Monthly referral grids are provided in an agreed template
- Insurer data is available and reasonably accurate
- Approval participants are available to review records
- Historical data is available for reconciliation & pending payouts
- Access can be provided to portal / lead-sheet data sources

### Out of scope (Phase 1)
- Partner self-service portal & partner invoice upload — *Phase 2*
- Direct payout execution / bulk NEFT / bank transfer — *Phase 2*
- Insurer portal / API integration (auto pull) — *Future*
- Multi-tenant SaaS productisation — *Future*
- Accounting / ERP integration (unless confirmed)

### Success criteria
- **Accuracy** — error-free payout MIS, reconciled against existing sheets
- **Throughput** — faster monthly reconciliation & close
- **Less manual work** — material reduction in hand-built spreadsheet effort
- **Auditability** — every figure & approval is traceable

---

## 13. Open Questions

Decisions needed to firm up the build. (Carried over from the proposal — resolve before / during implementation.)

| # | Question | Why it matters |
|---|---|---|
| 1 | Build in-house, or align to an existing BeyondSure tech stack / standards? | Drives stack choice, reuse & team |
| 2 | Hosting preference — which cloud (AWS / Azure / GCP) or on-prem? | Architecture & deployment |
| 3 | How is BeyondSure portal & lead-sheet data accessed — API, DB, or export? | Ingestion design & automation level |
| 4 | How are insurer MIS files received, and how standardised are they? | Reconciliation import mappings |
| 5 | Can we lock standard upload templates for offline data & referral grids? | Biggest lever on data quality |
| 6 | Authentication — internal accounts or Google Workspace / other SSO? | Auth module & user onboarding |
| 7 | How much historical data must be migrated, and from where? | Migration approach |
| 8 | Confirm the motor OD / TP calculation matrix with finance — is it fully captured? | Calculation correctness |
| 9 | Data retention, PII handling & backup policy requirements? | Security & compliance design |

---

*BeyondSure · Insurance4Life — Commission Automation Platform · Solution Proposal (approved, transcribed to Markdown for implementation).*
