"""M10 audit-log READ service (spec UI_STRUCTURE screen 13).

A pure read over the append-only `models.AuditLog` table: the filtering, the
role gate, the facet aggregation and the page-size limits live here as the
SINGLE SOURCE the HTTP view marshals - the view never redeclares them (mirrors
how recon.can_release / RELEASE_ROLES single-sources the reconciliation-release
gate). NOTHING here writes, computes money, or imports engine.py:

  (a) BLESSED CALC - untouched: no figure is computed or recomputed; before/
      after snapshots are read back verbatim (money stays the recorded exact-
      decimal string, never reformatted as a live figure).
  (b) EXTERNAL SENDS - none: this is an internal read.
  (c) REAL DATA - the view reads whatever AuditLog holds; the seed writes only
      synthetic rows.

SCOPE (verified first-hand, DR-2 s37 - the reviewer's go-live event list):
AuditLog is written at EVERY production mutation site, so this read surfaces:
  - Data Ingestion: ingestion_batch_staged / ingestion_batch_consolidated /
    ingestion_batch_revalidated (master-onboarding re-check of staged rows)
  - Referral Grid Changes: rate_grid_uploaded (M2) + the D2 loader's
    RATE_DIMENSION_CREATED / RATE_DIMENSION_VOCAB_CHANGED /
    RATE_DIMENSION_SOURCE_CHANGED (s62 - a dimension's derivation source
    is resolve-path config) / RATE_DIMENSION_KIND_CHANGED (s64 - HOW a
    dimension derives: raw field vs membership vs band vs scope) /
    MEMBERSHIP_TABLE_CREATED /
    MEMBERSHIP_ENTRY_CREATED / BAND_SCHEME_CREATED /
    RATE_GRID_VERSION_DRAFTED / RATE_GRID_CELL_LOADED /
    RATE_GRID_VERSION_ARCHIVED / RATE_GRID_VERSION_ACTIVATED (activation
    EXISTS since s62 - grid_loader.activate_version, archive-then-activate,
    both audited; the s62-era 'does not exist yet' claim was stale, fixed
    s64) / BAND_SCHEME_SUPERSEDED (LIFE-PPT-1, s107 - the one BandScheme
    is_archived writer, before/after intervals on the row) + the month load
    surface (OPERABILITY-1 slice C, s107 follow-on 22, grid_month_load -
    the tuple GRID_LOAD_AUDIT_ACTIONS is the single source): GRID_LOAD_STAGED
    (upload + lint, nothing written to grid tables; bytes kept only for a
    LINTED batch) / GRID_LOAD_DRAFTED (the loader's persist_draft per free
    key, one transaction) / GRID_LOAD_ACTIVATED (the loader's
    activate_version; include_motor recorded; activated_outside_batch when
    the CLI got there first) / GRID_LOAD_ABANDONED (own DRAFTs archived,
    own month tables and schemes archived, entries left in a shared table
    named) / MEMBERSHIP_TABLE_ARCHIVED (a table an abandoned draft created)
  - Recoveries (GAP-S5a R1 / D-61, s107 follow-on 35; the tuple
    recoveries.RECOVERY_AUDIT_ACTIONS is the single source):
    CANCELLATION_RECORDED (the fact + what it did to the record -
    held out of payout, or a Recovery opened on the paid figures) /
    RECOVERY_SETTLED_DIRECT (D-35: recovered outside a payout,
    Finance's reference) / RECOVERY_WRITTEN_OFF (Finance's reason) /
    RECOVERY_APPLIED (R2: netted into a generated payout batch by
    invoices.generate_batch - the batch, the figures, the cycles carried) /
    RECOVERY_UNAPPLIED (R2: re-opened because that batch was re-generated)
  - Volume slabs (VOLUME-GRIDS-1 / D-98, s116; volume_slabs.append_config
    is the only writer): volume_config_created (one dated setting -
    the key, the value, the month it starts from, the note)
  - Partner adjustments (ADJ-1 / D-39, s109 follow-on 4; core.adjustments
    is the only writer, every row a before/after snapshot of the entry):
    adjustment_created / adjustment_updated (a DRAFT edit re-derives the
    figures) / adjustment_submitted (the raiser's Operations-check
    signature) / adjustment_decided (APPROVE or REJECT at a chain step; the
    last APPROVE releases) / adjustment_archived (Admin; DRAFT or REJECTED)
    + the build-note-4 pair (s109 follow-on 7): adjustment_applied (a
    RELEASED entry printed on a generated payout batch as its own advice
    line and footed WITH the policy rows into its four totals - the batch,
    the month, the line text, its gross / GST / TDS / net) /
    adjustment_unapplied (unlinked because that batch was re-generated; it
    re-selects)
  - Configuration Changes: calc_config_created/changed/deleted (screen +
    admin back door) + recon_config_created + document_config_created +
    MOTOR_BASIS_RULE_LOADED +
    MEMBERSHIP_ALIAS_ADDED (s64 - a canonical name mapped IN THE PLATFORM
    onto an existing grid row token, via grid_membership.add_alias;
    DISTINCT from the loader's MEMBERSHIP_ENTRY_CREATED so book-loaded and
    human-mapped provenance stay tellable apart) +
    mis_mapping_created/changed + partner_alias_added/removed +
    PARTNER_SLAB_ASSIGNED/SEEDED + the master-onboarding writes:
    insurer_created / insurer_alias_added (insurers service) +
    partner_created (partners.create_partner - the three money fields
    mandatory, never defaulted) + partner_commercials_updated
    (partners.update_partner_commercials, s88 slice 4 - the audited
    CORRECTION route for an existing partner's partner_type /
    gst_registered / tds_basis / state_code / gstin; before -> after on the
    row IS the version history, and it exists because the bare-admin route
    it replaces wrote nothing) + partner_payable_changed
    (partners.set_payable, s91 - THE PAYABILITY SWITCH, recorded in BOTH
    directions: switching a partner off and switching it back on are the
    same audited act, which is what makes the decision reversible rather
    than merely undoable. inhouse_entities guards CREATES; this is the only
    trail for a master row that already exists)
  - Reconciliation Activities: recon_run_reconciled / recon_hold_released
  - Manual Overrides: approval_edit (reason MANDATORY + recorded, DR-2)
  - Approval & Release: approval_enqueue/approve/reject/send_back +
    payout_batch_generated / payout_batch_staged / payout_batch_withdrawn
    (s88 slice 5 - a STAGED batch taken back to GENERATED so it can be
    corrected; a status act, no total moves, refused once a settlement is
    recorded)
  - Payout holds (E7, s66): payout_hold_created - one row per 50/50
    renewal-hold derived at batch generation (payout_holds.apply_holds:
    held gross + pct + the paid-half figures; the release action and its
    payout_hold_released land with the release sprint, once Rashi's
    trigger parameters arrive in writing - no false surface before then)
  - User administration: user_activated / user_deactivated / user_role_changed
    + user_bootstrapped (HOSTED-REAL s67 - env-driven account provisioning on
    the hosted boot path, actor NULL = system act; the audit row records
    identity/role/is_active and THAT a password was set, never the password)
  - Vendor / partner sync (DR-3): vendor_batch_staged /
    vendor_batch_committed / vendor_partner_created / vendor_code_assigned /
    vendor_state_assigned (place-of-supply fill, s49) /
    vendor_gstin_assigned (additive GSTIN fill, s63) /
    vendor_pan_assigned / vendor_address_assigned (additive document fills,
    PARTNER-DOCS-SYNC-1)
    (+ partner_alias_added via the partners service at commit)
  - Payment ledger (E5): ledger_payment_recorded / ledger_tds_recorded /
    ledger_gst_recorded (a recorded payment / TDS-deposit / GST-deposit fact;
    the ledger executes no payment - seam (b) uncrossed) / ledger_payment_added
    (LEDGER-UX-1: a further transfer ADDED to a part payment's total) /
    ledger_payment_reset (the audited way out of a wrong payment record, with
    its reason; the BEFORE values keep what was recorded)
  - Document store (E2): document_stored (a partner payout advice / MIS frozen
    as durable bytes at generate time, carrying a sha256 - a K-2 internal
    artifact, never dispatched - seam (b) uncrossed)
  - Batch retirement (W-6, s71): ingestion_batch_retired - one row per
    retire_ingestion_batch --apply, carrying the FULL before-snapshot of a
    batch that no longer exists (filename, cycle, template, staged-row count
    and every policy number deleted). The rows themselves are gone, so this
    audit row IS the only remaining record that they were ever here - which
    is exactly why the command refuses to run when any of them carries a
    commission record, an approval, a released-hold trigger or an insurer-MIS
    match.
  - Fixture retirement (HOSTED-REAL s67): dev_fixtures_retired - one row per
    retire_dev_fixtures --apply (actor NULL = system act), carrying the full
    deleted/archived count map; the synthetic D2 versions it archives also
    write RATE_GRID_VERSION_ARCHIVED per version (grid provenance reads
    uniformly whether a version was superseded by activation or retired)
  - Referral Calculation Execution (s64, the DR-2 requirement MET):
    calc_run_executed - one row per cycle run over calc_runs.run_cycle,
    carrying who ran it, the before/after status counts, what was computed
    and what was SKIPPED by reason (approved / rejected / mid-approval /
    already batched / verified-reconciled are never recomputed). Entity is
    the cycle itself ('CommissionCycle' / 'YYYY-MM'), not a record - the run
    is the event.
  - Upload layout (s71 LAUNCH-BLOCKERS): source_template_created /
    source_template_map_updated - written by BOTH the ensure_source_template
    command AND (OPERABILITY-1 slice D, s107 follow-on 24) the reviewed
    screen route, so a template's history reads as one story whoever
    changed it; the screen's own staging acts are
    source_template_proposed (a proposal + its diff and lint, writing
    NOTHING to the template) and source_template_proposal_discarded. The
    tuple template_edits.TEMPLATE_AUDIT_ACTIONS is the single source. The
    command putting a
    TRACKED inbound column layout into this database, or additively merging
    it. The map decides WHICH COLUMN every policy field is read from, so a
    changed key is a money-steering config change: the update row carries the
    before/after per key AND per setting (sheet / header row / source /
    active), and the command refuses a change at all without --update-map.
The filters/facets below are DYNAMIC (tallied over whatever the table holds),
so a new action code surfaces here without a code change.

VIEW GATE (session 18, user-confirmed): the full cross-entity audit trail is a
compliance surface - ADMIN + FINANCE may view it; Operations / Viewer are a LOUD
403 (deny-by-default, before any row is read). This is the parallel of the
Finance/Admin recon-release gate: the server is the enforcement point, the UI
gate (nav visibility + route guard, keyed on useAuth().role) only mirrors it.
"""
from datetime import datetime

from django.db.models import Count

from core import models

# The roles permitted to view the audit log (single source; the view imports
# this, and the frontend nav/route gate mirrors it - keep the two in step).
VIEW_ROLES = (models.Role.ADMIN, models.Role.FINANCE)

# Pagination: the append-only log grows UNBOUNDED, so the endpoint always pages
# (never fetch-all). Default 50; a caller may request a different page_size, but
# it is clamped to [1, MAX_PAGE_SIZE] so no request can pull the whole table.
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

# Sentinel actor value: filter the system-initiated (NULL actor) rows.
SYSTEM_ACTOR = 'system'


def can_view(user):
    """True if `user` may view the audit log (Admin / Finance). An
    unauthenticated user can never view it."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in VIEW_ROLES)


def _parse_date(value):
    """A 'YYYY-MM-DD' date bound. Raises ValueError on anything else so the view
    can surface a LOUD 400 (a silently-ignored bad filter would mislead a
    reviewer about the scope they are looking at)."""
    return datetime.strptime(str(value).strip(), '%Y-%m-%d').date()


def apply_filters(qs, params):
    """AND-combine the optional filters onto `qs` (a base AuditLog queryset).

    Filters: action (exact), entity_type (exact), entity_id (exact),
    actor (username; the sentinel 'system' -> NULL actor), since / until
    (inclusive date bounds on the timestamp's local date). A malformed date
    raises ValueError (the view maps it to a 400)."""
    action = (params.get('action') or '').strip()
    if action:
        qs = qs.filter(action=action)

    entity_type = (params.get('entity_type') or '').strip()
    if entity_type:
        qs = qs.filter(entity_type=entity_type)

    entity_id = (params.get('entity_id') or '').strip()
    if entity_id:
        qs = qs.filter(entity_id=entity_id)

    actor = (params.get('actor') or '').strip()
    if actor:
        if actor == SYSTEM_ACTOR:
            qs = qs.filter(actor__isnull=True)
        else:
            qs = qs.filter(actor__username=actor)

    since = (params.get('since') or '').strip()
    if since:
        qs = qs.filter(timestamp__date__gte=_parse_date(since))

    until = (params.get('until') or '').strip()
    if until:
        qs = qs.filter(timestamp__date__lte=_parse_date(until))

    return qs


def facets():
    """Distinct values (with counts) the UI's filter controls offer, computed
    over the WHOLE table (not the filtered scope) so the dropdowns stay stable
    as filters narrow the rows - the same "counts over full scope" convention
    the payout / recon segmented filters use. `system_count` is the number of
    NULL-actor (system) rows, so the UI can offer a 'system' actor option only
    when such rows exist."""
    qs = models.AuditLog.objects.all()

    def tally(field):
        return [{'value': row[field], 'count': row['n']}
                for row in (qs.values(field).order_by(field)
                            .annotate(n=Count('id')))
                if row[field] is not None]

    return {
        'actions': tally('action'),
        'entity_types': tally('entity_type'),
        'actors': tally('actor__username'),
        'system_count': qs.filter(actor__isnull=True).count(),
    }
