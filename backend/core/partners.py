"""U-5 (omnibus): Partner master read services + the role gates its write
endpoints enforce. The Partners screen (spec screen 10) reads the partner
directory + alias mappings + effective-dated slab provenance; the write side
(alias add/remove, slab assignment) is role-gated here so the server is the
single enforcement point and the UI merely mirrors it.

Read-only helpers here compute NO money and change NO rating. The slab
resolution is surfaced verbatim from partner_slabs.slab_for - an UNRESOLVED
slab shows its exact reason (NO SILENT WRONG PAYOUT: never a borrowed slab).
Real partners are NOT assigned this sprint (synthetic/dev fixtures only - the
Partner Data sheet + the SAAS-at-0% disposition are still owed).
"""
import re
from collections import OrderedDict
from datetime import date

from django.db import transaction

from core import inhouse_entities, models, normalize, partner_slabs

# ---------------------------------------------------------------------------
# Single-source role gates (server-enforced; the frontend nav/actions MIRROR
# these, the server re-enforces every write - a wrong role is a LOUD 403).
#   - alias management is data-cleaning        -> Operations / Finance / Admin
#   - slab assignment steers WHICH grid rates  -> Finance / Admin (tighter)
# ---------------------------------------------------------------------------
PARTNER_EDIT_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                      models.Role.ADMIN)
SLAB_ASSIGN_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_edit_partners(user):
    """True if `user` may add/remove partner aliases."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in PARTNER_EDIT_ROLES)


def can_assign_slab(user):
    """True if `user` may assign a partner slab (rating-config sensitive)."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in SLAB_ASSIGN_ROLES)


# PARTNER-PAYABLE-SCREEN: stopping (or restarting) a partner's payout is a
# money decision, so it sits with the money tier - the same roles as a slab.
PAYABILITY_ROLES = SLAB_ASSIGN_ROLES


def can_set_payable(user):
    """True if `user` may switch a partner payable or non-payable."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in PAYABILITY_ROLES)


def slab_provenance(partner, as_of=None):
    """The partner's slab resolution as of `as_of` (default today) as a plain
    dict: the resolved slab + its SOURCE (assignment vs legacy FK) + the exact
    reason when it does NOT resolve. Surfaced verbatim to the UI so a partner
    with no usable slab reads a clear reason, never a silently borrowed one."""
    on = as_of or date.today()
    res = partner_slabs.slab_for(partner, on)
    return {
        'slab_code': res.slab.code if res.slab else None,
        'slab_label': res.slab.label if res.slab else None,
        'source': res.source,
        'reason': res.reason,
        'as_of': str(on),
    }


# ---------------------------------------------------------------------------
# Write services (U-5 increment 3). Alias add/remove is audited here (the
# AuditLog row IS the version history - U-2 pattern); slab assignment goes
# through partner_slabs.assign_slab (already audited). GAP-S2f (mirrors
# GAP-S1f): reject at ENTRY an alias whose normalised key collides with a
# canonical partner name or an existing alias - resolve_partner matches the
# canonical key FIRST, so such an alias would be dead/ambiguous. A typo must
# fail LOUDLY here, never silently never-match (or worse, mis-route) at import.
# ---------------------------------------------------------------------------

def add_alias(partner, raw_name, actor=None):
    """Add one raw-spelling alias for `partner`, audited. Raises ValueError
    (surfaced as a LOUD 400) on an empty, COLLIDING or IN-HOUSE spelling."""
    raw = (raw_name or '').strip()
    if not raw:
        raise ValueError('An alias spelling is required.')
    key = normalize.normalize_name(raw)
    if not key:
        raise ValueError('That spelling normalises to an empty key - it cannot '
                         'be an alias.')
    # W-3: an ALIAS is the same hole as a create, and quieter - mapping an
    # in-house spelling onto ANY partner makes the client's own direct
    # business payable to that partner, with no new master row to notice.
    if inhouse_entities.is_in_house(raw):
        raise ValueError(inhouse_entities.refusal_reason(raw, act='map'))
    # GAP-S2f (a): collides with a canonical partner name (which wins at resolve).
    canon = models.Partner.objects.filter(normalized_key=key).first()
    if canon is not None:
        raise ValueError(
            'That spelling already resolves to the canonical partner %r - a '
            'duplicate alias would be dead (the canonical name matches first) '
            'or ambiguous. Aliases are only for DIFFERENT spellings.'
            % canon.name)
    # GAP-S2f (b): collides with an existing alias (DB-unique; surfaced cleanly).
    existing = (models.PartnerAlias.objects.filter(normalized_key=key)
                .select_related('partner').first())
    if existing is not None:
        raise ValueError('That spelling is already an alias of %r.'
                         % existing.partner.name)
    alias = models.PartnerAlias.objects.create(partner=partner, raw_name=raw)
    models.AuditLog.objects.create(
        actor=actor, action='partner_alias_added',
        entity_type='PartnerAlias', entity_id=str(alias.pk),
        before_values=None,
        after_values={'partner_id': partner.pk, 'partner': partner.name,
                      'raw_name': raw, 'normalized_key': key})
    return alias


def remove_alias(alias, actor=None):
    """Remove an alias, audited (the before-snapshot in the AuditLog IS the
    history, so removal is honest + reversible by re-adding - no orphan
    soft-archived row blocks a future re-add). Returns the deleted pk."""
    before = {'partner_id': alias.partner_id, 'partner': alias.partner.name,
              'raw_name': alias.raw_name, 'normalized_key': alias.normalized_key}
    pk = alias.pk
    alias.delete()
    models.AuditLog.objects.create(
        actor=actor, action='partner_alias_removed',
        entity_type='PartnerAlias', entity_id=str(pk),
        before_values=before, after_values=None)
    return pk


# ---------------------------------------------------------------------------
# The COMMERCIAL field validators - ONE copy, used by both write routes
# ---------------------------------------------------------------------------
# These five fields decide money and documents: partner_type SELECTS the rate
# grid, gst_registered / tds_basis steer the payout tax lines, and state_code /
# gstin decide what the outbound advice prints. create_partner refuses a bad
# one at ENTRY; the correction route (slice 4) refuses the SAME values the SAME
# way because it calls the SAME function - a second copy would be exactly the
# parallel list this codebase's full-chain rule exists to prevent.

def _validate_partner_type(value):
    value = str(value).strip()
    if value not in models.PartnerType.values:
        raise ValueError('Unknown partner_type %r - expected one of: %s.'
                         % (value, ', '.join(models.PartnerType.values)))
    return value


def _validate_gst_registered(value):
    if not isinstance(value, bool):
        # 'yes'/1 is never guessed into a boolean - GST steers whether the
        # payout re-adds GST (engine G1). The vendor_sync discipline.
        raise ValueError('gst_registered must be a boolean (true/false), '
                         'got %r.' % (value,))
    return value


def _validate_tds_basis(value):
    value = str(value).strip()
    if value not in models.TdsBasis.values:
        raise ValueError('Unknown tds_basis %r - expected one of: %s.'
                         % (value, ', '.join(models.TdsBasis.values)))
    return value


def _validate_state_code(value):
    value = str(value or '').strip()
    if value and value not in models.IndianState.values:
        raise ValueError(
            'Unknown state_code %r - expected a statutory GST state code '
            '(models.IndianState), or blank for "not on record".' % value)
    return value


def _validate_gstin(value):
    value = str(value or '').strip()
    if len(value) > 15:
        raise ValueError('gstin is longer than 15 characters - a GSTIN is '
                         'exactly 15. Not truncating a tax identifier.')
    return value


# PARTNER-DOC-FMT-1 (finance, 2026-10-08: the partner document must carry
# "GST details, PAN, Partner's registered/address details"). Two more master
# fields, presentation only - they decide what a document PRINTS, never what
# it pays - corrected through the same audited route as the GSTIN.
PAN_SHAPE = re.compile(r'^[A-Z]{5}[0-9]{4}[A-Z]$')
ADDRESS_MAX = 500


def _validate_pan(value):
    """'' (not on record) or a PAN in its own shape: five letters, four
    digits, one letter. Upper-cased; anything else is a LOUD refusal - a
    tax identifier is never stored half-right."""
    value = str(value or '').strip().upper()
    if value and not PAN_SHAPE.match(value):
        raise ValueError(
            'pan %r is not a PAN - it is ten characters: five letters, four '
            'digits, one letter (for example ABCDE1234F). Leave it blank if '
            'it is not known.' % value)
    return value


def _validate_registered_address(value):
    """'' or the address on one line (line breaks become ', '), at most
    ADDRESS_MAX characters - never truncated."""
    if isinstance(value, (bool, list, dict, tuple)):
        raise ValueError('registered_address must be text.')
    parts = [' '.join(p.split()) for p in str(value or '').splitlines()]
    text = ', '.join(p for p in parts if p)
    if any(ord(ch) < 32 for ch in text):
        raise ValueError('registered_address must not contain control '
                         'characters.')
    if len(text) > ADDRESS_MAX:
        raise ValueError('registered_address is longer than %d characters '
                         '(got %d). Not truncating an address.'
                         % (ADDRESS_MAX, len(text)))
    return text


# PARTNER-FIX-1 (2026-10-26): the partner code is the vendor portal's short
# code - letters and digits ("HOOG", "BSFIN": all 93 codes on the portal that
# day). Typed WITH its brackets, copied from a "Name (CODE)" spelling, it
# matches nothing: the portal pull matches on the code and would mint a
# second partner, and "Name (CODE)" rows never resolve by it. Hosted had
# three such codes within the hour the Create partner screen was used for
# them. Refused at entry, naming the code it should have been.
_CODE_NOISE = re.compile(r'[\s()\[\]{}]')
CODE_MAX = 50


def _validate_partner_code(value):
    """None (no code) or the code alone: no brackets, no spaces, at most
    CODE_MAX characters. A LOUD refusal otherwise, with the bare code."""
    code = str(value or '').strip()
    if not code:
        return None
    if _CODE_NOISE.search(code):
        bare = _CODE_NOISE.sub('', code)
        raise ValueError(
            'partner_code %r has brackets or spaces in it - type the code '
            'alone%s.' % (code, (', for example %r' % bare) if bare else ''))
    if len(code) > CODE_MAX:
        raise ValueError('partner_code is longer than %d characters.'
                         % CODE_MAX)
    return code


def _code_holder(code, exclude_pk=None):
    """The partner already carrying `code`, compared case-insensitively
    (the "Name (CODE)" resolver reads codes that way), or None."""
    qs = models.Partner.objects.filter(partner_code__iexact=code)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs.first()


# PARTNER-FIX-1: the LOOK-ALIKE check. Exact-key collisions were already
# refused; a spelling that differs only in the company suffix ("Pvt Ltd" vs
# "Private Limited") or in a trailing "(CODE)" was not, and on hosted the
# Create partner button minted "Ezymoneydeals Capital Pvt Ltd" beside the
# existing "Ezymoneydeals Capital Private Limited" (code EZYMONEY). The check
# REFUSES unless the person says it is a different partner (confirm_new) -
# two partners with one stem is possible, so it is a question, never a block.
_TRAILING_CODE = re.compile(r'\s*\([^()]*\)\s*$')
_PUNCT = re.compile(r'[.,&/\-]+')
_SUFFIX = {'pvt': 'private', 'ltd': 'limited', 'co': 'company',
           'corp': 'corporation', 'llp.': 'llp'}


def lookalike_key(name):
    """normalize_name with the company suffix spelled out, punctuation and
    a trailing "(CODE)" dropped: 'Ezymoneydeals Capital Pvt. Ltd' and
    'Ezymoneydeals Capital Private Limited' share one key."""
    text = _TRAILING_CODE.sub('', normalize.normalize_name(name))
    words = _PUNCT.sub(' ', text).split()
    return ' '.join(_SUFFIX.get(w, w) for w in words)


def find_lookalike(name, exclude_pk=None):
    """The existing partner `name` looks like, or None: the same look-alike
    key as its canonical name or one of its aliases, or - for a
    "Name (CODE)" spelling - the partner that carries CODE."""
    key = lookalike_key(name)
    if not key:
        return None
    m = _TRAILING_CODE.search(normalize.normalize_name(name))
    if m:
        bracket = m.group(0).strip()[1:-1].strip()
        holder = _code_holder(bracket, exclude_pk) if bracket else None
        if holder is not None:
            return holder
    partners_qs = models.Partner.objects.all()
    if exclude_pk is not None:
        partners_qs = partners_qs.exclude(pk=exclude_pk)
    for p in partners_qs.only('pk', 'name', 'partner_code'):
        if lookalike_key(p.name) == key:
            return p
    aliases = (models.PartnerAlias.objects.select_related('partner'))
    if exclude_pk is not None:
        aliases = aliases.exclude(partner_id=exclude_pk)
    for a in aliases:
        if lookalike_key(a.raw_name) == key:
            return a.partner
    return None


def lookalike_sentence(name, like):
    """The one sentence every look-alike refusal and warning uses."""
    return ('%r looks like %r%s, already in Concord. If it is the same '
            'partner, use Map to existing instead of creating a second one.'
            % (name, like.name,
               (' (code %s)' % like.partner_code) if like.partner_code
               else ''))


def create_partner(payload, actor=None):
    """Create a canonical Partner from a plain dict, audited - the master-
    onboarding route (docs/SPRINT_MASTER_ONBOARDING_PLAN.md task 2).

    THE REFUSAL IS THE POINT: the three money fields a Partner cannot exist
    without (vendor_sync.REQUIRED_FOR_CREATE - the SAME single source that
    commit-blocks a NEW vendor-sync partner) are MANDATORY, with no default
    and no inference from the name. partner_type SELECTS the rate grid and
    gst_registered / tds_basis steer the payout tax lines, so a guessed
    value here is a wrong payout for every policy this partner ever writes.
    Every violation is a LOUD ValueError (-> 400) BEFORE any write.
    """
    # Function-local on purpose: vendor_sync imports partners at module
    # level (alias-add at commit), so a top-level import here would cycle.
    # The tuple stays vendor_sync's - never a drifting copy (WiringTests
    # pins that this module does not redeclare it).
    from core.vendor_sync import REQUIRED_FOR_CREATE

    payload = payload or {}
    name = str(payload.get('name') or '').strip()
    if not name:
        raise ValueError('name is required - the canonical partner name.')
    key = normalize.normalize_name(name)
    if not key:
        raise ValueError('That name normalises to an empty key - it cannot '
                         'be a partner name.')

    # W-3: BeyondSure's own direct business is booked in the closure file
    # and paid NO commission. Creating it as a partner attaches a slab and
    # mints referral payouts on the client's own book - the largest single
    # blocked name in the July book, on the exact screen that invites the
    # operator to create a master. Refused BEFORE any other validation so a
    # missing money field never masks the real objection.
    if inhouse_entities.is_in_house(name):
        raise ValueError(inhouse_entities.refusal_reason(name))

    # `False in (None, '')` is False, so an explicit gst_registered=False
    # (a non-GST partner) correctly counts as PRESENT, never as missing.
    missing = [f for f in REQUIRED_FOR_CREATE
               if payload.get(f) in (None, '')]
    if missing:
        raise ValueError(
            'Missing required field(s): %s. A partner cannot be created '
            'without them - partner_type selects the rate grid, and '
            'gst_registered / tds_basis steer the payout tax lines. No '
            'default is applied and nothing is inferred from the name.'
            % ', '.join(missing))

    partner_type = _validate_partner_type(payload['partner_type'])
    gst_registered = _validate_gst_registered(payload['gst_registered'])
    tds_basis = _validate_tds_basis(payload['tds_basis'])

    # GAP-S2f discipline, same as the aliases: a name colliding with an
    # existing canonical name or alias must fail LOUDLY at entry, never
    # mint a second identity for the same spelling.
    canon = models.Partner.objects.filter(normalized_key=key).first()
    if canon is not None:
        raise ValueError('A partner with that name already exists: %r.'
                         % canon.name)
    existing = (models.PartnerAlias.objects.filter(normalized_key=key)
                .select_related('partner').first())
    if existing is not None:
        raise ValueError('That name is already an alias of %r - map rows to '
                         'that partner instead of creating a duplicate.'
                         % existing.partner.name)

    code = _validate_partner_code(payload.get('partner_code'))
    if code is not None:
        holder = _code_holder(code)
        if holder is not None:
            raise ValueError('partner_code %r is already assigned to %r.'
                             % (code, holder.name))

    # PARTNER-FIX-1: a look-alike of an existing partner is refused unless
    # the person has said it is a different one (confirm_new: True, a real
    # boolean - never a truthy string).
    if payload.get('confirm_new') is not True:
        like = find_lookalike(name)
        if like is not None:
            raise ValueError(lookalike_sentence(name, like))

    state_code = _validate_state_code(payload.get('state_code'))
    gstin = _validate_gstin(payload.get('gstin'))

    partner = models.Partner.objects.create(
        name=name,
        partner_code=code,
        partner_type=partner_type,
        gst_registered=gst_registered,
        tds_basis=tds_basis,
        state_code=state_code,
        gstin=gstin,
        rm=str(payload.get('rm') or '').strip()[:200])
    models.AuditLog.objects.create(
        actor=actor, action='partner_created',
        entity_type='Partner', entity_id=str(partner.pk),
        before_values=None,
        after_values={'name': name, 'partner_code': code,
                      'partner_type': partner_type,
                      'gst_registered': gst_registered,
                      'tds_basis': tds_basis, 'state_code': state_code,
                      'gstin': gstin})
    return partner


# ---------------------------------------------------------------------------
# The COMMERCIAL CORRECTION route (SPRINT_PAYOUT_GUARDS slice 4)
# ---------------------------------------------------------------------------
# There was NO sanctioned way to correct an existing partner's commercial
# fields. An audit finding said "the only edit route is the bare admin, ungated
# and unaudited"; s87 read that as LOCK THE ADMIN when it meant THERE IS ONE
# ROUTE AND IT IS THE WRONG ONE. The back door closed and no front door opened,
# while vendor_sync stays additive-only BY DESIGN (a changed value is a CONFLICT
# it deliberately never applies) - so a confirmed client correction had nowhere
# to go. This is the front door: role-gated, validated at entry by the SAME
# validators create_partner uses, and AUDITED with before -> after, which is the
# whole point (the admin route it replaces wrote nothing).

# The correctable set, in display order. Each maps to its validator - the ONE
# copy create_partner also calls. Identity fields are deliberately ABSENT:
# `name` carries alias / de-dup consequences (a rename re-points every raw
# spelling that resolved through it) and `partner_code` is the vendor master's
# key, which vendor_sync fills additively and never rewrites. Neither is a
# commercial correction, and pretending otherwise here would hide a much larger
# decision behind a small-looking edit.
COMMERCIAL_FIELDS = OrderedDict((
    ('partner_type', _validate_partner_type),
    ('gst_registered', _validate_gst_registered),
    ('tds_basis', _validate_tds_basis),
    ('state_code', _validate_state_code),
    ('gstin', _validate_gstin),
    ('pan', _validate_pan),
    ('registered_address', _validate_registered_address),
))

# The fields that steer MONEY the engine already computed (as opposed to what a
# document prints). Changing one of these does NOT reach records that are
# already calculated - the batch would pay the OLD rate while the advice prints
# the NEW label - so a correction to one of them returns a recompute warning.
# state_code / gstin are presentation only and deliberately do not warn: a false
# alarm on a document field teaches people to ignore the real one.
MONEY_STEERING_FIELDS = ('partner_type', 'gst_registered', 'tds_basis')

CORRECTION_AUDIT_ACTION = 'partner_commercials_updated'


def _recompute_warning(partner, changed):
    """The honest note a money-steering correction carries: which cycles hold
    figures that were computed under the OLD value and therefore no longer
    match the master.

    It WARNS and does not refuse, and it does not recompute: re-deriving a
    blessed figure is a money-path act with its own sign-off (seam (a)), and
    silently leaving the operator to discover the mismatch is exactly the class
    of gap this sprint is closing. Returns None when nothing is affected."""
    if not any(f in changed for f in MONEY_STEERING_FIELDS):
        return None
    rows = (models.CommissionRecord.objects
            .filter(policy__partner=partner,
                    status__in=models.MONEY_REQUIRED_STATUSES)
            .values_list('policy__ingestion_batch__cycle_month', flat=True))
    months = sorted({m for m in rows if m is not None})
    count = len(rows)
    if not count:
        return None
    return (
        '%d commission record(s) for this partner were already computed under '
        'the previous value%s and were NOT re-derived by this correction - the '
        'stored figures still carry the old basis while the master and the '
        'documents now show the new one. Re-run the calculation for those '
        'cycles (or correct the records through the approval chain) before '
        'they are paid.'
        % (count,
           (' (cycles: %s)' % ', '.join(m.strftime('%Y-%m') for m in months))
           if months else ''))


@transaction.atomic
def update_partner_commercials(partner, changes, actor=None):
    """Correct an existing partner's commercial fields, audited.

    `changes` is a {field: value} dict over COMMERCIAL_FIELDS. Every violation
    is a LOUD ValueError (-> 400) BEFORE anything is written: an unknown field
    (named, with the allowed set), an unknown enum member (named, with the
    valid members), a non-boolean GST token (never coerced), a bad state code,
    an over-long GSTIN (never truncated).

    A field set to the value it already holds is NOT a change: it is dropped,
    and a call that changes nothing writes NO audit row (the users.set_active
    precedent - a no-op must not manufacture compliance noise).

    Returns {'partner', 'changed', 'recompute_warning'} where `changed` maps
    each genuinely-changed field to {'from', 'to'}."""
    if not changes or not isinstance(changes, dict):
        raise ValueError(
            'Nothing to correct - supply at least one of: %s.'
            % ', '.join(COMMERCIAL_FIELDS))
    unknown = [f for f in changes if f not in COMMERCIAL_FIELDS]
    if unknown:
        raise ValueError(
            'Not correctable through this route: %s. The correctable fields '
            'are: %s. A partner NAME or partner_code is an identity change '
            'with alias and de-duplication consequences, not a commercial '
            'correction - it is deliberately not offered here.'
            % (', '.join(sorted(unknown)), ', '.join(COMMERCIAL_FIELDS)))

    # Validate EVERYTHING before touching the instance, so a second bad field
    # cannot leave the first one half-applied in memory.
    validated = {}
    for field, validator in COMMERCIAL_FIELDS.items():
        if field in changes:
            validated[field] = validator(changes[field])

    changed = {}
    for field, value in validated.items():
        old = getattr(partner, field)
        if old == value:
            continue                       # a no-op is not a correction
        changed[field] = {'from': old, 'to': value}
        setattr(partner, field, value)

    if not changed:
        return {'partner': partner, 'changed': {}, 'recompute_warning': None}

    # updated_at is auto_now on Partner - it must be in update_fields or the
    # timestamp silently stops tracking corrections.
    partner.save(update_fields=list(changed) + ['updated_at'])
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=CORRECTION_AUDIT_ACTION,
        entity_type='Partner', entity_id=str(partner.pk),
        before_values={f: c['from'] for f, c in changed.items()},
        after_values={f: c['to'] for f, c in changed.items()})
    return {
        'partner': partner,
        'changed': changed,
        'recompute_warning': _recompute_warning(partner, changed),
    }


# ---------------------------------------------------------------------------
# CANONICAL RENAME (s97) - the identity change update_partner_commercials
# deliberately refuses, given the one safe shape it actually has
# ---------------------------------------------------------------------------
# WHY IT EXISTS NOW. Pooja settled a canonical spelling on 2026-08-12: "Yes
# all are same. we will go with 'Kalpavruksh Financial Services (GM Finance)'"
# - and the platform had NO route to apply it. update_partner_commercials
# refuses a name change by design ("an identity change with alias and
# de-duplication consequences"), which is right, and left the answer
# unappliable except by hand in a shell.
#
# WHAT MAKES IT SAFE, and it is the whole design: the OLD name becomes an
# ALIAS in the same transaction. Every policy, alias map and vendor row that
# ever carried the old spelling still resolves to this same partner
# afterwards - a rename adds a spelling, it never retires one. Without that
# clause a rename would silently start HOLDing every future row spelled the
# old way, which is exactly the failure the refusal was protecting against.

RENAME_AUDIT_ACTION = 'partner_renamed'


@transaction.atomic
def rename_partner(partner, new_name, actor=None, note=''):
    """Change a partner's CANONICAL name, keeping the old spelling as an
    alias, audited. Returns {'partner', 'from', 'to', 'alias'}.

    LOUD refusals, each before anything is written:
      - an empty name, or one normalising to an empty key;
      - a name that is (or normalises to) ANOTHER partner's canonical name -
        that is a MERGE, which moves money between books and is deliberately
        not this function;
      - a name that is already an alias of a DIFFERENT partner;
      - an IN-HOUSE spelling (W-3): renaming a payable partner INTO one of
        BeyondSure's own entity names would make the client's own direct
        business payable, the same hole add_alias/create_partner refuse.

    A rename to the identical name is a no-op: nothing written, no audit row
    (the users.set_active / update_partner_commercials precedent)."""
    new_name = (new_name or '').strip()
    if not new_name:
        raise ValueError('A new partner name is required.')
    key = normalize.normalize_name(new_name)
    if not key:
        raise ValueError('That name normalises to an empty key - it cannot be '
                         'a canonical partner name.')
    old_name = partner.name
    if key == normalize.normalize_name(old_name) and new_name == old_name:
        return {'partner': partner, 'from': old_name, 'to': old_name,
                'alias': None}
    if inhouse_entities.is_in_house(new_name):
        raise ValueError(inhouse_entities.refusal_reason(new_name,
                                                         act='rename to'))
    clash = (models.Partner.objects.filter(normalized_key=key)
             .exclude(pk=partner.pk).first())
    if clash is not None:
        raise ValueError(
            'Partner %r (id %s) already holds that name. Renaming this one '
            'onto it would be a MERGE - two books becoming one - which moves '
            'money between partners and is not what a rename does. Merge is a '
            'separate, deliberate act.' % (clash.name, clash.pk))
    foreign_alias = (models.PartnerAlias.objects
                     .filter(normalized_key=key)
                     .exclude(partner=partner)
                     .select_related('partner').first())
    if foreign_alias is not None:
        raise ValueError(
            'That spelling is already an alias of %r - taking it as this '
            'partner\'s canonical name would make one spelling resolve to '
            'two partners.' % foreign_alias.partner.name)

    partner.name = new_name
    partner.save(update_fields=['name', 'normalized_key', 'updated_at'])

    # The old spelling survives as an alias, so nothing that ever carried it
    # starts holding. It may already exist (a rename back and forth), and the
    # new canonical may have BEEN the alias we are now shadowing - both are
    # handled rather than raising.
    models.PartnerAlias.objects.filter(
        partner=partner, normalized_key=key).delete()
    alias = None
    old_key = normalize.normalize_name(old_name)
    if old_key and not models.PartnerAlias.objects.filter(
            normalized_key=old_key).exists():
        alias = models.PartnerAlias.objects.create(
            partner=partner, raw_name=old_name)

    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=RENAME_AUDIT_ACTION,
        entity_type='Partner', entity_id=str(partner.pk),
        before_values={'name': old_name},
        after_values={'name': new_name,
                      'old_name_kept_as_alias': alias is not None,
                      'note': (note or '')[:200]})
    return {'partner': partner, 'from': old_name, 'to': new_name,
            'alias': alias}


# ---------------------------------------------------------------------------
# PARTNER-FIX-1 (2026-10-26) - put a messy partner right ON THE SCREEN
# ---------------------------------------------------------------------------
# Hosted, 2026-10-26: the Create partner button was used for the September
# file's new names and left three codes typed with their brackets, a partner
# created twice (with and without "(HOOG)"), and one created beside an
# existing partner. There was no screen route to fix any of it - a name or
# code change and a merge were shell acts. These two are the screen routes,
# each with the refusals that keep money where it belongs.

CODE_AUDIT_ACTION = 'partner_code_changed'


@transaction.atomic
def set_partner_identity(partner, name=None, partner_code=None,
                         actor=None, note=''):
    """Change a partner's canonical name and/or code, audited. `name` None
    leaves the name; `partner_code` None leaves the code and '' clears it.

    The name goes through rename_partner (the old spelling stays an alias,
    so nothing that resolved through it starts holding). The code is the
    code alone (_validate_partner_code) and may not be another partner's.
    Returns {'partner', 'renamed', 'code_changed'}."""
    renamed = None
    if name is not None and str(name).strip() != partner.name:
        renamed = rename_partner(partner, name, actor=actor, note=note)
    code_changed = None
    if partner_code is not None:
        code = _validate_partner_code(partner_code)
        if code is not None:
            holder = _code_holder(code, exclude_pk=partner.pk)
            if holder is not None:
                raise ValueError('partner_code %r is already %r\'s. A code '
                                 'names one partner.' % (code, holder.name))
        if code != partner.partner_code:
            code_changed = {'from': partner.partner_code, 'to': code}
            partner.partner_code = code
            partner.save(update_fields=['partner_code', 'updated_at'])
            models.AuditLog.objects.create(
                actor=actor if getattr(actor, 'pk', None) else None,
                action=CODE_AUDIT_ACTION,
                entity_type='Partner', entity_id=str(partner.pk),
                before_values={'partner_code': code_changed['from']},
                after_values={'partner_code': code, 'partner': partner.name,
                              'note': (note or '')[:200]})
    return {'partner': partner, 'renamed': renamed,
            'code_changed': code_changed}


# THE MERGE. Two partner rows for one partner: everything on the duplicate
# moves to the partner kept, the duplicate's name becomes an alias of it,
# and the duplicate goes. It is offered ONLY while nothing has been done with
# money on the duplicate - before any calculation, approval, payout,
# recovery or adjustment - because after that a merge would move figures
# someone has seen between two books. Then it is refused, naming why.
MERGE_AUDIT_ACTION = 'partner_merged'

# What a merge carries across. Every OTHER relation to Partner refuses the
# merge while it holds anything - including any relation added later, so a
# new model can never be silently orphaned or deleted by a merge.
_MERGE_MOVES = ('policies', 'aliases', 'ingestion_rows', 'vendor_rows')
_MERGE_BLOCKER_WORDS = {
    'payout_batches': 'payout batch(es)',
    'recoveries': 'recovery(ies)',
    'adjustment_tickets': 'adjustment request(s)',
    'adjustments': 'adjustment(s)',
    'portal_users': 'partner portal login(s)',
    'documents': 'document(s)',
    # MERGE-SLAB-1 (2026-10-26): only a LIVE slab assignment blocks - an
    # archived one is history and goes into the merge's audit record. The
    # old wording sent the user to a remove button that does not exist.
    'slab_assignments': 'active slab assignment(s). The partner kept decides '
                        'the slab after a merge, so this one would be lost - '
                        'and there is no button to remove it on the screen. '
                        'Ask Tanish to clear it, then merge',
}
# Relations whose ARCHIVED rows do not block a merge (they are deleted with
# the duplicate and listed in the audit snapshot).
_MERGE_ARCHIVED_OK = {'slab_assignments'}


def merge_blockers(dup, keep):
    """Every reason `dup` cannot be merged into `keep`, in full."""
    if keep is None:
        return ['Choose the partner to keep.']
    if dup.pk == keep.pk:
        return ['A partner cannot be merged into itself.']
    found = []
    for p, label in ((dup, 'merged'), (keep, 'kept')):
        if not p.is_payable or inhouse_entities.is_in_house(p.name):
            found.append('%r is not paid (in-house or payouts stopped) - a '
                         'merge would change whose business earns. Restart '
                         'its payouts first if the partner %s really is '
                         'paid.' % (p.name, label))
    records = (models.CommissionRecord.objects
               .filter(policy__partner=dup).count())
    if records:
        found.append('commission was already calculated on %d of its '
                     'polic(ies) - moving them would move figures someone '
                     'may have seen.' % records)
    approvals = models.Approval.objects.filter(policy__partner=dup).count()
    if approvals:
        found.append('%d approval decision(s) are recorded on its policies.'
                     % approvals)
    for rel in models.Partner._meta.related_objects:
        accessor = rel.get_accessor_name()
        if accessor in _MERGE_MOVES:
            continue
        qs = rel.related_model.objects.filter(**{rel.field.name: dup})
        if accessor in _MERGE_ARCHIVED_OK:
            qs = qs.filter(is_archived=False)
        n = qs.count()
        if n:
            found.append('it has %d %s.' % (
                n, _MERGE_BLOCKER_WORDS.get(
                    accessor, '%s row(s)' % rel.related_model.__name__)))
    return found


def merge_plan(dup, keep):
    """What a merge would do - a READ the screen shows before the button."""
    differences = {}
    if keep is not None:
        for field in MONEY_STEERING_FIELDS:
            a, b = getattr(dup, field), getattr(keep, field)
            if a != b:
                differences[field] = {'merged': a, 'kept': b}
    return {
        'merged': {'id': dup.pk, 'name': dup.name,
                   'partner_code': dup.partner_code},
        'kept': ({'id': keep.pk, 'name': keep.name,
                  'partner_code': keep.partner_code} if keep else None),
        'moves': {
            'staged_rows': models.IngestionRow.objects.filter(
                resolved_partner=dup).count(),
            'policies': dup.policies.count(),
            'aliases': dup.aliases.count(),
        },
        'differences': differences,
        'blockers': merge_blockers(dup, keep),
    }


@transaction.atomic
def merge_partner(dup, keep, actor=None, note=''):
    """Merge partner `dup` into `keep`, audited; `dup` is deleted. Raises
    ValueError - nothing written - when any blocker fires. Returns the
    audit snapshot."""
    dup = models.Partner.objects.select_for_update().get(pk=dup.pk)
    keep = models.Partner.objects.select_for_update().get(pk=keep.pk)
    found = merge_blockers(dup, keep)
    if found:
        raise ValueError('Not merged - %s' % ' '.join(found))
    plan = merge_plan(dup, keep)
    policy_numbers = list(dup.policies.values_list('policy_no', flat=True))

    dup.policies.update(partner=keep)
    models.IngestionRow.objects.filter(resolved_partner=dup).update(
        resolved_partner=keep)
    models.VendorRow.objects.filter(matched_partner=dup).update(
        matched_partner=keep)
    keep_key = keep.normalized_key
    moved_aliases = []
    for alias in list(dup.aliases.all()):
        if alias.normalized_key == keep_key:
            alias.delete()
            continue
        alias.partner = keep
        alias.save(update_fields=['partner'])
        moved_aliases.append(alias.raw_name)

    before = {
        'merged_id': dup.pk, 'merged_name': dup.name,
        'merged_code': dup.partner_code,
        'merged_partner_type': dup.partner_type,
        'merged_gst_registered': dup.gst_registered,
        'merged_tds_basis': dup.tds_basis,
        'kept_id': keep.pk, 'kept_name': keep.name,
        'moves': plan['moves'], 'differences': plan['differences'],
        'policy_numbers': policy_numbers, 'aliases_moved': moved_aliases,
        'archived_slab_assignments': [
            {'slab': a.slab.code, 'effective_month': str(a.effective_month),
             'note': a.note}
            for a in dup.slab_assignments.select_related('slab')],
    }
    # Only archived assignments can be left here (live ones blocked above).
    dup.slab_assignments.all().delete()
    dup_name = dup.name
    dup_pk = dup.pk
    dup.delete()
    # The duplicate's own spelling now resolves to the partner kept.
    alias = None
    dup_key = normalize.normalize_name(dup_name)
    if (dup_key and dup_key != keep_key
            and not models.PartnerAlias.objects.filter(
                normalized_key=dup_key).exists()):
        alias = models.PartnerAlias.objects.create(partner=keep,
                                                   raw_name=dup_name)
    before['merged_name_kept_as_alias'] = alias is not None
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=MERGE_AUDIT_ACTION,
        entity_type='Partner', entity_id=str(dup_pk),
        before_values=before,
        after_values={'kept_id': keep.pk, 'kept_name': keep.name,
                      'note': (note or '')[:200]})
    return before


# ---------------------------------------------------------------------------
# THE PAYABILITY SWITCH (s91)
# ---------------------------------------------------------------------------
# THE HOLE THIS CLOSES. core.inhouse_entities stops an in-house name being
# CREATED or ALIASED. It cannot touch a row that already exists - and one
# does: master partner id=9 'BeyondSure Private Limited' (code SIBL) sits in
# the master as an ordinary payable partner with 18 consolidated June
# policies, while mail item 14 says it earns no referral. Nothing objected to
# a calc run computing commission on the client's own book.
#
# WHY A FLAG AND NOT A DELETE. Those 18 policies are REAL SOURCE DATA. They
# must keep ingesting, keep reporting, and keep reconciling against the
# insurer statement - they simply must not earn. Deleting the partner would
# destroy the policies (or orphan them) to express "do not pay", which is the
# wrong tool, is irreversible, and loses the reason.
#
# WHY THIS SHAPE. Tanish's ask was explicitly for the option that is
# TRACEABLE and REVERSIBLE:
#   - traceable: one audited AuditLog row per flip, both directions, with
#     before -> after and the stated reason; the DB CheckConstraint makes an
#     unexplained non-payable partner unstorable;
#   - reversible: flipping back is the same call with is_payable=True. No
#     data was destroyed, so nothing has to be reconstructed.
#
# WHERE IT BITES, and why there: calc_runs.classify (the MINT point - it
# guards the dry-run preview and the locked write-time re-check from one
# source) and invoices.generate_batch (the PAY point). Both refuse; neither
# fabricates a zero. Reporting and reconciliation are deliberately NOT gated -
# the rows must stay visible, or "not paid" becomes "disappeared".

PAYABILITY_AUDIT_ACTION = 'partner_payable_changed'


def _payability_exposure(partner):
    """What money ALREADY exists for a partner being switched off. Switching
    off does not retract anything that was computed or paid before - saying so
    is the difference between a guard and a false sense of safety. Returns a
    warning string, or None when there is nothing to warn about."""
    records = models.CommissionRecord.objects.filter(policy__partner=partner)
    total = records.count()
    if not total:
        return None
    priced = records.filter(
        status__in=models.MONEY_REQUIRED_STATUSES).count()
    batched = records.exclude(payout_batch=None).count()
    return (
        'This partner already has %d commission record(s) (%d carrying a '
        'computed figure, %d attached to a payout batch). Switching it off '
        'stops FUTURE calculation and payout generation; it does NOT retract '
        'or recompute what already exists. Review those records before the '
        'cycle is paid.' % (total, priced, batched))


@transaction.atomic
def set_payable(partner, is_payable, reason='', actor=None):
    """Switch a partner's payability on or off, audited. Reversible.

    LOUD ValueError (-> 400) BEFORE any write when switching OFF without a
    reason: a partner that silently stops earning with no stated cause is
    indistinguishable from a bug, and the skip/refusal messages quote this
    text verbatim to whoever finds the held rows.

    A no-op (already in the requested state, same reason) writes NOTHING - no
    row, no audit - mirroring update_partner_commercials and users.set_active.

    Returns {'partner', 'changed', 'warning'}."""
    is_payable = bool(is_payable)
    reason = (reason or '').strip()

    if not is_payable and not reason:
        raise ValueError(
            'A reason is REQUIRED to mark a partner non-payable. Whoever '
            'later finds this partner\'s rows skipped needs to know why '
            'without reading a commit log - the skip and refusal messages '
            'quote it verbatim. (Switching a partner back ON needs no '
            'reason; the reason is cleared.)')
    if len(reason) > 300:
        raise ValueError(
            'The reason is %d characters - the field stores 300. Shorten it '
            'rather than let it be truncated.' % len(reason))
    # ON clears the reason: a stale "why we stopped paying" left on a live
    # partner is worse than none - it reads as still in force.
    new_reason = reason if not is_payable else ''

    was_payable = partner.is_payable
    was_reason = partner.non_payable_reason
    if was_payable == is_payable and was_reason == new_reason:
        return {'partner': partner, 'changed': False, 'warning': None}

    partner.is_payable = is_payable
    partner.non_payable_reason = new_reason
    partner.save(update_fields=['is_payable', 'non_payable_reason',
                                'updated_at'])
    models.AuditLog.objects.create(
        actor=actor if getattr(actor, 'pk', None) else None,
        action=PAYABILITY_AUDIT_ACTION,
        entity_type='Partner', entity_id=str(partner.pk),
        before_values={'is_payable': was_payable,
                       'non_payable_reason': was_reason},
        after_values={'is_payable': is_payable,
                      'non_payable_reason': new_reason,
                      'partner': partner.name})
    return {
        'partner': partner,
        'changed': True,
        'warning': _payability_exposure(partner) if not is_payable else None,
    }


def non_payable_note(partner):
    """The one-line explanation every refusal and skip surfaces, or None when
    the partner is payable. SINGLE SOURCE - calc_runs and invoices both call
    this instead of composing their own wording, so the operator reads the
    same sentence wherever the block shows up."""
    if partner is None or partner.is_payable:
        return None
    return (
        'Partner %r is marked NON-PAYABLE: %s (Partners screen / '
        'manage.py set_partner_payable reverses this, audited.)'
        % (partner.name, partner.non_payable_reason or 'no reason recorded'))
