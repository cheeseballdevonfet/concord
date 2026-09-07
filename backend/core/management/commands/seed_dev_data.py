"""seed_dev_data - SYNTHETIC local-dev fixtures so the S6 UI renders real
content end-to-end (users to log in as, calc config for the tier/GST panels,
a spread of RateGrid cells for the Rate Grids screen, and a full Master Payout
cycle: policies calculated by the BLESSED engine, routed through the approval
chain, and reconciled against a synthetic insurer MIS).

DEV ONLY. Seeds NO real commission figures and NO production data (seam (c)
untouched): every partner, policy and MIS figure here is illustrative fixture
data. The Master Payout scenario runs the REAL services - engine.record_commission
(seam (a): read/compute only, engine.py NOT modified), approvals.decide, and
recon.reconcile_run - so the figures on screen are genuinely computed +
reconciled, never hand-typed. The U-8 notification feed is populated the same
way (the real emit sites fire); every row is STAGED and nothing is dispatched
anywhere (seam (b)).

Idempotent: users / config / grids get_or_create by natural key and reset demo
passwords; the Master Payout scenario is create-once (guarded by its batch
marker) so a re-run neither duplicates it nor re-appends to the append-only
audit log.

HOSTED-REAL (s67): because the demo-user reset silently reverts any REAL
password/role on the same usernames, this command REFUSES to run when the
database shows real-data markers (a partner carrying a 15-char GSTIN, or a
grid version with 'BLESS load' provenance) unless --force-synthetic is
passed. It also no longer runs on the hosted boot path (render.yaml) and no
longer prints a working login to the deploy log.

The percentages (GST 18 / TDS 2,1 / tier 70,85) are the documented PROPOSAL /
DESIGN_GUIDE values, not a new finance blessing - they mirror the engine's own
test fixture (core.tests_engine.seed_full_config).

Run: .venv\\Scripts\\python backend\\manage.py seed_dev_data
"""
import io
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.functions import Length

from core import (approvals, db_target, document_config, documents,
                  engine, ingestion,
                  invoices, ledger, models, normalize, notifications,
                  partner_slabs, recon)

# Demo users: one per role, plus the DR-5 second approvers (two humans per
# consecutive stage). Passwords are dev-only; created via create_user so
# the shell's role gate + avatar have real identities to render.
DEMO_USERS = [
    ('finance', 'Finance123!', models.Role.FINANCE, 'Priya', 'Nair'),
    ('ops', 'Operations123!', models.Role.OPERATIONS, 'Pooja', 'Rao'),
    ('admin', 'Administrator123!', models.Role.ADMIN, 'Aarav', 'Mehta'),
    ('viewer', 'Viewer123!', models.Role.VIEWER, 'Vikram', 'Iyer'),
    # DR-5 [D-3]: consecutive approval stages need DISTINCT humans, so the
    # seeded chain walk needs a second Operations + Finance person. Named for
    # the BRD chain (Pooja -> Rashi -> Deepak -> Finance release by Priya).
    ('rashi', 'Review123!', models.Role.OPERATIONS, 'Rashi', 'Kapoor'),
    ('deepak', 'Approve123!', models.Role.FINANCE, 'Deepak', 'Shah'),
]

# Active calc config (percent units), effective from the start of 2026.
CONFIG_ROWS = [
    (models.ConfigKey.GST_PCT, '', '18'),
    (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
    (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1'),
    # No TIER_PCT: the partner tier is baked into the per-partner-type grid rate
    # (candidate re-bless); the engine no longer resolves a separate tier %.
]
CONFIG_MONTH = date(2026, 1, 1)

# E7 (s66): the 50/50 renewal-hold % - effective JULY (the Q4 answer 'from
# July', Pooja 2026-08-05), NOT CONFIG_MONTH. Synthetic seed only; the REAL
# DB append is a gated act (docs/SPRINT_E7_5050_PLAN.md section 4).
RENEWAL_HOLD_ROW = (models.ConfigKey.RENEWAL_HOLD_PCT, '', '50')
RENEWAL_HOLD_MONTH = date(2026, 7, 1)

JUL = date(2026, 7, 1)
APR = date(2026, 4, 1)
AUG = date(2026, 8, 1)

# Canonical insurer names as seeded by seed_reference_data (the UI shows what
# the backend stores - canonical, not the design's short mock labels).
ICICI = 'ICICI Lombard General Insurance Company Limited'
HDFC = 'HDFC ERGO General Insurance Company Limited'
CARE = 'Care Health Insurance Ltd'
TATA = 'Tata AIG General Insurance Company Limited'
DIGIT = 'Go Digit General Insurance Limited'

T1 = models.PartnerType.TYPE_1
T2 = models.PartnerType.TYPE_2

# ---------------------------------------------------------------------------
# D2 dimensional grid seed (BLESS step 6(ii)): the ENGINE resolves rates via
# the D2 grid only, so the demo scenario needs equivalent ACTIVE synthetic
# versions or every policy regresses to HOLD. Cells mirror the legacy
# GRID_CELLS the scenario actually exercises (same rates -> identical demo
# figures); the legacy rows below still feed the Rate Grids SCREEN (M2).
# GUARD: a (product, slab, month) key with an EXISTING ACTIVE version is
# SKIPPED - synthetic data must never supersede a real loaded grid (the
# KEY-COLLISION rule: real grids occupy the same July-2026 keys).
# ---------------------------------------------------------------------------
D2_SEED_MARKER = 'seed_dev_data synthetic D2'

# (product, slab_code, [({segment, insurer}, rate), ...])
D2_GRID_CELLS = [
    ('HEALTH', 'TYPE_1', [
        ({'segment': 'Individual', 'insurer': HDFC}, '15'),
    ]),
    ('HEALTH', 'TYPE_2', [
        ({'segment': 'Family floater', 'insurer': CARE}, '17'),
    ]),
    ('LIFE', 'TYPE_1', [
        ({'segment': 'Term', 'insurer': ICICI}, '26'),
        ({'segment': 'Endowment', 'insurer': HDFC}, '22'),
    ]),
    ('SME', 'TYPE_1', [
        ({'segment': 'Package', 'insurer': DIGIT}, '9'),
        ({'segment': 'Liability', 'insurer': TATA}, '11'),
    ]),
    ('TRAVEL', 'TYPE_1', [
        ({'segment': 'Annual multi-trip', 'insurer': TATA}, '22'),
        ({'segment': 'Single-trip', 'insurer': DIGIT}, '20'),
    ]),
]

# (product, segment, insurer, partner_type, band, rate, month, archived)
GRID_CELLS = [
    # Motor 2026-07 (active) - two partner tiers, a banded row.
    ('MOTOR', 'Comprehensive', ICICI, T1, '', '12', JUL, False),
    ('MOTOR', 'Comprehensive', ICICI, T2, '', '12', JUL, False),
    ('MOTOR', 'Comprehensive', HDFC, T1, '', '11.5', JUL, False),
    ('MOTOR', 'Bundle', ICICI, T1, '', '12', JUL, False),
    ('MOTOR', 'Package', HDFC, T1, 'OD >= 50k', '13', JUL, False),
    # Motor 2026-04 (expired / archived) - gives version history.
    ('MOTOR', 'Comprehensive', ICICI, T1, '', '11.5', APR, True),
    ('MOTOR', 'Comprehensive', HDFC, T1, '', '11', APR, True),
    # Health 2026-07 (active).
    ('HEALTH', 'Family floater', CARE, T1, 'SI <= 5L', '17.5', JUL, False),
    ('HEALTH', 'Family floater', CARE, T1, 'SI > 5L', '16', JUL, False),
    ('HEALTH', 'Individual', HDFC, T1, '', '15', JUL, False),
    ('HEALTH', 'Family floater', CARE, T2, '', '17', JUL, False),
    # Health 2026-08 (scheduled - future effective month, not yet in force).
    ('HEALTH', 'Family floater', CARE, T1, 'SI <= 5L', '18', AUG, False),
    ('HEALTH', 'Individual', HDFC, T1, '', '15.5', AUG, False),
    # Life 2026-07 (active).
    ('LIFE', 'Term', ICICI, T1, '', '26', JUL, False),
    ('LIFE', 'Endowment', HDFC, T1, '', '22', JUL, False),
    # SME 2026-07 (active).
    ('SME', 'Package', DIGIT, T1, '', '9', JUL, False),
    ('SME', 'Liability', TATA, T1, 'SI >= 5L', '11', JUL, False),
    # Travel 2026-07 (active).
    ('TRAVEL', 'Annual multi-trip', TATA, T1, '', '22', JUL, False),
    ('TRAVEL', 'Single-trip', DIGIT, T1, '', '20', JUL, False),
]


# ---------------------------------------------------------------------------
# Master Payout scenario (spec screen 5) - SYNTHETIC partners + policies for the
# JUL 2026 cycle, calculated by the blessed engine, advanced through approvals,
# and reconciled against a synthetic insurer MIS. Every combo below is chosen to
# resolve UNIQUELY against the active JUL grid cells above (so it CALCULATES),
# except the deliberate HOLD rows (motor is out of scope; the last has no
# matching grid row). Nothing here is real client data (seam (c)).
# ---------------------------------------------------------------------------

# Batch marker that makes the scenario create-once (idempotency guard).
SCENARIO_MARKER = 'seed_dev_data synthetic Master Payout scenario'

# The INGEST_FAILED demo batch's filename (single source - retire_dev_fixtures
# discriminates the seed's own bad-upload batch from a REAL client upload that
# picked the '(demo)' template by exactly this name; the 2026-07-30 incident
# proved such real uploads exist).
DEMO_BAD_UPLOAD_FILENAME = 'corrupt_closure.xlsx'

ORG = models.TdsBasis.ORGANISATION
IND = models.TdsBasis.INDIVIDUAL

# (name, partner_type, gst_registered, tds_basis, state_code)
# state_code drives the payout advice's place-of-supply presentation. The mix is
# deliberate so all THREE dispositions are visible on the demo data: intra-state
# (== SEED_HOME_STATE), inter-state, and '' = NOT ON RECORD (split withheld).
SCENARIO_PARTNERS = [
    ('Sundar Associates', T1, False, IND, '27'),    # intra-state
    ('Patel and Co', T1, True, ORG, '27'),          # intra-state, GST-reg
    # GST-registered with NO state: the LOUD 'split withheld' case - the
    # state EVERY real partner sits in until the partner-state list lands.
    ('GreenLeaf Advisors', T1, True, ORG, ''),
    ('Anand Insure', T2, True, ORG, '29'),          # inter-state -> IGST
    ('Meridian Risk Advisors', T2, True, ORG, '07'),  # inter-state -> IGST
    ('GreenCabs Mobility', T1, False, IND, ''),     # state NOT on record
    # E7 (s66): renewal-ONLY health business - the 50/50 hold demo partner.
    ('Nirvaan Health Services', T1, True, ORG, '27'),
]

# The company's own state for the SYNTHETIC demo only. This is a FIXTURE VALUE,
# NOT the confirmed BeyondSure registration state - finance has not supplied one
# (owed with the partner-state list, 2026-07-22). The audited config row carries
# the same warning in its note so nobody reads the demo as a confirmation.
SEED_HOME_STATE = '27'
SEED_HOME_STATE_NOTE = ('DEV FIXTURE - synthetic demo value, NOT the confirmed '
                        'BeyondSure registration state.')

# (policy_no, partner, product, segment, insurer, net_premium, recon, advance)
#   recon  : how the synthetic insurer MIS treats it -
#            'match'   clean match (premium equal, incoming > outgoing),
#            'premium' premium variance -> MISMATCH,
#            'loss'    incoming <= outgoing -> MISMATCH,
#            'missing' no MIS row -> NOT_FOUND (payout hold),
#            'none'    calc HOLD (motor / no rate) - never reconciled.
#   advance: how many APPROVE steps to apply after enqueue (0 = enqueue only);
#            a HOLD row (advance None) never enters the chain.
SCENARIO_POLICIES = [
    ('HLT-77410', 'Anand Insure', 'HEALTH', 'Family floater', CARE,
     '142000', 'match', 3),
    ('HLT-51200', 'Sundar Associates', 'HEALTH', 'Individual', HDFC,
     '96000', 'match', 4),
    ('LIF-30980', 'Patel and Co', 'LIFE', 'Term', ICICI,
     '520000', 'match', 1),
    ('SME-14002', 'GreenLeaf Advisors', 'SME', 'Package', DIGIT,
     '610000', 'match', 0),
    ('TRV-99210', 'Sundar Associates', 'TRAVEL', 'Single-trip', DIGIT,
     '38000', 'match', 3),
    ('LIF-22087', 'Patel and Co', 'LIFE', 'Endowment', HDFC,
     '240000', 'premium', 1),
    ('SME-31145', 'GreenLeaf Advisors', 'SME', 'Liability', TATA,
     '310000', 'loss', 2),
    ('HLT-63012', 'Meridian Risk Advisors', 'HEALTH', 'Family floater', CARE,
     '118000', 'missing', 0),
    ('MOT-88132', 'GreenCabs Mobility', 'MOTOR', 'Comprehensive', ICICI,
     '289000', 'none', None),
    ('MOT-88213', 'GreenCabs Mobility', 'MOTOR', 'Package', HDFC,
     '184000', 'none', None),
    ('HLT-40881', 'Sundar Associates', 'HEALTH', 'Individual', CARE,
     '72000', 'none', None),
]

# E7 (s66): the renewal-only-health partner's policies - plan_type 'Renewal'
# (created in a second loop; the main loop seeds 'Fresh'). No fresh health
# policy exists for this partner, so the Q1 composition test fires and the
# demo shows the 50/50 hold end-to-end (batch totals, documents, chips).
RENEWAL_SCENARIO_POLICIES = [
    ('HLT-90310', 'Nirvaan Health Services', 'HEALTH', 'Individual', HDFC,
     '110000', 'match', 4),
    ('HLT-90422', 'Nirvaan Health Services', 'HEALTH', 'Individual', HDFC,
     '64000', 'match', 0),
]

# ---------------------------------------------------------------------------
# E5 accounting-ledger spread: which recorded facts to attach to each partner's
# generated payout batch, so the /ledger screen + its mockup have real-looking
# data across every state (paid / partial / pending x TDS deposited/pending x
# GST deposited/awaiting/na). A partner with no payable policy this cycle
# (GreenCabs - motor holds only) is skipped: generate_batch refuses it LOUDLY
# and we never fabricate a batch. All SYNTHETIC (seam (c)); the references are
# illustrative strings a human would have typed - the platform generates none.
# ---------------------------------------------------------------------------
LEDGER_SEED_PLAN = {
    # Closed loop, GST-registered: paid in full, TDS + GST deposited.
    'Anand Insure': dict(pay='PAID', ref='UTR-AX-20260731-7714',
                         tds='CIN-TDS-2026Q1-0007714', gst='2026-07'),
    # Closed loop, non-GST: paid in full, TDS deposited (GST is NA).
    'Sundar Associates': dict(pay='PAID', ref='UTR-SD-20260731-5120',
                              tds='CIN-TDS-2026Q1-0005120'),
    # Mid-flight, GST-registered: a part payment; TDS + GST still pending.
    'Patel and Co': dict(pay='PARTIAL', ref='UTR-PT-20260731-3098'),
    # Unpaid but TDS deposited (a GST partner still awaiting its own deposit).
    'GreenLeaf Advisors': dict(tds='CIN-TDS-2026Q1-0003114'),
    # Fully pending: a generated batch with no recorded facts yet.
    'Meridian Risk Advisors': dict(),
    # E7: the renewal-only-health partner - its generated batch derives the
    # 50/50 holds (chips + documents visible on the demo); no facts yet.
    'Nirvaan Health Services': dict(),
}

# ---------------------------------------------------------------------------
# Partner master enrichment (U-5): SYNTHETIC stable codes + a few alias
# spellings + effective-dated slab assignments so the Partners screen renders
# real provenance (codes, aliases, resolved slabs AND the unresolved-slab
# reason path). All illustrative fixture data (seam (c) untouched). Idempotent.
# Meridian + GreenCabs are deliberately LEFT UNASSIGNED so their slab resolves
# to None with an explicit reason (NO SILENT WRONG PAYOUT - never a borrowed
# slab). partner_type is NOT touched (GAP-S1g is bless-sprint).
# ---------------------------------------------------------------------------
PARTNER_CODES = {
    'Sundar Associates': 'SUN01',
    'Patel and Co': 'PAT02',
    'GreenLeaf Advisors': 'GRL03',
    'Anand Insure': 'ANI04',
    'Meridian Risk Advisors': 'MRA05',
    'GreenCabs Mobility': 'GCM06',
    'Nirvaan Health Services': 'NHS07',
}
PARTNER_ALIASES = {
    'Sundar Associates': ['Sundar Assoc.', 'SUNDAR ASSOCIATES - Naman Pansari'],
    'Patel and Co': ['Patel & Co', 'Patel and Company'],
    'Anand Insure': ['Anand Insure Pvt Ltd'],
}
# name -> (slab code, effective month). GreenLeaf uses an older month so its
# history shows a from-April row. Meridian joined at the BLESS wiring (the
# D2 engine HOLDs a slab-less partner, and Meridian must stay CALCULATED
# for the recon NOT_FOUND demo); GreenCabs stays deliberately UNASSIGNED -
# it still demos the unresolved-slab reason path (its policies are motor,
# platform-held regardless).
PARTNER_SLAB_ASSIGN = {
    'Sundar Associates': ('TYPE_1', JUL),
    'Patel and Co': ('TYPE_1', JUL),
    'GreenLeaf Advisors': ('TYPE_1', APR),
    'Anand Insure': ('TYPE_2', JUL),
    'Meridian Risk Advisors': ('TYPE_2', JUL),
    'Nirvaan Health Services': ('TYPE_1', JUL),
}


def real_data_markers():
    """Human-readable evidence that this database holds REAL data (seam (c)) -
    the seed must never run over it. Two independent belts: the s63 partner
    load carries full 15-char GSTINs (synthetic partners never do), and the
    s62 BLESS grid load stamps 'BLESS load' provenance on every real version.
    SINGLE SOURCE - the seed refusal and its tests both read this."""
    markers = []
    real_partners = (models.Partner.objects
                     .annotate(_gstin_len=Length('gstin'))
                     .filter(_gstin_len=15).count())
    if real_partners:
        markers.append('%d partner(s) carrying a 15-char GSTIN'
                       % real_partners)
    bless_versions = (models.RateGridVersion.objects
                      .filter(source_ref__startswith='BLESS load').count())
    if bless_versions:
        markers.append("%d grid version(s) with 'BLESS load' provenance"
                       % bless_versions)
    return markers


class Command(BaseCommand):
    help = ('Seed SYNTHETIC dev fixtures (users, calc config, rate grids). '
            'REFUSES on a database showing real-data markers unless '
            '--force-synthetic is passed.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--force-synthetic', action='store_true',
            help='Seed even though the database shows real-data markers. '
                 'ONLY for a disposable synthetic instance you are certain '
                 'about - the seed resets the demo usernames\' passwords '
                 'and roles unconditionally.')

    @transaction.atomic
    def handle(self, *args, **options):
        db_target.print_banner(self.stdout.write)   # PAY-8
        # HOSTED-REAL (s67) defense in depth: never seed over real data.
        # The demo-user reset would silently revert a real password/role,
        # and the fixtures would mix into real cycles (seam (c)).
        markers = real_data_markers()
        if markers and not options['force_synthetic']:
            raise CommandError(
                'REFUSED: this database shows real-data markers (%s). '
                'seed_dev_data writes synthetic demo fixtures and resets '
                'the demo usernames\' passwords/roles - running it over '
                'real data is a seam-(c) violation. Pass --force-synthetic '
                'ONLY if this is a disposable synthetic instance.'
                % '; '.join(markers))

        # Structural reference data (insurers + template) first.
        call_command('seed_reference_data')

        # REPAIR (2026-07-30): instances seeded before the is_active=False fix
        # below still carry an ACTIVE '(demo) ...' template sitting first in
        # the client-facing upload picker. The scenario seed is marker-guarded
        # and will not re-run, so retire it here - unconditional and
        # idempotent, so a live instance self-heals on its next boot.
        retired = (models.SourceTemplate.objects
                   .filter(name__startswith='(demo)', is_active=True)
                   .update(is_active=False))

        users = 0
        for username, password, role, first, last in DEMO_USERS:
            user, _ = models.User.objects.get_or_create(
                username=username,
                defaults=dict(role=role, first_name=first, last_name=last,
                              email='%s@concord.dev' % username))
            user.role = role
            user.first_name = first
            user.last_name = last
            user.set_password(password)
            user.save()
            users += 1

        cfg = 0
        for key, qual, val in CONFIG_ROWS:
            _, made = models.CalcConfig.objects.get_or_create(
                key=key, qualifier=qual, effective_month=CONFIG_MONTH,
                is_archived=False, defaults=dict(value=Decimal(val)))
            cfg += 1 if made else 0
        # E7: the July-effective 50/50 hold % (its own month - Q4).
        key, qual, val = RENEWAL_HOLD_ROW
        _, made = models.CalcConfig.objects.get_or_create(
            key=key, qualifier=qual, effective_month=RENEWAL_HOLD_MONTH,
            is_archived=False, defaults=dict(value=Decimal(val)))
        cfg += 1 if made else 0

        grids = 0
        for (product, segment, insurer, ptype, band, rate, month,
             archived) in GRID_CELLS:
            _, made = models.RateGrid.objects.get_or_create(
                product=product, segment=segment, insurer=insurer,
                partner_type=ptype, sum_insured_band=band,
                effective_month=month, is_archived=archived,
                defaults=dict(rate=Decimal(rate)))
            grids += 1 if made else 0

        d2_versions = self._seed_d2_grids()
        scenario = self._seed_payout_scenario()
        # The scenario seeds partner-master enrichment ITSELF before it
        # computes (the D2 engine needs the slab wired first); this call
        # covers the scenario-already-present re-run (idempotent guards).
        aliases, assigns = getattr(self, '_pm_counts', None) \
            or self._seed_partner_master()
        ledger_summary = self._seed_ledger()
        frozen = self._repair_frozen_documents()

        # HOSTED-REAL (s67): the summary carries COUNTS ONLY - a working
        # login printed here would land in the hosted deploy log.
        self.stdout.write(self.style.SUCCESS(
            'dev fixtures: %d demo users; %d new config rows (%d total); '
            '%d new grid cells (%d total); %d new D2 versions; %s; partner '
            'master: %d new aliases, '
            '%d new slab assignments; %s; %s; %d demo template(s) retired '
            'from the upload picker.'
            % (users, cfg, models.CalcConfig.objects.count(), grids,
               models.RateGrid.objects.count(), d2_versions, scenario,
               aliases, assigns, ledger_summary, frozen, retired)))

    # -- E2 frozen copies (AUD-D1-006 / AUD-D1-011) ----------------------
    def _repair_frozen_documents(self):
        """Re-render the frozen copies of any BUILT batch that has lost them.

        E2's promise is that a generated batch's download is the bytes
        rendered at generate time. A batch in a built status with no stored
        Document breaks that promise, and since s107 follow-on 48 the export
        endpoint REFUSES rather than silently serving a live re-derivation -
        so these rows now surface instead of hiding. They exist in dev
        databases seeded before E2 shipped; generate_batch has frozen both
        documents since.

        Only a GENERATED batch nobody has acted on is repaired, and
        `regenerate_block` is what decides that - the same single source the
        generate route uses. A staged / sent / paid batch is COUNTED and
        left alone: re-footing money that has left the building to recover a
        file is precisely the trade the export refusal declines.
        """
        built = models.PayoutBatch.objects.filter(
            status__in=invoices._DOCS_BUILT_STATUSES)
        fin = models.User.objects.filter(username='finance').first()
        repaired, stuck = 0, 0
        for batch in built:
            kinds = (models.DocumentKind.PARTNER_MIS,
                     models.DocumentKind.PAYOUT_ADVICE)
            if all(documents.latest_for_batch(batch, k) is not None
                   for k in kinds):
                continue
            if invoices.regenerate_block(batch) is not None:
                stuck += 1
                continue
            try:
                invoices.generate_batch(batch.month, batch.partner_id,
                                        actor=fin)
                repaired += 1
            except (ValueError, KeyError):
                stuck += 1
        if not repaired and not stuck:
            return 'frozen copies present on every built batch'
        note = '%d built batch(es) re-frozen' % repaired
        if stuck:
            note += ('; %d cannot be re-generated (acted on) and need the '
                     'stored document RESTORED' % stuck)
        return note

    # -- D2 dimensional grid (BLESS step 6(ii)) --------------------------
    def _seed_d2_grids(self):
        """ACTIVE synthetic D2 versions mirroring the demo rates, so the
        wired engine calculates the scenario. Idempotent; a key that
        already has an ACTIVE version (e.g. a REAL loaded grid - they
        occupy the same July-2026 keys) is SKIPPED, never superseded by
        synthetic data (seam (c) / KEY-COLLISION rule)."""
        call_command('seed_partner_slabs')
        slabs = {s.code: s for s in models.PartnerSlab.objects.all()}
        made = 0
        for product, slab_code, cells in D2_GRID_CELLS:
            slab = slabs[slab_code]
            existing = models.RateGridVersion.objects.filter(
                product=product, partner_slab=slab, effective_month=JUL,
                status=models.GridVersionStatus.ACTIVE).first()
            if existing is not None:
                continue    # never shadow/supersede an existing ACTIVE
            # Dims only when a synthetic version is actually seeded - a
            # DB carrying real grids must not gain demo dimensions.
            for name, source, weight in (('segment', 'segment', 1),
                                         ('insurer', 'insurer', 2)):
                models.RateDimension.objects.get_or_create(
                    product=product, name=name, is_active=True,
                    defaults=dict(
                        match_kind=models.DimensionMatchKind.EXACT,
                        source_ref=source, specificity_weight=weight))
            version = models.RateGridVersion.objects.create(
                product=product, partner_slab=slab, effective_month=JUL,
                status=models.GridVersionStatus.ACTIVE,
                source_ref=D2_SEED_MARKER)
            for key, rate in cells:
                models.RateGridCell.objects.create(
                    version=version, key=key, rate=Decimal(rate),
                    basis=models.RateBasis.NET)
            made += 1
        return made

    # -- Partner master enrichment (U-5) ---------------------------------
    def _seed_partner_master(self):
        """Give the scenario partners stable codes + a few alias spellings +
        effective-dated slab assignments so the Partners screen renders real
        provenance. Idempotent: codes set only when blank, aliases + assignments
        guarded by an existence check (assign_slab is create+audit, so a re-run
        must not duplicate a row or the audit log). SYNTHETIC (seam (c))."""
        call_command('seed_partner_slabs')
        slabs = {s.code: s for s in models.PartnerSlab.objects.all()}
        made_alias = 0
        assigned = 0
        for name, code in PARTNER_CODES.items():
            partner = models.Partner.objects.filter(name=name).first()
            if partner is None:
                continue
            if not partner.partner_code:
                partner.partner_code = code
                partner.save(update_fields=['partner_code'])
            for raw in PARTNER_ALIASES.get(name, []):
                key = normalize.normalize_name(raw)
                if not models.PartnerAlias.objects.filter(
                        normalized_key=key).exists():
                    models.PartnerAlias.objects.create(
                        partner=partner, raw_name=raw)
                    made_alias += 1
            assign = PARTNER_SLAB_ASSIGN.get(name)
            if assign and assign[0] in slabs:
                slab_code, month = assign
                if not partner.slab_assignments.filter(
                        is_archived=False, effective_month=month).exists():
                    partner_slabs.assign_slab(
                        partner, slabs[slab_code], month, actor=None,
                        note='seed_dev_data synthetic')
                    assigned += 1
        return made_alias, assigned

    # -- Master Payout scenario ------------------------------------------
    def _seed_payout_scenario(self):
        """Create-once (guarded by the batch marker): partners + policies for
        the JUL cycle, calculated by the blessed engine, advanced through
        approvals, then reconciled against a synthetic insurer MIS. Returns a
        human summary string."""
        if models.IngestionBatch.objects.filter(notes=SCENARIO_MARKER).exists():
            return ('Master Payout scenario already present (%d records) - '
                    'left as-is'
                    % models.CommissionRecord.objects.filter(
                        policy__ingestion_batch__notes=SCENARIO_MARKER).count())

        ops = models.User.objects.get(username='ops')
        fin = models.User.objects.get(username='finance')
        # DR-5 stage->actor map: one DISTINCT human per consecutive stage
        # (the same-actor guard refuses a repeat signer; roles per
        # STEP_ROLE_POLICY - Operations own Ops/Review, Finance Approve/
        # Release).
        step_actors = {
            models.ApprovalStep.OPERATIONS: ops,
            models.ApprovalStep.REVIEW:
                models.User.objects.get(username='rashi'),
            models.ApprovalStep.APPROVE:
                models.User.objects.get(username='deepak'),
            models.ApprovalStep.RELEASE: fin,
        }

        batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            status=models.IngestionBatchStatus.CONSOLIDATED,
            original_filename='seed_dev_data (synthetic).xlsx',
            uploaded_by=ops, notes=SCENARIO_MARKER)

        partners = {}
        for name, ptype, gst, tds, state in SCENARIO_PARTNERS:
            partners[name], _ = models.Partner.objects.get_or_create(
                name=name,
                defaults=dict(partner_type=ptype, gst_registered=gst,
                              tds_basis=tds, state_code=state))

        # Partner-master enrichment (codes / aliases / SLAB assignments)
        # must land BEFORE the engine runs: the D2-wired engine HOLDs a
        # slab-less partner (BLESS step 6). Counts stashed for handle().
        self._pm_counts = self._seed_partner_master()

        # The demo home state (idempotent - only if no row exists at all).
        if not models.DocumentConfig.objects.filter(
                key=models.DocumentConfigKey.HOME_STATE_CODE).exists():
            document_config.append_config(
                models.DocumentConfigKey.HOME_STATE_CODE, SEED_HOME_STATE,
                JUL, note=SEED_HOME_STATE_NOTE)

        insurers = {i.canonical_name: i for i in models.Insurer.objects.all()}

        records = []  # (record, recon_kind, advance)
        plans = ([(row, 'Fresh') for row in SCENARIO_POLICIES]
                 + [(row, 'Renewal') for row in RENEWAL_SCENARIO_POLICIES])
        for ((pno, pname, product, segment, insurer, np, recon_kind,
              advance), plan_type) in plans:
            policy = models.Policy.objects.create(
                policy_no=pno, partner=partners[pname], insurer=insurer,
                insurer_ref=insurers.get(insurer), ingestion_batch=batch,
                product=product, segment=segment, plan_type=plan_type,
                net_premium=Decimal(np), issue_date=JUL,
                source=models.PolicySource.UPLOAD)
            # Blessed engine computes + persists the CommissionRecord (or HOLDs).
            # engine.py is READ here, never modified (seam (a)).
            record = engine.record_commission(policy)
            records.append((record, recon_kind, advance))

        self._advance_approvals(records, step_actors)
        self._reconcile_scenario(batch, records, ops)
        self._seed_notifications(batch, ops, fin)

        calc = sum(1 for r, _, _ in records
                   if r.status != models.CommissionStatus.HOLD)
        held = len(records) - calc
        return ('Master Payout scenario: %d partners, %d policies '
                '(%d calculated, %d held) reconciled for %s'
                % (len(partners), len(records), calc, held, JUL))

    # -- Accounting ledger (E5) ------------------------------------------
    def _seed_ledger(self):
        """Generate a run-1 payout batch for every partner with a payable policy
        this cycle, then attach a spread of PaymentLedgerEntry facts per
        LEDGER_SEED_PLAN (paid / partial / pending x TDS + GST states). Records
        facts on SYNTHETIC batches (seam (c)) - executes no payment (seam (b))
        and computes no money (reads the batch totals invoices.generate_batch
        already footed; ledger imports no engine.py). Idempotent (guarded by the
        entry existence check). Returns a human summary string."""
        if models.PaymentLedgerEntry.objects.exists():
            return ('payment ledger already seeded (%d entries) - left as-is'
                    % models.PaymentLedgerEntry.objects.count())
        fin = models.User.objects.get(username='finance')
        batches = {}
        for name in LEDGER_SEED_PLAN:
            partner = models.Partner.objects.filter(name=name).first()
            if partner is None:
                continue
            try:
                invoices.generate_batch(JUL, partner.id, actor=fin)
            except (ValueError, KeyError):
                continue   # no payable policy (on-hold only) - never a fake batch
            batch = models.PayoutBatch.objects.filter(
                month=JUL, partner=partner, run_no=1).first()
            if batch is not None:
                batches[name] = batch

        facts = 0
        for name, plan in LEDGER_SEED_PLAN.items():
            batch = batches.get(name)
            if batch is None:
                continue
            net = batch.total_net_payable
            pay = plan.get('pay')
            if pay == 'PAID':
                ledger.record_payment(
                    batch.id, models.LedgerPaymentStatus.PAID, net,
                    plan['ref'], paid_on=JUL, actor=fin)
                facts += 1
            elif pay == 'PARTIAL':
                ledger.record_payment(
                    batch.id, models.LedgerPaymentStatus.PARTIAL,
                    # AUD-D1-005 class (s93): this half is STORED as a money
                    # figure, so the rounding mode is explicit - a bare
                    # quantize would inherit ROUND_HALF_EVEN against D-1.
                    (net / 2).quantize(Decimal('0.01'),
                                       rounding=ROUND_HALF_UP), plan['ref'],
                    paid_on=JUL, actor=fin)
                facts += 1
            if plan.get('tds'):
                ledger.record_tds_deposit(
                    batch.id, deposited_on=JUL, challan_ref=plan['tds'],
                    actor=fin)
                facts += 1
            if plan.get('gst'):
                ledger.record_gst_deposit(
                    batch.id, gst_period=plan['gst'], actor=fin)
                facts += 1
        return ('payment ledger: %d batches, %d recorded facts'
                % (len(batches), facts))

    def _advance_approvals(self, records, step_actors):
        """Enqueue each CALCULATED payable and apply `advance` APPROVE steps so
        the workflow-step column + audit trail vary. A HOLD record (advance
        None) is never enqueued. The right-role actor acts at each step
        (STEP_ROLE_POLICY) and - DR-5 [D-3] - each consecutive stage is signed
        by a DISTINCT human (`step_actors`: ops -> rashi -> deepak -> fin),
        which also demos the same-actor guard on the hosted instance."""
        ops = step_actors[models.ApprovalStep.OPERATIONS]
        for record, _kind, advance in records:
            if advance is None or record.status != \
                    models.CommissionStatus.CALCULATED:
                continue
            approvals.enqueue(record, actor=ops)
            for _ in range(advance):
                step = record.current_step
                if not step:            # reached a terminal state
                    break
                approvals.decide(record, step_actors[step],
                                 models.ApprovalDecision.APPROVE,
                                 comment='seed_dev_data auto-advance')

        self._seed_audit_spread(records, ops,
                                step_actors[models.ApprovalStep.RELEASE])

    def _seed_audit_spread(self, records, ops, fin):
        """Widen the M10 audit trail beyond enqueue/approve so the Audit Log
        screen (screen 13) can demo the before/after diff + the action filters:
        a money EDIT (a real before->after snapshot) at RELEASE by Finance, and
        a SEND_BACK at REVIEW by Operations. BOTH keep the record CALCULATED and
        change no payout basis that recon reads (the SEND_BACK touches only the
        step pointer; the EDIT corrects TDS and drops net payable by the same
        Rs.50, and _reconcile_scenario rebuilds the matching MIS from the edited
        net payable AFTER this - so HLT-77410 stays MATCHED). Synthetic (seam c);
        create-once via the scenario marker. A money EDIT is an AUDITED maker-
        checker override (Approval.before/after + AuditLog) - never a silent
        change; the audit row records exactly who changed what."""
        by_no = {r.policy.policy_no: r for r, _, _ in records}

        edit_rec = by_no.get('HLT-77410')
        if (edit_rec is not None and edit_rec.current_step
                and edit_rec.status == models.CommissionStatus.CALCULATED
                and edit_rec.tds_amount is not None
                and edit_rec.net_payable is not None):
            approvals.decide(
                edit_rec, fin, models.ApprovalDecision.EDIT,
                comment='TDS under-withheld by Rs.50 - corrected before release.',
                edits={'tds_amount': str(edit_rec.tds_amount + Decimal('50.00')),
                       'net_payable': str(edit_rec.net_payable
                                          - Decimal('50.00'))})

        back_rec = by_no.get('LIF-30980')
        if (back_rec is not None
                and back_rec.current_step == models.ApprovalStep.REVIEW
                and back_rec.status == models.CommissionStatus.CALCULATED):
            approvals.decide(
                back_rec, ops, models.ApprovalDecision.SEND_BACK,
                comment='Sent back to Operations - re-verify the partner PAN.')

    def _reconcile_scenario(self, batch, records, uploader):
        """Reconcile the cycle's payables against a synthetic insurer MIS built
        from the ALREADY-COMPUTED figures (never hand-typed money): a clean
        match, a premium variance, an out>=in loss, and one policy deliberately
        absent (NOT_FOUND -> payout hold). Calc-HOLD records are out of scope."""
        run = models.ReconciliationRun.objects.create(
            cycle_month=batch.cycle_month, uploaded_by=uploader,
            original_filename='seed_dev_data insurer MIS (synthetic).xlsx')

        cells = []
        payables = []
        for record, kind, _advance in records:
            if record.status not in models.MONEY_REQUIRED_STATUSES:
                continue                       # calc HOLD - not reconciled
            payables.append(record)
            if kind == 'missing':
                continue                       # no MIS row -> NOT_FOUND
            net_premium = record.policy.net_premium
            pay = record.net_payable
            if kind == 'premium':
                premium, incoming = net_premium - Decimal('1500'), \
                    pay + Decimal('2000')
            elif kind == 'loss':
                premium, incoming = net_premium, pay - Decimal('200')
            else:                              # 'match'
                premium, incoming = net_premium, pay + Decimal('2000')
            cells.append(dict(policy_no=record.policy.policy_no,
                              insurer=record.policy.insurer,
                              premium=str(premium),
                              incoming_commission=str(incoming)))

        recon.stage_mis_run(run, [(i + 2, c) for i, c in enumerate(cells)])
        recon.reconcile_run(run, payables)

    def _seed_notifications(self, batch, ops, fin):
        """Round out the U-8 in-app feed for the demo. The approval-routing and
        reconciliation-mismatch notifications already fired from the REAL service
        calls above (approvals.decide / recon.reconcile_run); this adds the
        ingestion (success + failure) and a hold-release so every kind is
        demonstrable. STAGED only - no dispatch (seam (b)); all SYNTHETIC (seam
        (c)). Create-once with the scenario (guarded by its batch marker)."""
        # Business-closure SUCCESS (the scenario batch is genuinely consolidated).
        policy_count = models.Policy.objects.filter(
            ingestion_batch=batch).count()
        notifications.emit(
            models.NotificationKind.INGEST_CONSOLIDATED,
            'Business closure consolidated: %d policies for %s'
            % (policy_count, batch.cycle_month),
            body='Batch "%s": %d policies promoted for the demo cycle.'
                 % (batch.original_filename, policy_count),
            entity_type='IngestionBatch', entity_id=batch.pk,
            recipient_hint='Operations', actor=ops)

        # Business-closure FAILURE: run the REAL parse path on an unreadable file
        # so INGEST_FAILED fires through its genuine emit site (not a hand-
        # inserted row). The throwaway batch also demos the FAILED closure state.
        # is_active=False ON PURPOSE: SourceTemplateListView lists ACTIVE
        # templates order_by('name'), so an active '(demo) ...' row sorts
        # FIRST in the client-facing upload picker - above the two real
        # layouts. Picking it maps only policy_no, so every row ERRORs with
        # "Missing/invalid required field(s): policy_no, product, insurer,
        # partner, net_premium" - which reads exactly like a broken file.
        # (2026-07-30: a client test upload hit this; see
        # docs/UPLOAD_DIAGNOSIS_2026-07-30.md.) The template still exists so
        # the INGEST_FAILED path below runs through its genuine emit site.
        bad_template = models.SourceTemplate.objects.create(
            name='(demo) unreadable upload', is_active=False,
            source=models.PolicySource.UPLOAD, sheet_name='',
            header_row_index=0, column_map={'policy_no': 'Policy Number'})
        bad_batch = models.IngestionBatch.objects.create(
            cycle_month=batch.cycle_month, source=models.PolicySource.UPLOAD,
            source_template=bad_template, uploaded_by=ops,
            original_filename=DEMO_BAD_UPLOAD_FILENAME)
        try:
            ingestion.ingest_workbook(bad_batch, io.BytesIO(b'not a workbook'))
        except Exception:
            pass          # the FAILED status + INGEST_FAILED row are the point

        # HOLD RELEASE: clear ONE open mismatch hold through the real service
        # (leaves the NOT_FOUND + premium holds for the recon-queue demo) ->
        # RECON_HOLD_RELEASED, deep-linked to the record's payout drawer.
        item = (models.ReconciliationItem.objects
                .filter(payout_hold=True, hold_state=models.HoldState.OPEN,
                        match_result=models.MatchResult.MISMATCH)
                .order_by('id').first())
        if item is not None:
            recon.release_hold(
                item, fin,
                note='Demo: insurer confirmed the figure; cleared for payout.')
