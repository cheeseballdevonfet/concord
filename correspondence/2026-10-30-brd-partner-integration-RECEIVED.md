# BRD received - Insurance Partner System Integration & Commission Workflows

Source: PDF shared by Tanish in chat on 2026-10-30, from his Downloads
folder. Sender and document date are not stated. Google Docs PDF, 4 pages,
md5 f387b6672233e29e215abb32e3e72388. Copy kept at `client_data/BRD_Partner_Integration_2026-10-30.pdf`.
Logged the same session. Nothing was sent by the platform.

The wording below is the PDF's, extracted by program; only the line breaks
are ours. Assessed in `docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md`.

## The document

Business Requirements Document (BRD): Insurance Partner System Integration & Commission Workflows

1. Executive Overview & Integration Objectives This document specifies the technical and functional requirements for integrating the insurance partner system, upgrading policy booking APIs, automating multi-level commission payouts, and standardizing product catalogs. The primary objective is to enable seamless customer-to-Relationship Manager (RM) tagging during policy bookings, support dynamic hierarchy-based commission distributions up to 20+ levels, and deliver enhanced Management Information System (MIS) tracking. The scope encompasses database schema updates, API enhancements, frontend commission setup controls, priority fallback logic, automated commission distribution algorithms, and dedicated API provisioning for partner systems.

2. Employee Hierarchy & Customer Mapping Requirements To establish accurate attribution across policy sales, the system must maintain a structured employee hierarchy and link customers directly to designated Relationship Managers (RMs).

2.1 Database Schema & Employee Master Updates 
- Record Identification : Existing and newly created employee records in the database must store an Employee Reference ID, Employee Code, Employee Name, and Mobile Number. 
- Employee Creation Workflow : When creating new employee profiles, capturing the Employee Reference ID or Mobile Number is mandatory to ensure automated tagging without manual intervention. 
- Tagging Strategy : Utilizing the employee mobile number as a primary tag avoids custom code alterations and prevents additional development overhead associated with non-standard reference lookups.

2.2 Customer-to-RM Hierarchy Mapping 
- Hierarchy View ("My Teams") : The system must support single-person reporting lines where each employee reports to a single manager up the chain (Level 1, Level 2, up to Level 20+). 
- Multi-Level Payout Attribution : Policy sales generated at lower hierarchy levels flow upward sequentially through direct reporting lines to calculate commission eligibility at each level.

3. Policy Booking API Specification When a customer navigates the partner platform (e.g., Excellence / Tanish Insurance portal) and initiates an insurance booking, the system must capture and pass RM details in real time.  3.1 API Parameter Additions The policy booking API payload must be updated to include explicit RM contact details alongside standard customer parameters: 

Parameter Name,Data Type,Required/Optional,Description
customer_name,String,Mandatory,Full name of the purchasing customer
customer_email,String,Mandatory,Email address of the purchasing customer
customer_mobile,String,Mandatory,Mobile contact of the purchasing customer
rm_mobile_number,String,Mandatory,Mobile contact number of the mapped Relationship Manager

3.2 Automated Tagging & Validation 
- Database Match : Upon receiving rm_mobile_number in the API request, the core system validates the number against the internal Employee Master database. 
- Policy Binding : Upon successful validation, the policy booking is tagged directly to the identified RM and placed within their organizational hierarchy line.

4. Product Catalog Alignment & Dropdown Standards To maintain consistency across core systems and partner consoles, insurance company and product definitions must be strictly aligned to prevent naming discrepancies during data consolidation.

4.1 Master Product List Provisioning 
- Standardized Master Data : Core APIs will expose the complete, authoritative list of Insurance Companies and associated Products (e.g., Digit Insurance with its 4 distinct products, Care Insurance with Care Supreme, Care Senior, etc.). 
- Dropdown Rendering : Partner interfaces must render Insurance Companies and Products directly from these API endpoints. 
- Exact String Matching : System configurations between Concord and partner platforms must enforce identical product names and spellings (e.g., strictly matching "Care Supreme") to eliminate duplicate product entries or mapping errors in downstream reporting.

5. Dynamic Commission Configuration Module Partners require a flexible configuration interface to define multi-tier commission payout structures per insurance product or insurance company.

5.1 Dynamic Level Generation 
- Configurable Levels : The setup page must allow partners to select an Insurance Segment, Insurance Company, and Specific Product, then specify the required number of hierarchy levels (e.g., 10, 20, or up to 50 levels). 
- Automated Grid Expansion : Specifying the level count dynamically generates the corresponding payout input fields in the user interface. 

5.2 Auto-Distribution & Drag-Fill Functionality 
- Base Percentage Allocation : Administrators can enter a total or step-down commission percentage (e.g., 30% total pool, or 2% per level) to auto-populate payouts across all hierarchy levels. 
- One-Click Drag / Fill : The interface must support auto-filling or dragging values down the hierarchy grid, minimizing manual entry while retaining manual override capabilities per level.

5.3 Product Cloning & Bulk Configuration 
- Rule Cloning : A "Product Cloning" feature must allow administrators to copy an established commission structure from one product (e.g., Care Supreme) and apply it directly to other products (e.g., Care Senior). 
- Company-Level Default Setup : If commission rates are identical across all products of a given provider, administrators can configure a single commission rule at the Insurance Company level rather than making repetitive individual product entries.

6. Commission Priority Rules, Validation & Payout Capping To prevent financial loss and enforce contractual payout thresholds, the system applies strict evaluation priority and margin validation rules.

6.1 Evaluation Priority Hierarchy When calculating commissions for a booked policy, the system evaluates payout rules in the following order:

1. Product-Level Rule : Check if an explicit commission configuration exists for the specific Product (e.g., Care Supreme).

2. Company-Level Rule : If no product-level rule is defined, fall back to the generic Insurance Company-level commission rule.

6.2 Payout Cap Validation & Alerts 
- Entitlement Visibility : The setup interface displays the base commission rate allocated to the partner from Concord (e.g., 30% total margin). 
- Validation Alert : If the partner configures hierarchy payouts whose sum exceeds the allocated slab rate (e.g., total sub-distributions > 30%), the system must trigger a real-time alert stating that the distribution is non-acceptable. 
- Margin Loss Flagging : If overridden, the system flags that any excess payout beyond the entitlement slab will be deducted directly from the partner's net margin/pocket.

7. MIS Reporting & Analytics Enhancements Management Information System (MIS) reports must incorporate complete attribution details for transparent policy tracking and commission auditing. 

7.1 Enhanced MIS Data Fields Transaction and policy booking reports must include dedicated columns for Relationship Manager identification: 
- RM Name : Full name of the mapped Relationship Manager. 
- RM Mobile Number : Mobile contact of the mapped RM. 
- RM Employee Code : Internal employee identification code of the mapped RM.

8. External API Suite Deliverables The partner system integration requires four core API endpoints to support end-to-end data synchronization between systems:

1. Employee List API : Returns employee master records, organizational hierarchy structures, and mapping details.

2. Product Catalog API : Exposes available Insurance Companies, Product Segments, and official Product names.

3. Leads API : Provides tracking and status data for completed services, policy leads, and customer service requests.

4. Partner / PSP API : Delivers Point of Sales Person (PSP) details and partner profile metadata into the partner panel.

9. Implementation Dependencies, UX & Commercial Considerations Successful rollout relies on key technical prerequisites, user interface guidelines, and commercial alignment prior to code deployment.

9.1 Key Prerequisites & SSO Integration 
- SSO Contact Transmission : Partner system must transmit RM contact parameters via Single Sign-On (SSO) and API payloads. 
- Technical Coordination : Direct technical coordination with partner engineering leads (e.g., Shah and the Excellence tech team) is required to validate payload formats and interface readiness. 9.2 UI/UX Design Approach 
- Simplified Operations : The user interface should emphasize usability, focusing on dynamic inputs, auto-distribution, and rule cloning to streamline administration. 
- Differentiated Design : While maintaining intuitive usability, the visual design and layout must align with Concord brand standards rather than directly replicating third-party interfaces.

9.3 Commercial Alignment 
- Costing Review : Development estimates, implementation scope, and potential additional development fees must be formally discussed and finalized between leadership teams prior to commencing implementation.
