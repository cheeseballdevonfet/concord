"""DR-3 Vendor / Partner sync - the real-data on-ramp (STAGE -> REVIEW -> COMMIT).

Turns a vendor payload (the client's /api/vendors/list export) into staged,
classified rows against the canonical Partner master, mirroring the
ingestion / grid-loader staging discipline:

  stage_payload()  parse + STAGE (VendorSyncBatch / VendorRow) + classify
                   each row NEW / MATCHED / CONFLICT / ERROR. Writes staging
                   rows + one AuditLog row; the Partner master is UNTOUCHED.
  commit_batch()   the human-triggered apply - Finance/Admin-gated
                   (VENDOR_COMMIT_ROLES; the view enforces), audited at every
                   write, refuses a re-commit. Applies ONLY the additive,
                   non-conflicting outcomes: CREATE a new partner, FILL a
                   NULL partner_code, ADD a PartnerAlias for a new spelling,
                   FILL a blank GSTIN, PAN, state or address.
                   A changed code / gst / type / tds / GSTIN / PAN is a CONFLICT and is
                   NEVER applied - the row stays surfaced for a human to
                   resolve via the Partners screen. Partner identity steers
                   rating, so NO SILENT WRONG PAYOUT extends here.

Matching order (roadmap DR-3): partner_code FIRST (the stable backend key,
user directive 2026-07-14), then the canonical normalized_key, then an
explicit PartnerAlias - name resolution is IMPORTED from
ingestion.resolve_partner_detail so the semantics can never drift. When the
code and the name resolve to DIFFERENT partners the row is a CONFLICT
(identity ambiguity), never a pick.

FIELD MAPPING (A-1 LANDED, s49; commercial keys RE-FIRMED s68): the real
/api/vendors/list sample arrived 2026-07-23, so ENVELOPE_KEYS + the
_parse_item reads below are RE-FIRMED to the real payload (single source):
the list rides under `response`; identity is short_code (partner code) /
organization_name (the firm - the record's human `name` is a CONTACT,
deliberately NOT read) / sales_manager (rm) / state / email. The three
commercial-terms fields went LIVE on the wire 2026-08-07 (verified across
all 73 records, docs/PARTNER_DETAILS_API.md UPDATE) under the REAL keys
partner_type ('Regular'/'SAAS'), GST_registered ('GST Registered'/
'Non-GST') and tds_percentage_rate ('0'/'1'/'2' - a RATE; 2 and 1
reconstruct the TdsBasis exactly under finance 2.10, 0 reconstructs
NOTHING and leaves the basis unset -> a NEW partner stays commit-BLOCKED).
The earlier provisional keys (type / gst_registered / tds_basis) stay
accepted as fallbacks; real-vs-legacy disagreement on one row is an ERROR.
Keys outside the mapping are preserved verbatim in VendorRow.raw, so
nothing a real payload carries is lost. An unrecognised enum token is an
ERROR row, never guessed into a member (the normalize.TRANSACTION_TYPES
discipline). There is still NO live fetch here: the paginated real load
stays a separate seam-(c) step - until then payloads arrive as files (the
sync_vendors command / import endpoint).

Seams: (a) untouched - no money computed, engine.py never imported.
(b) nothing sent. (c) the COMMIT is the sensitive act when pointed at REAL
vendor data - role-gated + audited; this sprint runs on synthetic fixtures
only. Assigning a slab, or CHANGING an existing partner's type, stays out of
scope (finance-gated; the Partner Data sheet + OQ-11 are owed).
"""
from django.db import transaction
from django.utils import timezone

from core import inhouse_entities, models, normalize, partners
from core.ingestion import _cell_str, resolve_partner_detail

# ---------------------------------------------------------------------------
# Single-source role gate (server-enforced at the commit view; the UI and the
# permissions matrix mirror it). Committing writes the canonical Partner
# master - the same sensitivity tier as slab assignment: Finance / Admin.
# ---------------------------------------------------------------------------
VENDOR_COMMIT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)

# AUD-E3-002 (s87): staging is deliberately BROADER than commit but still
# gated - a staged batch cannot touch the Partner master, yet the import is
# a write surface (unbounded batch rows + a review queue anyone could
# flood). Peer to recon.MIS_UPLOAD_ROLES: Operations runs the data flows,
# Finance/Admin oversee them; a VIEWER reviews and stages nothing.
VENDOR_IMPORT_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                       models.Role.ADMIN)


def can_commit(user):
    """True if `user` may commit a staged vendor batch to the Partner master."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in VENDOR_COMMIT_ROLES)


def can_import(user):
    """True if `user` may stage (import) a vendor payload for review."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in VENDOR_IMPORT_ROLES)


# ---------------------------------------------------------------------------
# Payload contract - identity keys RE-FIRMED to the real /api/vendors/list
# (A-1, s49); commercial keys re-firmed to the real wire (s68, 2026-08-07)
# ---------------------------------------------------------------------------

# Envelope keys a dict payload may wrap its vendor list in; a bare list is
# accepted as-is. `response` is the REAL /api/vendors/list wrapper (s49); the
# earlier provisional names are kept as accepted fallbacks. Exactly ONE
# recognised list is required - anything else is a LOUD parse failure, never a
# guess at which list was meant.
ENVELOPE_KEYS = ('response', 'vendors', 'data', 'items', 'results')

# payload key -> VendorRow field (the executable form is _parse_item; this
# documents the mapping as a single reference). EXACT keys only (no fuzzy
# matching): an unexpected real-world key lands in `raw` and shows up at
# review, the honest failure mode. The IDENTITY keys are the REAL API keys
# (s49); the COMMERCIAL keys re-firmed s68 to the real wire (2026-08-07
# pull, docs/PARTNER_DETAILS_API.md UPDATE) with the earlier provisional
# spellings kept as fallbacks - a row carrying both spellings with
# DISAGREEING values is an ERROR, never a silent pick.
PAYLOAD_KEYS = {
    # identity - REAL /api/vendors/list keys
    'short_code': 'vendor_code',
    'organization_name': 'name',
    'sales_manager': 'rm',
    'state': 'state',
    'email': 'email',
    # commercial terms - REAL wire keys (s68)
    'partner_type': 'partner_type',
    'GST_registered': 'gst_registered',
    'tds_percentage_rate': 'tds_basis',
    # commercial terms - legacy provisional spellings (fallbacks)
    'type': 'partner_type',
    'gst_registered': 'gst_registered',
    'tds_basis': 'tds_basis',
    # s63 partner-load S-1: the sub-broker Excel carries the GSTIN; commit
    # sets it on CREATE / additively fills a BLANK Partner.gstin (a
    # DIFFERING gstin = CONFLICT, never applied).
    'gstin': 'gstin',
    # PARTNER-DOCS-SYNC-1 (Pooja, 2026-10-30: the POSP details come through
    # the partner API, not a sheet). `address` is on every record already;
    # `pan` is the key agreed in the API contract and is not on the wire yet.
    'pan': 'pan',
    'address': 'registered_address',
}

# What the API sends where it has no value (its Remarks column carries '-',
# its partner_type a literal '0'). Not a value, so not worth a review note.
_NO_VALUE = ('', '-', '0', 'na', 'n/a', 'nil', 'null', 'none')

# s68 (2026-08-07 pull): the REAL wire vocabularies for the three
# commercial fields, verified across all 73 records. Regular/SaaS is the
# s24-pinned OQ-10 partner-type mapping (Regular = Type 1 = the 70% book;
# SAAS = Type 2 = the 85% book; re-confirmed by Pooja 2026-08-03) - and
# today's wire distribution (56 Regular / 16 SAAS) matches the s63-loaded
# slab audit exactly. The TDS map is finance 2.10 read BACKWARDS: the
# basis DECIDES the rate (organisation 2% / individual 1%), so on a wire
# carrying only the rate, 2 and 1 reconstruct the basis EXACTLY and 0
# reconstructs NOTHING (21 real records; basis left unset, asked back,
# never guessed). DRIFT CAUTION (review s68): this map code-pins a
# correspondence whose rate side is CalcConfig DATA - if finance ever
# changes a TDS % (or grants a partner-specific rate), 2.10's inversion
# stops holding and this map must be re-signed, not assumed; the per-row
# tds_note records the 2.10 provenance so review can always see where a
# derived basis came from.
_WIRE_PARTNER_TYPES = {'regular': models.PartnerType.TYPE_1,
                       'saas': models.PartnerType.TYPE_2}
_WIRE_GST_FLAGS = {'gst registered': True, 'non-gst': False}
_WIRE_TDS_RATES = {'2': models.TdsBasis.ORGANISATION,
                   '1': models.TdsBasis.INDIVIDUAL,
                   '0': None}

# Fields a NEW partner cannot be created without (Partner NOT-NULL columns
# that steer rating / tax). A NEW row missing any of these is staged but
# commit-BLOCKED with the reason - never created with a guessed value.
REQUIRED_FOR_CREATE = ('partner_type', 'gst_registered', 'tds_basis')

# Material fields: a vendor value differing from the stored partner value is
# a CONFLICT (roadmap: "a changed code/gst/type is a CONFLICT, never a silent
# update"; tds_basis added - it steers the TDS money path the same way;
# gstin added s63, pan PARTNER-DOCS-SYNC-1 - a tax identifier is corrected by
# a human, never flipped).
_MATERIAL_LABELS = ('partner_code', 'partner_type', 'gst_registered',
                    'tds_basis', 'gstin', 'pan')


def _extract_rows(payload):
    """Payload -> the vendor item list. Accepts a bare list or a dict with
    exactly one recognised envelope key. Raises ValueError otherwise - a
    payload we cannot read is a LOUD failure, never an empty batch."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        found = [k for k in ENVELOPE_KEYS
                 if isinstance(payload.get(k), list)]
        if len(found) == 1:
            return payload[found[0]]
        raise ValueError(
            'Payload dict must carry exactly one vendor list under one of '
            '%s (found: %s).' % (', '.join(ENVELOPE_KEYS),
                                 ', '.join(found) or 'none'))
    raise ValueError('Payload must be a list of vendor objects or a dict '
                     'wrapping one (got %s).' % type(payload).__name__)


def _parse_item(item):
    """One payload dict -> (parsed field dict, [parse errors], {notes}).
    Absence is never an error here (requiredness is judged per-outcome at
    classify); an UNRECOGNISED enum token or a non-boolean gst flag IS -
    never guessed into a member. `notes` are LOUD review annotations that do
    not block the row (merged into VendorRow.diff by classify)."""
    errors = []
    notes = {}
    parsed = {
        # identity - REAL /api/vendors/list keys (s49). The record's human
        # `name` is a CONTACT, deliberately NOT read as the org (it survives
        # in raw); the firm is `organization_name`.
        'vendor_code': _cell_str(item.get('short_code')).strip()[:50],
        'name': _cell_str(item.get('organization_name')).strip()[:200],
        'state': _cell_str(item.get('state')).strip()[:100],
        'partner_type': '',
        'gst_registered': None,
        'tds_basis': '',
        'gstin': '',
        'pan': '',
        'registered_address': '',
        'email': _cell_str(item.get('email')).strip()[:254],
        'rm': _cell_str(item.get('sales_manager')).strip()[:200],
    }

    token = _cell_str(item.get('gstin')).strip()
    if token:
        if len(token) == 15:
            parsed['gstin'] = token
        else:
            # A GSTIN is EXACTLY 15 chars (the statutory shape partners.py
            # pins). A wrong-length token - the real sheet carries a
            # literal 'Yes' flag-echo on 6 rows (s63 find) - is NEVER
            # stored as a tax identifier: gstin stays '' = "not on
            # record" (the Partner model's documented blank semantics,
            # recoverable later via the additive gstin_fill; a stored
            # garbage value would be UNFIXABLE - no partner-edit route
            # exists). The row is NOTED at review, and the original
            # survives verbatim in `raw`.
            notes['gstin_note'] = (
                'gstin %r is not a 15-character GSTIN - left OFF the '
                'record, never stored malformed / truncated / guessed '
                '(fills additively once a real GSTIN arrives)'
                % token)[:500]

    # PARTNER-DOCS-SYNC-1: the same two rules the PAN loader and the Partners
    # screen apply. A PAN is in shape or not stored; an address is whole or
    # not stored. Neither note repeats the value.
    token = _cell_str(item.get('pan')).strip().upper()
    if token.lower() not in _NO_VALUE:
        if partners.PAN_SHAPE.match(token):
            parsed['pan'] = token
        else:
            notes['pan_note'] = (
                'pan is not a PAN (five letters, four digits, one letter) - '
                'left OFF the record, never stored half-right (fills '
                'additively once a real PAN arrives)')

    token = ' '.join(_cell_str(item.get('address')).split())
    if token.lower() not in _NO_VALUE:
        if len(token) <= partners.ADDRESS_MAX:
            parsed['registered_address'] = token
        else:
            notes['address_note'] = (
                'address is longer than the %d characters the record holds '
                '- left OFF the record, never truncated'
                % partners.ADDRESS_MAX)

    # --- the three commercial fields (s68 re-firm: real wire keys first-
    # class, legacy provisional spellings still accepted; real-vs-legacy
    # disagreement on one row is an ERROR - two sources claiming one fact
    # are never silently reconciled) ------------------------------------
    token = _cell_str(item.get('type')).strip()
    if token:
        canon = token.upper()
        if canon in models.PartnerType.values:
            parsed['partner_type'] = canon
        else:
            errors.append('type %r is not a recognised partner type '
                          '(expected one of: %s)'
                          % (token, ', '.join(models.PartnerType.values)))

    token = _cell_str(item.get('partner_type')).strip()
    if token:
        # STRICT wire vocabulary only (review s68): the enum spellings
        # TYPE_1/TYPE_2 ride the legacy 'type' key, never this one - so
        # the error message states exactly what is accepted.
        canon = _WIRE_PARTNER_TYPES.get(normalize.normalize_name(token))
        if canon is not None:
            if parsed['partner_type'] and parsed['partner_type'] != canon:
                errors.append('partner_type %r disagrees with the legacy '
                              'type key value %r'
                              % (token, parsed['partner_type']))
            else:
                parsed['partner_type'] = canon
        else:
            # the real wire carries a literal '0' on one record (an unset
            # marker, not a member) - an ERROR, never guessed
            errors.append('partner_type %r is not a recognised partner '
                          'type (expected Regular / SAAS)' % token)

    gst = item.get('gst_registered')
    if gst is not None:
        if isinstance(gst, bool):
            parsed['gst_registered'] = gst
        else:
            errors.append('gst_registered must be true/false, got %r' % gst)

    token = _cell_str(item.get('GST_registered')).strip()
    if token:
        flag = _WIRE_GST_FLAGS.get(normalize.normalize_name(token))
        if flag is None:
            errors.append("GST_registered %r is not a recognised value "
                          "(expected 'GST Registered' / 'Non-GST')" % token)
        elif (parsed['gst_registered'] is not None
                and parsed['gst_registered'] != flag):
            errors.append('GST_registered %r disagrees with the legacy '
                          'gst_registered flag %r'
                          % (token, parsed['gst_registered']))
        else:
            parsed['gst_registered'] = flag

    token = _cell_str(item.get('tds_basis')).strip()
    if token:
        canon = token.upper()
        if canon in models.TdsBasis.values:
            parsed['tds_basis'] = canon
        else:
            errors.append('tds_basis %r is not recognised (expected one '
                          'of: %s)'
                          % (token, ', '.join(models.TdsBasis.values)))

    token = _cell_str(item.get('tds_percentage_rate')).strip()
    if token:
        if token not in _WIRE_TDS_RATES:
            errors.append("tds_percentage_rate %r is outside the wire "
                          "vocabulary ('0' / '1' / '2')" % token)
        else:
            basis = _WIRE_TDS_RATES[token]
            if basis is None:
                # 21 real records carry rate 0. Under finance 2.10 (TDS
                # is a pure entity test: 2% = organisation, 1% =
                # individual) zero has NO basis meaning - left unset (a
                # NEW partner stays commit-blocked), never guessed. A
                # zero rate BESIDE an explicit basis is the two-sources-
                # one-fact disagreement (0% contradicts EVERY basis) -
                # an ERROR like the 1/2 arm below, never a silent keep
                # with a false 'left unset' note (review s68).
                if parsed['tds_basis']:
                    errors.append(
                        "tds_percentage_rate '0' carries no basis under "
                        'finance 2.10 but the explicit tds_basis %r '
                        'claims one - confirm with finance'
                        % parsed['tds_basis'])
                else:
                    notes['tds_note'] = (
                        'tds_percentage_rate 0 carries no TDS basis '
                        'under finance 2.10 (2% = organisation, 1% = '
                        'individual) - basis left unset, never guessed; '
                        'confirm the zero-rate meaning with finance')
            elif parsed['tds_basis'] and parsed['tds_basis'] != basis:
                errors.append('tds_percentage_rate %r contradicts the '
                              'explicit tds_basis %r'
                              % (token, parsed['tds_basis']))
            elif not parsed['tds_basis']:
                parsed['tds_basis'] = basis
                notes['tds_note'] = (
                    'tds_basis %s derived from tds_percentage_rate %s per '
                    'finance 2.10 (2%% = organisation, 1%% = individual)'
                    % (basis, token))
    return parsed, errors, notes


def _state_resolution(state, gstin):
    """(code, note): the Partner.state_code the commit would write from a
    vendor state NAME and/or GSTIN, plus a LOUD note when a supplied source
    cannot resolve. The name wins when present (an explicit statement beats
    a decode); with NO name, the GSTIN's first-two-digit statutory prefix is
    DECODED (s63 S-1 - a deterministic decode, not an inference). ('', '')
    = nothing supplied. SINGLE SOURCE for classify AND commit, so the review
    always shows exactly what the commit writes - never a guessed code."""
    if state:
        code = models.state_code_for_name(state)
        if code:
            return code, ''
        return '', ('state %r is not a recognised Indian state - '
                    'state_code left unset (never guessed)' % state)[:500]
    if gstin:
        code = models.state_code_for_gstin(gstin)
        if code:
            return code, ''
        return '', ('GSTIN %r carries state-code prefix %r which is not a '
                    'statutory GST state code - state_code left unset '
                    '(never guessed)' % (gstin, str(gstin)[:2]))[:500]
    return '', ''


def _match(parsed):
    """(partner, basis, split_partner). partner_code FIRST, then the
    canonical-name / alias resolution (imported semantics). `split_partner`
    is the OTHER partner when the code and the name resolve to DIFFERENT
    partners - an identity CONFLICT the caller must surface, never a pick."""
    code_hit = None
    if parsed['vendor_code']:
        code_hit = models.Partner.objects.filter(
            partner_code=parsed['vendor_code']).first()
    name_hit, name_basis = resolve_partner_detail(parsed['name'])
    if code_hit and name_hit and code_hit.pk != name_hit.pk:
        return code_hit, 'code', name_hit
    if code_hit:
        return code_hit, 'code', None
    if name_hit:
        return name_hit, name_basis, None
    return None, '', None


def _classify(parsed, errors, notes, seen_codes, seen_keys):
    """Parsed fields -> the VendorRow field dict (status / reason / match /
    diff / commit_blocked_reason). Reads the Partner master read-only.
    `notes` (e.g. gstin_note) merge into diff on EVERY outcome, so a LOUD
    annotation survives whatever the row classifies as."""
    def out(status, reason='', **extra):
        d = dict(parsed, status=status, reason=reason[:500])
        d.update(extra)
        if notes:
            d['diff'] = dict(notes, **d.get('diff', {}))
        return d

    if errors:
        return out(models.VendorRowStatus.ERROR, '; '.join(errors))
    if not parsed['name']:
        return out(models.VendorRowStatus.ERROR, 'vendor name is missing')
    key = normalize.normalize_name(parsed['name'])
    if not key:
        return out(models.VendorRowStatus.ERROR,
                   'vendor name normalises to an empty key')

    # In-batch duplicates: the first occurrence wins, the repeat is an ERROR
    # (two rows claiming one identity cannot both be applied).
    if parsed['vendor_code'] and parsed['vendor_code'] in seen_codes:
        return out(models.VendorRowStatus.ERROR,
                   'duplicate vendor code %r in this payload (also row %d)'
                   % (parsed['vendor_code'], seen_codes[parsed['vendor_code']]))
    if key in seen_keys:
        return out(models.VendorRowStatus.ERROR,
                   'duplicate vendor name in this payload (also row %d)'
                   % seen_keys[key])

    partner, basis, split_partner = _match(parsed)
    if split_partner is not None:
        return out(
            models.VendorRowStatus.CONFLICT,
            'vendor code %r belongs to partner %r but the name resolves to '
            '%r - identity ambiguity, resolve by hand'
            % (parsed['vendor_code'], partner.name, split_partner.name),
            matched_partner=partner, match_basis=basis,
            diff={'identity': {'code_partner': partner.name,
                               'name_partner': split_partner.name}})

    if partner is None:
        missing = [f for f in REQUIRED_FOR_CREATE
                   if parsed[f] in ('', None)]
        blocked = ''
        if missing:
            blocked = ('cannot create a partner without %s - the vendor '
                       'record carries no usable value for it (never '
                       'guessed)' % ', '.join(missing))[:300]
        # W-3 (s71): this path creates a Partner WITHOUT going through
        # partners.create_partner, so the in-house guardrail has to be
        # restated here or the hole reopens through the vendor feed.
        # Blocked at the ROW rather than raised: a 72-row real load must
        # not abort whole over one name, and a blocked row is already the
        # LOUD, skipped-with-a-reason shape this screen surfaces.
        if inhouse_entities.is_in_house(parsed['name']):
            blocked = inhouse_entities.refusal_reason(parsed['name'])[:300]
        # s63: the create derives state_code via _state_resolution; when a
        # supplied source cannot resolve (unlisted name / out-of-range GSTIN
        # prefix) the row is NOTED at review - state stays unset, never
        # guessed.
        _code, state_note = _state_resolution(parsed['state'],
                                              parsed['gstin'])
        return out(models.VendorRowStatus.NEW,
                   reason=blocked, commit_blocked_reason=blocked,
                   diff={'state_note': state_note} if state_note else {})

    # Matched: compare ONLY the supplied material fields (absence is not a
    # change). Any difference -> CONFLICT with a per-field before/after diff.
    diffs = {}
    if (parsed['vendor_code'] and partner.partner_code
            and parsed['vendor_code'] != partner.partner_code):
        diffs['partner_code'] = {'current': partner.partner_code,
                                 'vendor': parsed['vendor_code']}
    if parsed['partner_type'] and parsed['partner_type'] != partner.partner_type:
        diffs['partner_type'] = {'current': partner.partner_type,
                                 'vendor': parsed['partner_type']}
    if (parsed['gst_registered'] is not None
            and parsed['gst_registered'] != partner.gst_registered):
        diffs['gst_registered'] = {'current': partner.gst_registered,
                                   'vendor': parsed['gst_registered']}
    if parsed['tds_basis'] and parsed['tds_basis'] != partner.tds_basis:
        diffs['tds_basis'] = {'current': partner.tds_basis,
                              'vendor': parsed['tds_basis']}
    if parsed['gstin'] and partner.gstin and parsed['gstin'] != partner.gstin:
        # s63: a DIFFERING tax identifier is a data question for a human -
        # material-conflict discipline, never applied.
        diffs['gstin'] = {'current': partner.gstin,
                          'vendor': parsed['gstin']}
    if parsed['pan'] and partner.pan and parsed['pan'] != partner.pan:
        diffs['pan'] = {'current': partner.pan, 'vendor': parsed['pan']}
    if diffs:
        return out(
            models.VendorRowStatus.CONFLICT,
            'differs from the partner master: %s - never auto-applied; '
            'resolve via the Partners screen' % ', '.join(sorted(diffs)),
            matched_partner=partner, match_basis=basis, diff=diffs)

    # Clean match: the ONLY changes a commit may apply are ADDITIVE.
    proposals = {}
    if parsed['vendor_code'] and partner.partner_code is None:
        proposals['code_fill'] = parsed['vendor_code']
    if basis == 'code':
        resolved, _ = resolve_partner_detail(parsed['name'])
        if resolved is None:
            proposals['alias_add'] = parsed['name']

    # s63 S-1: additive GSTIN fill - only when the partner has none on
    # record (a set gstin never silently changes; a DIFFERING one already
    # went CONFLICT above).
    if parsed['gstin'] and not partner.gstin:
        proposals['gstin_fill'] = parsed['gstin']

    # PARTNER-DOCS-SYNC-1: PAN fills like the GSTIN. An address prints and
    # pays nothing, and the same address is often written two ways, so a
    # different one is NOTED and left - it must not block a row's real fills
    # the way a CONFLICT would. Finance corrects it on Partners.
    if parsed['pan'] and not partner.pan:
        proposals['pan_fill'] = parsed['pan']
    address_note = ''
    if parsed['registered_address'] and not partner.registered_address:
        proposals['address_fill'] = parsed['registered_address']
    elif (parsed['registered_address']
            and normalize.normalize_name(parsed['registered_address'])
            != normalize.normalize_name(partner.registered_address)):
        address_note = ('the API address differs from the one on record - '
                        'left as it is; Finance corrects it on Partners')

    # Place-of-supply (s49 + s63): fill Partner.state_code ONLY when the
    # partner has none on record - additive, like code_fill; a set state is
    # never overwritten. Resolution rides _state_resolution (name wins;
    # else the GSTIN prefix decodes) - a source that cannot resolve is a
    # LOUD state_note, NEVER a guessed code (a wrong state flips the payout
    # advice CGST/SGST-vs-IGST split).
    state_note = ''
    if not partner.state_code:
        code, state_note = _state_resolution(parsed['state'],
                                             parsed['gstin'])
        if code:
            proposals['state_fill'] = code
    diff = {}
    if proposals:
        diff['proposals'] = proposals
    if state_note:
        diff['state_note'] = state_note
    if address_note:
        diff['address_note'] = address_note
    return out(models.VendorRowStatus.MATCHED,
               matched_partner=partner, match_basis=basis, diff=diff)


def stage_payload(payload, source_label, actor=None, filename='', notes=''):
    """Parse + stage + classify one vendor payload. Returns the batch:
    STAGED on success, FAILED (with the reason in `notes`) when the payload
    cannot be read - surfaced, never a silent empty batch. Writes staging
    rows + one `vendor_batch_staged` AuditLog row; the Partner master is
    untouched."""
    batch = models.VendorSyncBatch.objects.create(
        source_label=source_label[:200], original_filename=filename[:500],
        uploaded_by=actor if getattr(actor, 'is_authenticated', False)
        else None,
        notes=notes[:500])
    try:
        items = _extract_rows(payload)
    except ValueError as exc:
        batch.status = models.VendorSyncBatchStatus.FAILED
        batch.notes = str(exc)[:500]
        batch.save(update_fields=['status', 'notes', 'updated_at'])
        # AUD-E2-003 (s107 follow-on 48): the SUCCESS path writes
        # vendor_batch_staged; this branch returned with nothing, so an
        # unreadable vendor payload left no compliance trace at all.
        models.AuditLog.objects.create(
            actor=batch.uploaded_by, action='vendor_batch_failed',
            entity_type='VendorSyncBatch', entity_id=str(batch.pk),
            before_values=None,
            after_values={'status': batch.status,
                          'source_label': batch.source_label,
                          'original_filename': batch.original_filename,
                          'reason': batch.notes})
        return batch

    seen_codes, seen_keys = {}, {}
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            models.VendorRow.objects.create(
                batch=batch, source_index=i,
                raw={'raw_value': _cell_str(item)[:500]},
                status=models.VendorRowStatus.ERROR,
                reason='payload item is not an object (got %s)'
                       % type(item).__name__)
            continue
        parsed, errors, notes = _parse_item(item)
        fields = _classify(parsed, errors, notes, seen_codes, seen_keys)
        models.VendorRow.objects.create(batch=batch, source_index=i,
                                        raw=item, **fields)
        # First occurrence claims the in-batch identity (dup guard above).
        if parsed['vendor_code'] and parsed['vendor_code'] not in seen_codes:
            seen_codes[parsed['vendor_code']] = i
        key = normalize.normalize_name(parsed['name'])
        if key and key not in seen_keys:
            seen_keys[key] = i

    models.AuditLog.objects.create(
        actor=batch.uploaded_by, action='vendor_batch_staged',
        entity_type='VendorSyncBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values=dict(batch.counts(), source_label=batch.source_label))
    return batch


def _flip_conflict(row, reason, skipped):
    row.status = models.VendorRowStatus.CONFLICT
    row.reason = reason[:500]
    row.save(update_fields=['status', 'reason'])
    skipped.append({'source_index': row.source_index,
                    'status': row.status, 'reason': row.reason})


@transaction.atomic
def commit_batch(batch, actor=None):
    """Apply a STAGED batch's committable rows to the Partner master.
    Finance/Admin-gated at the view (can_commit); audited at every write.
    NEW -> create (unless commit-blocked); MATCHED -> apply the additive
    proposals only (NULL-code fill / alias add). CONFLICT + ERROR rows are
    skipped and stay surfaced. Rows whose ground truth moved since staging
    flip to CONFLICT (stale staging) rather than applying a stale value.
    Raises ValueError on a non-STAGED batch (re-commit is refused)."""
    if batch.status != models.VendorSyncBatchStatus.STAGED:
        raise ValueError('Batch %s is %s - only a STAGED batch can be '
                         'committed.' % (batch.pk, batch.status))

    summary = {'created': 0, 'code_filled': 0, 'aliases_added': 0,
               'state_filled': 0, 'gstin_filled': 0, 'pan_filled': 0,
               'address_filled': 0, 'accepted': 0, 'skipped': []}
    skipped = summary['skipped']

    for row in (batch.rows.order_by('source_index')
                .select_related('matched_partner')):
        if row.status in (models.VendorRowStatus.ERROR,
                          models.VendorRowStatus.CONFLICT):
            skipped.append({'source_index': row.source_index,
                            'status': row.status, 'reason': row.reason})
            continue

        if row.status == models.VendorRowStatus.NEW:
            if row.commit_blocked_reason:
                skipped.append({'source_index': row.source_index,
                                'status': row.status,
                                'reason': row.commit_blocked_reason})
                continue
            # Stale-staging guard: the master may have gained this identity
            # since classify ran - re-check before creating a TWIN.
            parsed = {'vendor_code': row.vendor_code, 'name': row.name}
            existing, _basis, _ = _match(parsed)
            if existing is not None:
                _flip_conflict(
                    row, 'partner master changed since staging (now matches '
                         '%r) - re-stage the payload' % existing.name,
                    skipped)
                continue
            # Place of supply (s49 + s63): the SAME resolution the review
            # showed - state name wins, else the GSTIN prefix decodes; ''
            # when neither resolves (blank = not on record; never guessed).
            # Does not gate the create.
            state_code, _note = _state_resolution(row.state, row.gstin)
            partner = models.Partner.objects.create(
                name=row.name, partner_code=row.vendor_code or None,
                partner_type=row.partner_type,
                gst_registered=row.gst_registered,
                tds_basis=row.tds_basis, rm=row.rm,
                state_code=state_code,
                gstin=row.gstin, pan=row.pan,
                registered_address=row.registered_address,
                emails=[row.email] if row.email else [])
            models.AuditLog.objects.create(
                actor=actor, action='vendor_partner_created',
                entity_type='Partner', entity_id=str(partner.pk),
                before_values=None,
                after_values={
                    'name': partner.name,
                    'partner_code': partner.partner_code,
                    'partner_type': partner.partner_type,
                    'gst_registered': partner.gst_registered,
                    'tds_basis': partner.tds_basis,
                    'state_code': partner.state_code,
                    'gstin': partner.gstin,
                    'pan': partner.pan,
                    'registered_address': partner.registered_address,
                    'source': 'vendor_sync batch %s row %s'
                              % (batch.pk, row.source_index)})
            row.matched_partner = partner
            row.status = models.VendorRowStatus.COMMITTED
            row.save(update_fields=['matched_partner', 'status'])
            summary['created'] += 1
            summary['accepted'] += 1
            continue

        # MATCHED: additive proposals only.
        partner = row.matched_partner
        if partner is None:
            _flip_conflict(row, 'matched partner no longer exists - '
                                're-stage the payload', skipped)
            continue
        proposals = (row.diff or {}).get('proposals', {})

        code = proposals.get('code_fill')
        if code:
            partner.refresh_from_db()
            if partner.partner_code is None:
                claimed = models.Partner.objects.filter(
                    partner_code=code).exclude(pk=partner.pk).first()
                if claimed is not None:
                    _flip_conflict(
                        row, 'code %r was claimed by %r since staging'
                             % (code, claimed.name), skipped)
                    continue
                partner.partner_code = code
                partner.save()
                models.AuditLog.objects.create(
                    actor=actor, action='vendor_code_assigned',
                    entity_type='Partner', entity_id=str(partner.pk),
                    before_values={'partner_code': None},
                    after_values={'partner_code': code,
                                  'partner': partner.name})
                summary['code_filled'] += 1
            elif partner.partner_code != code:
                _flip_conflict(
                    row, 'partner gained code %r since staging (vendor '
                         'says %r)' % (partner.partner_code, code), skipped)
                continue

        spelling = proposals.get('alias_add')
        if spelling:
            try:
                partners.add_alias(partner, spelling, actor=actor)
                summary['aliases_added'] += 1
            except ValueError:
                # The spelling started resolving since staging: to THIS
                # partner -> the alias is redundant (fine); to another ->
                # identity moved under us (conflict).
                resolved, _basis = resolve_partner_detail(spelling)
                if resolved is None or resolved.pk != partner.pk:
                    _flip_conflict(
                        row, 'name %r now resolves to %r - re-stage'
                             % (spelling,
                                resolved.name if resolved else 'nothing'),
                        skipped)
                    continue

        # GSTIN fill (s63): additive, mirrors code_fill - a partner that
        # GAINED a DIFFERENT gstin since staging flips to CONFLICT (a tax
        # identifier is material; a stale value is never applied over a
        # fresh one), while the same value is simply already-there.
        gstin = proposals.get('gstin_fill')
        if gstin:
            partner.refresh_from_db()
            if not partner.gstin:
                partner.gstin = gstin
                partner.save()
                models.AuditLog.objects.create(
                    actor=actor, action='vendor_gstin_assigned',
                    entity_type='Partner', entity_id=str(partner.pk),
                    before_values={'gstin': ''},
                    after_values={'gstin': gstin,
                                  'partner': partner.name})
                summary['gstin_filled'] += 1
            elif partner.gstin != gstin:
                _flip_conflict(
                    row, 'partner gained gstin %r since staging (vendor '
                         'says %r)' % (partner.gstin, gstin), skipped)
                continue

        # PAN fill (PARTNER-DOCS-SYNC-1): mirrors the GSTIN. The reason never
        # repeats the PAN - it lands in the row and the sync's printed output.
        pan = proposals.get('pan_fill')
        if pan:
            partner.refresh_from_db()
            if not partner.pan:
                partner.pan = pan
                partner.save()
                models.AuditLog.objects.create(
                    actor=actor, action='vendor_pan_assigned',
                    entity_type='Partner', entity_id=str(partner.pk),
                    before_values={'pan': ''},
                    after_values={'pan': pan, 'partner': partner.name})
                summary['pan_filled'] += 1
            elif partner.pan != pan:
                _flip_conflict(
                    row, 'partner gained a different PAN since staging - '
                         're-stage the payload', skipped)
                continue

        # Address fill: additive, like the state. One set since staging is
        # left as it is.
        address = proposals.get('address_fill')
        if address:
            partner.refresh_from_db()
            if not partner.registered_address:
                partner.registered_address = address
                partner.save()
                models.AuditLog.objects.create(
                    actor=actor, action='vendor_address_assigned',
                    entity_type='Partner', entity_id=str(partner.pk),
                    before_values={'registered_address': ''},
                    after_values={'registered_address': address,
                                  'partner': partner.name})
                summary['address_filled'] += 1

        # Place-of-supply fill (s49): additive, only when the partner still
        # has no state on record. A state set since staging is LEFT as-is
        # (never overwritten - a differing state is a data question, never a
        # silent flip of the payout advice's CGST/SGST-vs-IGST split).
        state_code = proposals.get('state_fill')
        if state_code:
            partner.refresh_from_db()
            if not partner.state_code:
                partner.state_code = state_code
                partner.save()
                models.AuditLog.objects.create(
                    actor=actor, action='vendor_state_assigned',
                    entity_type='Partner', entity_id=str(partner.pk),
                    before_values={'state_code': ''},
                    after_values={'state_code': state_code,
                                  'state_name': row.state,
                                  'partner': partner.name})
                summary['state_filled'] += 1

        row.status = models.VendorRowStatus.COMMITTED
        row.save(update_fields=['status'])
        summary['accepted'] += 1

    batch.status = models.VendorSyncBatchStatus.COMMITTED
    batch.committed_by = actor if getattr(actor, 'is_authenticated',
                                          False) else None
    batch.committed_at = timezone.now()
    batch.save(update_fields=['status', 'committed_by', 'committed_at',
                              'updated_at'])
    models.AuditLog.objects.create(
        actor=batch.committed_by, action='vendor_batch_committed',
        entity_type='VendorSyncBatch', entity_id=str(batch.pk),
        before_values=None,
        after_values={'created': summary['created'],
                      'code_filled': summary['code_filled'],
                      'aliases_added': summary['aliases_added'],
                      'state_filled': summary['state_filled'],
                      'gstin_filled': summary['gstin_filled'],
                      'pan_filled': summary['pan_filled'],
                      'address_filled': summary['address_filled'],
                      'accepted': summary['accepted'],
                      'skipped': len(skipped)})
    return summary
