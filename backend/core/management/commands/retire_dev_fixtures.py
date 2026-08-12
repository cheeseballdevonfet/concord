"""retire_dev_fixtures - remove the synthetic demo fixtures from a database
being prepared for REAL data (HOSTED-REAL S-2).

WHY: the seed's demo scenario lives on the SAME July-2026 cycle key the real
closure book uses, and every payout surface scopes by cycle_month only - so
synthetic and real rows would SUM TOGETHER (pinned in tests_hosted_real).
And the synthetic ACTIVE July grid versions occupy the same (product, slab,
month) keys the real books need, BLOCKING the real load (the loader's
skip-if-present guard - deliberately unchanged; THIS command is the explicit
archive act it demands).

WHAT IT DOES (DRY-RUN by default; --apply executes, atomically):
  (a) DELETES the demo Master Payout scenario in FK-safe order - ledger
      entries -> invoices -> frozen documents -> payout holds -> recon
      items/runs -> notifications -> approvals -> commission records ->
      policies -> ingestion batches (rows cascade) -> '(demo)' templates ->
      payout batches -> slab assignments -> the seed partners (aliases
      cascade) -> the seed's orphaned resolver dimensions. EVERY set is
      identified by the seed's OWN identity (markers/filenames/names
      imported from seed_dev_data - single source, never a redeclared
      list), NEVER derived from what a row touches: a recon run is a
      fixture only by the seed filename marker, and an ingestion batch on
      the '(demo)' template is a fixture only with the seed's own bad-
      upload filename - anything else REFUSES (belts below).
  (b) ARCHIVES (never deletes) the synthetic D2 July grid versions
      (source_ref = the seed marker; audited RATE_GRID_VERSION_ARCHIVED per
      version) and the seed's legacy demo RateGrid rows (is_archived=True).
      The seed's per-product 'segment'/'insurer' dimensions are then
      ORPHANS and are deleted so the real load recreates the resolver
      catalog exactly per its spec (a stale seed dim would silently keep
      its specificity weight - the blessed local catalog has no such dims);
      a product still holding a non-seed version keeps its dims + a LOUD
      reconcile-by-hand warning.
  (c) PRINTS the non-ARCHIVED version-per-key table - the KEY-COLLISION
      evidence the BLESS plan demands before the real load - plus the
      exact identity (id + filename) of every batch/run it would delete.

WHAT IT NEVER TOUCHES: demo USERS (deactivated via the audited U-7 path,
act 2), insurer masters + upload templates (seed_reference_data is REAL
structural config), CalcConfig / ReconConfig / DocumentConfig rows (config
history is append-only; the HOME_STATE_CODE dev fixture is REPORTED so act 5
replaces it explicitly), membership tables (none are seeded), and the
append-only AuditLog (fixtures are synthetic seam-free data; the log of
their life remains).

SAFETY BELTS (any hit = LOUD CommandError, NOTHING written - the
map_grid_names abort-whole precedent): a scenario-named partner carrying a
15-char GSTIN (real-data marker); a policy on a scenario partner outside the
scenario batches; a payout batch carrying a non-scenario record; a REAL
upload riding the '(demo)' template (the 2026-07-30 incident shape); a
seed recon run mixing non-scenario records; a scenario record reconciled
by a NON-seed run (a real MIS over the demo cycle); a RELEASED payout hold
on a scenario record.

Seams: computes NO money (engine.py never imported - seam (a)); dispatches
nothing (seam (b)); DELETES ONLY SYNTHETIC FIXTURES by construction - but
running it against the HOSTED database is a seam-(c) act (runbook act 3,
explicit go + pasted dry-run first).

Run: .venv\\Scripts\\python backend\\manage.py retire_dev_fixtures [--apply]
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Length

from core import db_target, models
from core.management.commands.seed_dev_data import (D2_GRID_CELLS,
                                                    D2_SEED_MARKER,
                                                    DEMO_BAD_UPLOAD_FILENAME,
                                                    GRID_CELLS,
                                                    SCENARIO_MARKER,
                                                    SCENARIO_PARTNERS)

# The dimensions _seed_d2_grids creates per product (name, weight) - the
# EXACT creation set, so the retire never touches a spec-loaded dimension
# (whose names/weights differ - verified against the blessed local catalog).
SEED_DIM_NAMES = ('segment', 'insurer')
SEED_D2_PRODUCTS = tuple(sorted({product for product, _s, _c
                                 in D2_GRID_CELLS}))


def _collect():
    """Identify every fixture row by the seed's own markers. Read-only;
    returns a dict of querysets/lists the dry-run prints and --apply acts
    on - ONE collection backs both, so they cannot disagree."""
    demo_templates = models.SourceTemplate.objects.filter(
        name__startswith='(demo)')
    # A batch is a fixture ONLY by the seed's own identity: the scenario
    # marker, or the seed's bad-upload demo (template AND filename - the
    # 2026-07-30 incident proved a REAL client upload can ride the '(demo)'
    # template, and such a batch must REFUSE, never sweep; belt below).
    batches = models.IngestionBatch.objects.filter(
        Q(notes=SCENARIO_MARKER)
        | Q(source_template__in=demo_templates,
            original_filename=DEMO_BAD_UPLOAD_FILENAME))
    policies = models.Policy.objects.filter(ingestion_batch__in=batches)
    records = models.CommissionRecord.objects.filter(policy__in=policies)
    partner_names = [name for name, _t, _g, _b, _s in SCENARIO_PARTNERS]
    partners = models.Partner.objects.filter(name__in=partner_names)
    pbatches = models.PayoutBatch.objects.filter(partner__in=partners)
    holds = models.CommissionHold.objects.filter(record__in=records)

    # A recon run is a fixture ONLY by the seed's filename marker - NEVER
    # derived from which records its items touch (a REAL MIS uploaded over
    # the scenario's cycle would be absorbed by that derivation; instead
    # the stray_items belt below refuses the whole act).
    runs = models.ReconciliationRun.objects.filter(
        original_filename__startswith='seed_dev_data')
    items = models.ReconciliationItem.objects.filter(run__in=runs)

    # Seed-created resolver dimensions (unaudited, per _seed_d2_grids) -
    # deletable ONLY where the product has no non-ARCHIVED version left
    # after the archive step (else the catalog is in use: warn, never
    # touch). Names/weights verified against the blessed local catalog:
    # no spec-loaded dimension is named 'segment', and the spec's SME
    # 'insurer' is created fresh by the loader once the seed one is gone.
    seed_dims = models.RateDimension.objects.filter(
        product__in=SEED_D2_PRODUCTS, name__in=SEED_DIM_NAMES)
    blocked_dim_products = sorted({
        v.product for v in models.RateGridVersion.objects
        .filter(product__in=SEED_D2_PRODUCTS)
        .exclude(status=models.GridVersionStatus.ARCHIVED)
        .exclude(source_ref=D2_SEED_MARKER)})
    deletable_dims = seed_dims.exclude(product__in=blocked_dim_products)
    kept_dims = seed_dims.filter(product__in=blocked_dim_products)

    entity_scopes = {
        'IngestionBatch': list(batches.values_list('pk', flat=True)),
        'Policy': list(policies.values_list('pk', flat=True)),
        'CommissionRecord': list(records.values_list('pk', flat=True)),
        'ReconciliationItem': list(items.values_list('pk', flat=True)),
        'ReconciliationRun': list(runs.values_list('pk', flat=True)),
        'PayoutBatch': list(pbatches.values_list('pk', flat=True)),
    }
    notif_q = Q(commission_record__in=records)
    for etype, ids in entity_scopes.items():
        if ids:
            notif_q |= Q(entity_type=etype,
                         entity_id__in=[str(i) for i in ids])
    notifications = models.Notification.objects.filter(notif_q)

    d2_versions = (models.RateGridVersion.objects
                   .filter(source_ref=D2_SEED_MARKER)
                   .exclude(status=models.GridVersionStatus.ARCHIVED))
    legacy_q = Q(pk=None)
    for (product, segment, insurer, ptype, band, rate, month,
         archived) in GRID_CELLS:
        if archived:
            continue    # seeded already-archived - nothing to change
        legacy_q |= Q(product=product, segment=segment, insurer=insurer,
                      partner_type=ptype, sum_insured_band=band,
                      effective_month=month, is_archived=False)
    legacy_rows = models.RateGrid.objects.filter(legacy_q)

    return {
        'demo_templates': demo_templates, 'batches': batches,
        'policies': policies, 'records': records, 'partners': partners,
        'pbatches': pbatches, 'holds': holds, 'runs': runs, 'items': items,
        'notifications': notifications,
        'ledger_entries': models.PaymentLedgerEntry.objects.filter(
            batch__in=pbatches),
        'invoices': models.Invoice.objects.filter(payout_batch__in=pbatches),
        'documents': models.Document.objects.filter(
            Q(payout_batch__in=pbatches) | Q(partner__in=partners)),
        'approvals': models.Approval.objects.filter(policy__in=policies),
        'slab_assignments': models.PartnerSlabAssignment.objects.filter(
            partner__in=partners),
        'aliases': models.PartnerAlias.objects.filter(partner__in=partners),
        'd2_versions': d2_versions, 'legacy_rows': legacy_rows,
        'deletable_dims': deletable_dims, 'kept_dims': kept_dims,
    }


def _safety_belts(sets):
    """Every reason NOT to proceed, checked before any write. Any hit is a
    LOUD abort of the WHOLE act - never a partial cleanup around a
    surprise."""
    problems = []

    real_named = (sets['partners'].annotate(_gl=Length('gstin'))
                  .filter(_gl=15))
    for p in real_named:
        problems.append(
            'partner %r matches a seed fixture name but carries a 15-char '
            'GSTIN (real-data marker) - refusing to touch it' % p.name)

    stray_policies = (models.Policy.objects
                      .filter(partner__in=sets['partners'])
                      .exclude(pk__in=sets['policies']))
    for pol in stray_policies:
        problems.append(
            'policy %s sits on scenario partner %r but OUTSIDE the scenario '
            'batches - real data may be mixed in'
            % (pol.policy_no, pol.partner.name))

    stray_batched = (models.CommissionRecord.objects
                     .filter(payout_batch__in=sets['pbatches'])
                     .exclude(pk__in=sets['records']))
    for rec in stray_batched:
        problems.append(
            'commission record %d rides a scenario payout batch but is not '
            'a scenario record' % rec.pk)

    stray_batches = (models.IngestionBatch.objects
                     .filter(source_template__name__startswith='(demo)')
                     .exclude(pk__in=sets['batches'])
                     .select_related('uploaded_by'))
    for b in stray_batches:
        problems.append(
            'ingestion batch %d (%r, uploaded by %s) rides a (demo) '
            'template but is NOT the seed\'s own bad-upload demo - a real '
            'client upload hit the demo template (the 2026-07-30 incident '
            'shape); resolve it explicitly before retiring'
            % (b.pk, b.original_filename,
               getattr(b.uploaded_by, 'username', None) or 'unknown'))

    mixed_run_items = (models.ReconciliationItem.objects
                       .filter(run__in=sets['runs'])
                       .exclude(commission_record__in=sets['records'])
                       .select_related('run'))
    for item in mixed_run_items:
        problems.append(
            'reconciliation run %s mixes non-scenario record %s - refusing '
            'to delete shared evidence'
            % (item.run_id, item.commission_record_id))

    # A scenario record reconciled by a run WITHOUT the seed marker means a
    # REAL insurer MIS was uploaded over the demo cycle - deleting the
    # record would orphan (or take) real evidence. Refuse the whole act;
    # a human resolves the real run first.
    stray_items = (models.ReconciliationItem.objects
                   .filter(commission_record__in=sets['records'])
                   .exclude(run__in=sets['runs'])
                   .select_related('run'))
    for item in stray_items:
        problems.append(
            'reconciliation item %s ties scenario record %s to '
            'NON-seed run %s (%r) - a real MIS may have been reconciled '
            'against the demo cycle'
            % (item.pk, item.commission_record_id, item.run_id,
               getattr(item.run, 'original_filename', None)))

    released = sets['holds'].filter(
        status=models.HoldStatus.RELEASED)
    for hold in released:
        problems.append(
            'payout hold %d on a scenario record is RELEASED - released '
            'evidence is never deleted mechanically' % hold.pk)

    return problems


class Command(BaseCommand):
    help = ('Retire the synthetic demo fixtures: delete the demo scenario '
            '(FK-safe), archive the synthetic D2 July grid versions + the '
            'legacy demo grid rows, and print the version-per-key table. '
            'DRY-RUN by default; --apply executes.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='Execute the retirement. Without it, print the full plan '
                 'and write NOTHING.')

    def handle(self, *args, **options):
        db_target.print_banner(self.stdout.write)   # PAY-8
        sets = _collect()
        problems = _safety_belts(sets)
        if problems:
            raise CommandError(
                'REFUSED - %d safety check(s) failed, nothing written:\n  '
                '%s' % (len(problems), '\n  '.join(problems)))

        plan = [
            ('payment ledger entries', sets['ledger_entries'].count()),
            ('invoices', sets['invoices'].count()),
            ('frozen documents', sets['documents'].count()),
            ('payout holds', sets['holds'].count()),
            ('reconciliation items', sets['items'].count()),
            ('reconciliation runs', sets['runs'].count()),
            ('notifications', sets['notifications'].count()),
            ('approval rows', sets['approvals'].count()),
            ('commission records', sets['records'].count()),
            ('policies', sets['policies'].count()),
            ('ingestion batches', sets['batches'].count()),
            ('(demo) upload templates', sets['demo_templates'].count()),
            ('payout batches', sets['pbatches'].count()),
            ('slab assignments', sets['slab_assignments'].count()),
            ('partner aliases (cascade)', sets['aliases'].count()),
            ('scenario partners', sets['partners'].count()),
        ]
        plan.append(('seed resolver dimensions (orphaned)',
                     sets['deletable_dims'].count()))
        archive_plan = [
            ('synthetic D2 grid versions -> ARCHIVED',
             sets['d2_versions'].count()),
            ('legacy demo RateGrid rows -> archived',
             sets['legacy_rows'].count()),
        ]

        mode = 'APPLY' if options['apply'] else 'DRY-RUN'
        self.stdout.write('retire_dev_fixtures [%s]' % mode)
        self.stdout.write('DELETE:')
        for label, count in plan:
            self.stdout.write('  %-40s %d' % (label, count))
        # Exact identities, so the operator can tell 3 batches from the
        # expected 2 BEFORE applying - counts alone hide a surprise.
        for b in sets['batches'].select_related('source_template'):
            self.stdout.write('    batch %d: %r%s'
                              % (b.pk, b.original_filename,
                                 ' [scenario marker]'
                                 if b.notes == SCENARIO_MARKER
                                 else ' [demo-template bad upload]'))
        for run in sets['runs']:
            self.stdout.write('    recon run %d: %r'
                              % (run.pk, run.original_filename))
        self.stdout.write('ARCHIVE (never delete):')
        for label, count in archive_plan:
            self.stdout.write('  %-48s %d' % (label, count))
        for dim in sets['kept_dims'].order_by('product', 'name'):
            self.stdout.write(self.style.WARNING(
                'KEPT: seed dimension %s/%s (weight %s) - its product still '
                'holds a non-archived NON-seed grid version, so the catalog '
                'is in use; reconcile its weight against the blessed local '
                'catalog BY HAND before any real run'
                % (dim.product, dim.name, dim.specificity_weight)))

        if options['apply']:
            counts = self._execute(sets, plan, archive_plan)
            self.stdout.write(self.style.SUCCESS(
                'APPLIED: %d rows deleted, %d grid versions + %d legacy '
                'rows archived. AuditLog untouched (append-only) + one '
                'dev_fixtures_retired row written.'
                % (counts['deleted'], counts['versions_archived'],
                   counts['legacy_archived'])))
        else:
            self.stdout.write(self.style.WARNING(
                'DRY-RUN: nothing written. Re-run with --apply to '
                'execute.'))

        self._report_grid_keys()
        self._report_home_state()

    def _execute(self, sets, plan, archive_plan):
        deleted = 0
        with transaction.atomic():
            # FK-safe order (every PROTECT edge points down this list).
            for key in ('ledger_entries', 'invoices', 'documents', 'holds',
                        'items', 'runs', 'notifications', 'approvals',
                        'records', 'policies', 'batches', 'demo_templates',
                        'pbatches', 'slab_assignments', 'partners'):
                n, _detail = sets[key].delete()
                deleted += n

            versions_archived = []
            for version in sets['d2_versions'].select_related('partner_slab'):
                version.status = models.GridVersionStatus.ARCHIVED
                version.save(update_fields=['status', 'updated_at'])
                # Mirrors grid_loader's archive audit shape (same action,
                # same after_values keys) so provenance reads uniformly.
                models.AuditLog.objects.create(
                    actor=None, action='RATE_GRID_VERSION_ARCHIVED',
                    entity_type='RateGridVersion',
                    entity_id=str(version.pk),
                    before_values=None,
                    after_values={
                        'product': version.product,
                        'slab': version.partner_slab.code,
                        'effective_month': str(version.effective_month),
                        'status': str(models.GridVersionStatus.ARCHIVED),
                        'superseded_by': 'retire_dev_fixtures'})
                versions_archived.append(version.pk)

            legacy_archived = sets['legacy_rows'].update(is_archived=True)

            # The seed's unaudited resolver dimensions - deleted ONLY after
            # the archive step above orphans them (no non-archived non-seed
            # version on the product), so the act-4 real load recreates the
            # catalog exactly per its spec (the blessed local shape).
            dims_deleted, _detail = sets['deletable_dims'].delete()
            deleted += dims_deleted

            models.AuditLog.objects.create(
                actor=None, action='dev_fixtures_retired',
                entity_type='Platform', entity_id='dev-fixtures',
                before_values=None,
                after_values={
                    'deleted': {label: count for label, count in plan},
                    'archived': {label: count for label, count
                                 in archive_plan},
                    'archived_version_ids': versions_archived,
                })
        return {'deleted': deleted,
                'versions_archived': len(versions_archived),
                'legacy_archived': legacy_archived}

    def _report_grid_keys(self):
        """The KEY-COLLISION evidence (BLESS plan): every non-ARCHIVED D2
        version per (product, slab, month). After --apply the synthetic July
        versions no longer appear - the real book load is unblocked."""
        self.stdout.write('Non-ARCHIVED grid versions per key:')
        versions = (models.RateGridVersion.objects
                    .exclude(status=models.GridVersionStatus.ARCHIVED)
                    .select_related('partner_slab')
                    .order_by('product', 'partner_slab__code',
                              'effective_month', 'pk'))
        if not versions:
            self.stdout.write(
                '  (none - every key is free for the real load)')
        for v in versions:
            self.stdout.write(
                '  %-8s %-8s %s  version %d  %s  source=%.60s'
                % (v.product, v.partner_slab.code, v.effective_month,
                   v.pk, v.status, v.source_ref))

    def _report_home_state(self):
        """Act-5 pointer: the seed's HOME_STATE_CODE is a DEV FIXTURE, not
        the confirmed BeyondSure registration state - if it is still the
        resolving row, say so LOUDLY (this command does not touch config
        history; set_document_config replaces it explicitly)."""
        current = (models.DocumentConfig.objects
                   .filter(key=models.DocumentConfigKey.HOME_STATE_CODE,
                           is_archived=False)
                   .order_by('-effective_month', '-id').first())
        if current is not None and 'DEV FIXTURE' in current.note:
            self.stdout.write(self.style.WARNING(
                'NOTE: HOME_STATE_CODE=%r is still the seed DEV FIXTURE - '
                'place-of-supply on a REAL payout advice would print it. '
                'Replace via set_document_config once finance confirms the '
                'registration state (runbook act 5).' % current.value))
