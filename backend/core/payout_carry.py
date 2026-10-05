"""LATE-RELEASE-1 (s113): WHICH payout pays a payable record.

THE GAP THIS CLOSES. Every step of the payout side read the record's own
cycle and nothing else. A policy whose hold was released AFTER its partner's
payout was staged therefore had no route to payment: its own cycle's batch
refused a re-generate (correctly - the money had left), the next cycle's
scope did not contain it, and no screen showed it waiting. The approved
proposal names the route (section 6: "Carry unpaid policies to the next
payout cycle"); this module is that route, and the ONE place it is decided.

THE RULE.
  1. A record that is a MEMBER of a payout batch is paid by that batch and
     by no other. `CommissionRecord.payout_batch` is one foreign key, so a
     record is never in two batches; every reader here refuses to count a
     member of one batch on another's sheet.
  2. A payable record in NO batch belongs to its own cycle's payout while
     that payout can still be re-footed (no batch yet, or one nobody has
     acted on) - the ordinary run-week loop, unchanged.
  3. Once its own cycle's payout is CLOSED (`invoices.batch_acted_on`, the
     single definition of "this money has already moved") a payable record
     in no batch CARRIES: it is paid by the next payout GENERATED for its
     partner in a later cycle that has business on its sheet - the shape
     released adjustment lines already take (`adjustment_lines`). Whichever
     later payout is generated first takes it; the link makes that final.
  4. A carried record is judged by its OWN cycle, never the paying batch's:
     the 50% renewal hold is derived on its own cycle's composition and
     percentage (a carried Fresh policy must not defeat the paying month's
     hold - that direction PAYS), and it counts as reconciled when a
     reconciliation run evaluated it, whichever cycle that run was for.
  5. A carried record is HELD BACK while a later cycle's sheet lists its
     policy number again for the same insurer. Finance re-lists pending
     policies in the next month's file; ingestion refuses an identical
     re-list, but a respelled customer or a changed date mints a second
     policy, and paying both would pay it twice. The way out is a recorded
     fact on the policy (policy_facts.CARRY_DISTINCT, an audited act) saying
     they are two policies - or nothing at all, when it is the same one.

Computes NO money: figures are read as stored, the split is
payout_holds.derive_holds'. Imports the display-status layer and the hold
derivation; `invoices` is imported INSIDE the one function that needs it
(invoices imports this module).
"""
from collections import OrderedDict
from dataclasses import dataclass, field

from core import (dashboard, models, normalize, payout_holds, payouts,
                  policy_facts)


def cycle_label(cycle):
    """'July 2026' - the words every carry sentence names a cycle with."""
    return cycle.strftime('%B %Y')


def own_cycle(record):
    """The cycle a record belongs to: its policy's ingestion cycle. Stamped
    by the loaders here (they know it), read off the policy otherwise."""
    stamped = getattr(record, '_carry_cycle', None)
    if stamped is not None:
        return stamped
    batch = record.policy.ingestion_batch
    return batch.cycle_month if batch is not None else None


def is_payable(record):
    """THE payable test: a reconciled / calculated record carrying a net.
    invoices._split classifies with this, so a sheet built here and a split
    made there cannot disagree."""
    return (payouts.display_status(record) in dashboard.PAYABLE_STATUSES
            and record.net_payable is not None)


def is_closed(batch, entries=None):
    """True when `batch` can no longer be re-footed. Reads the ONE definition
    (invoices.batch_acted_on); function-local import - invoices imports this
    module. `entries` is the optional prefetched ledger rows
    (invoices.settlement_entries) a whole-cycle caller passes."""
    if batch is None:
        return False
    from core import invoices
    return invoices.batch_acted_on(batch, entries) is not None


def _closed_map(batches):
    """{key: is_closed(batch)} for a {key: batch} map, on ONE ledger read."""
    from core import invoices
    entries = invoices.settlement_entries(batches.values())
    return {key: is_closed(b, entries) for key, b in batches.items()}


def _latest_batches(partner_id=None, **filters):
    """{(month, partner_id): the highest-run batch} for the batches asked."""
    qs = models.PayoutBatch.objects.filter(**filters)
    if partner_id is not None:
        qs = qs.filter(partner_id=partner_id)
    out = {}
    for b in qs.order_by('month', 'partner_id', 'run_no', 'id'):
        out[(b.month, b.partner_id)] = b      # ascending: highest run wins
    return out


def cycle_has_business(cycle):
    """A later cycle takes carried policies only once it has policies of its
    own on its sheet. Without this a payout could be generated - and closed -
    for a month whose closure file is not loaded yet, and that month's own
    business would then carry out of its own cycle."""
    return models.Policy.objects.filter(
        ingestion_batch__cycle_month=cycle).exists()


# ---------------------------------------------------------------------------
# Rule 5 - the re-list belt
# ---------------------------------------------------------------------------

def _number_key(policy):
    """(normalised insurer, normalised policy number) - the first two parts
    of the de-duplication key ingestion files a policy under, computed with
    the same two normalisers, so a re-list that differs only in the
    customer spelling or the date still matches."""
    return (normalize.normalize_name(policy.insurer),
            normalize.normalize_policy_no(policy.policy_no))


def relisted_map(records):
    """{record_id: the later-cycle Policy that carries its policy number
    again for the same insurer} - ONE read for any number of records (the
    index, the dashboard and the Pending Payout report ask this of every
    waiting policy at once; a query each would grow with the book).

    A REJECTED twin is out (an approver killed it; it is never paid). A
    record whose policy finance recorded as a different policy
    (policy_facts.CARRY_DISTINCT) is never in the map. The earliest later
    sheet wins."""
    wanted = [r for r in records
              if own_cycle(r) is not None
              and not policy_facts.carry_distinct(r.policy)]
    if not wanted:
        return {}
    later = {}
    for p in (models.Policy.objects
              .filter(ingestion_batch__cycle_month__gt=min(
                  own_cycle(r) for r in wanted))
              .exclude(commission_record__status=(
                  models.CommissionStatus.REJECTED))
              .select_related('ingestion_batch', 'partner')
              .order_by('ingestion_batch__cycle_month', 'id')):
        later.setdefault(_number_key(p), []).append(p)
    out = {}
    for r in wanted:
        for p in later.get(_number_key(r.policy), ()):
            if (p.pk != r.policy_id
                    and p.ingestion_batch.cycle_month > own_cycle(r)):
                out[r.id] = p
                break
    return out


def relisted_on(record):
    """The later-cycle Policy that lists `record`'s number again, or None."""
    return relisted_map([record]).get(record.id)


def relisted_reason(record, twins=None):
    """Why a carried record is HELD BACK, as a LOUD human sentence naming
    both policies and the way out, or None when nothing lists it again.
    `twins` is the optional prefetched relisted_map."""
    twin = (twins.get(record.id) if twins is not None
            else relisted_on(record))
    if twin is None:
        return None
    return (
        'Policy %s (%s) is not carried: the %s sheet lists the same policy '
        'number again for %s (under %s). Paying both would pay one policy '
        'twice. If it is the same policy listed again, nothing more is '
        'needed - the later row is the one that pays. If they are two '
        'different policies, finance records that on this one '
        '(scripts/confirm_policy_fact.py, --fact carry_distinct) and it '
        'carries.'
        % (record.policy.policy_no, cycle_label(own_cycle(record)),
           cycle_label(twin.ingestion_batch.cycle_month), twin.insurer,
           twin.partner.name))


# ---------------------------------------------------------------------------
# The sheet: what ONE partner's payout for ONE cycle pays, holds and leaves
# ---------------------------------------------------------------------------

@dataclass
class Sheet:
    cycle: object
    partner: object
    batch: object = None        # the partner's latest batch for the cycle
    closed: bool = False        # the batch can no longer be re-footed
    # Every record of the partner on this cycle's Master Payout sheet - the
    # composition the 50% rule tests, whatever each one's payout state.
    own: list = field(default_factory=list)
    # Paid by THIS payout: own-cycle members first (sheet order), then the
    # carried ones (oldest cycle first).
    payable: list = field(default_factory=list)
    held: list = field(default_factory=list)      # own, surfaced, never paid
    carried: list = field(default_factory=list)   # the carried-in subset
    # Own payable records this payout does NOT pay: released after it
    # closed (waiting), or already a member of a later payout.
    left: list = field(default_factory=list)
    # [(record, reason)] - would carry here, refused by rule 5.
    held_back: list = field(default_factory=list)
    # {earlier cycle: every record of the partner on that cycle's sheet}.
    compositions: dict = field(default_factory=dict)

    @property
    def records(self):
        """What this payout's sheet lists: the own records it pays or holds
        (sheet order), then the carried ones."""
        gone = {r.id for r in self.left}
        return ([r for r in self.own if r.id not in gone]
                + list(self.carried))

    @property
    def own_payable(self):
        return [r for r in self.payable if own_cycle(r) == self.cycle]

    def hold_plan(self):
        """The 50% renewal-hold plan for everything this payout pays. Own
        records on this cycle's composition and percentage; each carried
        record on ITS cycle's (rule 4). Raises ValueError exactly as
        payout_holds.derive_holds does."""
        plan = payout_holds.derive_holds(self.cycle, self.own,
                                         self.own_payable)
        plan.update(carried_plan(self.carried, self.compositions))
        return plan

    def left_plan(self):
        """The plan the records this payout leaves behind will be paid
        under - their own cycle's, which is this one."""
        return payout_holds.derive_holds(self.cycle, self.own, self.left)


def carried_plan(carried, compositions):
    """The hold plan for carried records, each cycle derived on its own."""
    by_cycle = OrderedDict()
    for r in carried:
        by_cycle.setdefault(own_cycle(r), []).append(r)
    plan = OrderedDict()
    for cycle, recs in by_cycle.items():
        composition = compositions.get(cycle)
        if composition is None:
            composition = _composition(cycle, recs[0].policy.partner_id)
        plan.update(payout_holds.derive_holds(cycle, composition, recs))
    return plan


def _composition(cycle, partner_id):
    recs = list(payouts.scope_for_cycle(cycle)
                .filter(policy__partner_id=partner_id))
    for r in recs:
        r._carry_cycle = cycle
    return recs


def hold_plan(cycle, records, payable):
    """The plan for a (records, payable) pair a caller already holds - the
    signature invoices._hold_plan has always had. Own-cycle records derive
    on the partner's WHOLE own-cycle composition read from the store (a
    record the payout left behind is still part of what the 50% rule
    tests); carried ones on their own cycle's."""
    own_payable = [r for r in payable if own_cycle(r) == cycle]
    carried = [r for r in payable if own_cycle(r) != cycle]
    partner_ids = {r.policy.partner_id for r in records}
    partner_ids.update(r.policy.partner_id for r in payable)
    if len(partner_ids) == 1:
        composition = _composition(cycle, partner_ids.pop())
    else:
        composition = [r for r in records if own_cycle(r) == cycle]
    plan = payout_holds.derive_holds(cycle, composition, own_payable)
    plan.update(carried_plan(carried, {}))
    return plan


def _carried_candidates(cycle, partner_id, batches, closed, lock,
                        has_business):
    """(linked, waiting): the earlier-cycle records already members of this
    cycle's batches, and the ones that WOULD carry into them (rule 3)."""
    base = (models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month__lt=cycle)
            .exclude(status=models.CommissionStatus.REJECTED)
            .select_related('policy', 'policy__partner',
                            'policy__ingestion_batch', 'rate_grid')
            .prefetch_related('reconciliations')
            .order_by('policy__ingestion_batch__cycle_month',
                      'policy__policy_no', 'id'))
    if partner_id is not None:
        base = base.filter(policy__partner_id=partner_id)
    batch_ids = [b.id for b in batches.values()]
    linked = list(base.filter(payout_batch_id__in=batch_ids)) \
        if batch_ids else []

    waiting = []
    if has_business or cycle_has_business(cycle):
        waiting = [
            r for r in base.filter(
                payout_batch__isnull=True, net_payable__isnull=False,
                status__in=models.MONEY_REQUIRED_STATUSES)
            if is_payable(r) and not closed.get(r.policy.partner_id, False)]
    if waiting:
        own_batches = _latest_batches(
            partner_id,
            month__in={r.policy.ingestion_batch.cycle_month for r in waiting},
            partner_id__in={r.policy.partner_id for r in waiting})
        own_closed = _closed_map(own_batches)
        waiting = [
            r for r in waiting
            if own_closed.get((r.policy.ingestion_batch.cycle_month,
                               r.policy.partner_id), False)]
    if lock and waiting:
        # Inside generate_batch's transaction: take the row locks, then
        # re-read the link. A generate of another cycle that committed
        # ahead of us has linked the record; it is no longer ours to take.
        # A real lock on PostgreSQL; a no-op on SQLite, where writes
        # serialise - the conditional link in generate_batch is the belt
        # on both.
        links = dict(models.CommissionRecord.objects.select_for_update()
                     .filter(id__in=[r.id for r in waiting])
                     .values_list('id', 'payout_batch_id'))
        waiting = [r for r in waiting if links.get(r.id, 0) is None]
    return linked, waiting


def sheets(cycle, partner_id=None, lock=False):
    """{partner_id: Sheet} for every partner with something on `cycle`'s
    payout: own-cycle records, or records carried in. ONE derivation for the
    index, the drawer, both documents, generate, stage and the ledger's
    drift map. `partner_id` narrows every read to one partner; `lock` takes
    the carry row locks (generate_batch only)."""
    own_qs = payouts.scope_for_cycle(cycle)
    if partner_id is not None:
        own_qs = own_qs.filter(policy__partner_id=partner_id)
    batches = {pid: b for (_m, pid), b
               in _latest_batches(partner_id, month=cycle).items()}
    closed = _closed_map(batches)

    out = OrderedDict()

    def sheet_for(partner):
        s = out.get(partner.id)
        if s is None:
            s = out[partner.id] = Sheet(
                cycle=cycle, partner=partner, batch=batches.get(partner.id),
                closed=closed.get(partner.id, False))
        return s

    for r in own_qs:
        r._carry_cycle = cycle
        sheet_for(r.policy.partner).own.append(r)

    for s in out.values():
        mine = s.batch.id if s.batch is not None else None
        for r in s.own:
            if not is_payable(r):
                s.held.append(r)
            elif r.payout_batch_id is not None and r.payout_batch_id != mine:
                s.left.append(r)          # rule 1: another batch pays it
            elif s.closed and r.payout_batch_id is None:
                s.left.append(r)          # rule 3: released after the close
            else:
                s.payable.append(r)

    # Own records on the sheet ARE business on it - the exists() read is
    # only needed for a partner (or a cycle) with none of its own.
    linked, waiting = _carried_candidates(cycle, partner_id, batches, closed,
                                          lock, has_business=bool(out))
    for r in linked + waiting:
        r._carry_cycle = r.policy.ingestion_batch.cycle_month
    twins = relisted_map(linked + waiting)
    for r in linked + waiting:
        s = sheet_for(r.policy.partner)
        if not is_payable(r):
            continue        # a member that stopped being payable: drift
        if not s.closed:
            reason = relisted_reason(r, twins)
            if reason is not None:
                s.held_back.append((r, reason))
                continue
        s.carried.append(r)
        s.payable.append(r)

    # The compositions the carried records' own cycles are judged on - one
    # read per carried cycle, shared by every partner carrying from it.
    wanted = {}
    for s in out.values():
        for r in s.carried:
            wanted.setdefault(own_cycle(r), set()).add(s.partner.id)
    for carried_cycle, partner_ids in wanted.items():
        for r in (payouts.scope_for_cycle(carried_cycle)
                  .filter(policy__partner_id__in=partner_ids)):
            r._carry_cycle = carried_cycle
            (out[r.policy.partner_id].compositions
             .setdefault(carried_cycle, []).append(r))
    return out


def sheet(cycle, partner_id, lock=False):
    """One partner's Sheet (an empty one when nothing is on it)."""
    found = sheets(cycle, partner_id=partner_id, lock=lock).get(partner_id)
    if found is not None:
        return found
    partner = models.Partner.objects.filter(pk=partner_id).first()
    batch = _latest_batches(partner_id, month=cycle).get((cycle, partner_id))
    return Sheet(cycle=cycle, partner=partner, batch=batch,
                 closed=is_closed(batch))


# ---------------------------------------------------------------------------
# The words every surface prints
# ---------------------------------------------------------------------------

def carried_label(record):
    """'Carried from July 2026' - ONE source for the row marker on the MIS,
    the drawer, the exports and the audit row."""
    return 'Carried from %s' % cycle_label(own_cycle(record))


def left_reason(record, twins=None):
    """Why an own-cycle payable record is not on its own payout, as the
    sentence the drawer, the Pending Payout report and the dashboard print.
    `twins` is the optional prefetched relisted_map (a caller with many
    records passes it)."""
    if record.payout_batch_id is not None:
        return ('Released after the %s payout closed - paid with the %s '
                'payout.' % (cycle_label(own_cycle(record)),
                             cycle_label(record.payout_batch.month)))
    relisted = relisted_reason(record, twins)
    if relisted is not None:
        return relisted
    return ('Released after the %s payout closed - waiting for the '
            "partner's next payout." % cycle_label(own_cycle(record)))


def waiting_rows(cycle):
    """[(record, net, reason)] for every own-cycle record of `cycle` that is
    payable, in no batch, and whose own payout is closed - the policies
    nothing is paying yet. `net` is what its own month's rules will pay (the
    paid half for a renewal-only partner), None when that plan refuses;
    `reason` is the sentence every surface prints (left_reason). ONE
    derivation for the Pending Payout report and the dashboard."""
    found = sheets(cycle)
    twins = relisted_map([r for s in found.values() for r in s.left
                          if r.payout_batch_id is None])
    out = []
    for s in found.values():
        rows = [r for r in s.left if r.payout_batch_id is None]
        if not rows:
            continue
        try:
            plan = s.left_plan()
        except ValueError:
            plan = None
        for r in rows:
            net = (payout_holds.contribution(r, plan)['net']
                   if plan is not None else None)
            out.append((r, net, left_reason(r, twins)))
    return out


def waiting(cycle):
    """The records of waiting_rows, alone."""
    return [r for r, _net, _why in waiting_rows(cycle)]
