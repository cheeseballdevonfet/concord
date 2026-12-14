"""HIER-1 slice 1: a partner's own team.

A partner that splits its commission keeps a team here: members, who each
one reports to, and at what level. Placement is DATED (MemberPlacement): a
move or a level change starts a new placement from its date, so the chain
above a seller can be read as it stood on any policy's date.

Rules, each enforced here and nowhere else:
  * one parent per member; no loops; a child's level number is always
    higher than its parent's;
  * a member with people under them cannot be switched off until those
    people are moved (nobody is orphaned silently);
  * changes go forward only: a new placement cannot start before the
    member's current one;
  * an Excel upload is all-or-nothing: one bad row saves nothing.

Who may change a team: BeyondSure Operations / Admin, and the partner's own
login for its own team. Every change is audited with old and new values.
"""
import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction

from core import models

HIER_EDIT_ROLES = (models.Role.OPERATIONS, models.Role.ADMIN)
HIER_ADMIN_ROLES = (models.Role.ADMIN,)

# D-93 (Pooja, 2026-12-10): "we will keep default as 30% to him". The
# share a new partner's FIRST draft rule starts on. Stored on the setup
# row and changeable there; a rule always states its own shares.
DEFAULT_PARTNER_SHARE_PCT = Decimal('30')

MAX_LEVEL = 40
MAX_UPLOAD_ROWS = 20000

MODEL_SET = 'hier_model_set'
MEMBER_ADDED = 'hier_member_added'
MEMBER_EDITED = 'hier_member_edited'
MEMBER_MOVED = 'hier_member_moved'
MEMBER_DEACTIVATED = 'hier_member_deactivated'
TEAM_UPLOADED = 'hier_team_uploaded'


class TeamError(ValueError):
    """A team change that breaks a rule. The message is shown to the user."""


class ChainError(Exception):
    """The chain above a seller cannot be read for a day."""

    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- gates

def can_edit(user):
    """BeyondSure staff who may set up any partner's team and rules."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'partner_id', None) is None
                and getattr(user, 'role', None) in HIER_EDIT_ROLES)


def can_admin(user):
    """BeyondSure Admin: assigns the model, approves rules, makes logins."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'partner_id', None) is None
                and getattr(user, 'role', None) in HIER_ADMIN_ROLES)


def is_partner_admin(user, partner):
    """The partner's own login, for its own team only."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) == models.Role.PARTNER
                and partner is not None
                and getattr(user, 'partner_id', None) == partner.pk)


def may_manage(user, partner):
    return can_edit(user) or is_partner_admin(user, partner)


def _require_manage(user, partner):
    if not may_manage(user, partner):
        raise PermissionError(
            'Only BeyondSure Operations or Admin, or the partner\'s own '
            'login, may change this team.')


# ---------------------------------------------------------------- basics

def code_key(value):
    """The match key of a member code: trimmed, single-spaced, upper case.
    A whole number that Excel hands over as 1001.0 reads as 1001."""
    if value is None:
        return ''
    if isinstance(value, bool):
        return ''
    if isinstance(value, float) and value == int(value):
        value = int(value)
    return ' '.join(str(value).split()).upper()


def _clean_code(value):
    if isinstance(value, float) and value == int(value):
        value = int(value)
    text = ' '.join(str(value if value is not None else '').split())
    if not text:
        raise TeamError('A member code is needed.')
    if len(text) > 60:
        raise TeamError('The member code is longer than 60 characters.')
    return text


def _clean_name(value):
    text = ' '.join(str(value if value is not None else '').split())
    if not text:
        raise TeamError('A member name is needed.')
    if len(text) > 200:
        raise TeamError('The name is longer than 200 characters.')
    return text


def _clean_text(value, limit):
    return ' '.join(str(value if value is not None else '').split())[:limit]


def _clean_level(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise TeamError('The level must be a whole number.')
    if value < 1 or value > MAX_LEVEL:
        raise TeamError('The level must be between 1 and %d.' % MAX_LEVEL)
    return value


def _clean_day(value, what='The date'):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise TeamError('%s must be a date (YYYY-MM-DD).' % what)


def _covers(placement, day):
    return (placement.effective_from <= day
            and (placement.effective_to is None
                 or day < placement.effective_to))


class PlacementIndex(object):
    """Every placement of one partner's team, read once. The split run and
    the upload check walk chains through this, not query by query."""

    def __init__(self, partner):
        self.partner = partner
        self.members = {m.pk: m for m in
                        models.HierarchyMember.objects.filter(partner=partner)}
        self.by_key = {m.code_key: m for m in self.members.values()}
        self.placements = {}
        rows = (models.MemberPlacement.objects
                .filter(member__partner=partner)
                .order_by('member_id', 'effective_from', 'pk'))
        for p in rows:
            self.placements.setdefault(p.member_id, []).append(p)

    def on(self, member_id, day):
        found = None
        for p in self.placements.get(member_id, ()):
            if _covers(p, day):
                found = p
        return found

    def latest(self, member_id):
        rows = self.placements.get(member_id, ())
        return rows[-1] if rows else None

    def chain(self, member_id, day):
        """[(member, level)] from the top of the team down to the seller.
        ChainError when the seller, or anyone above, has no placement that
        covers the day."""
        chain = []
        seen = set()
        current = member_id
        first = True
        while current is not None:
            if current in seen:
                raise ChainError(
                    models.SplitHoldCode.BROKEN_CHAIN,
                    'The team list loops back on itself above this seller.')
            seen.add(current)
            member = self.members.get(current)
            placement = self.on(current, day)
            if member is None or placement is None:
                who = member.code if member is not None else 'a member'
                if first:
                    raise ChainError(
                        models.SplitHoldCode.SELLER_INACTIVE,
                        'Seller %s was not active on %s.'
                        % (who, day.isoformat()))
                raise ChainError(
                    models.SplitHoldCode.BROKEN_CHAIN,
                    'Member %s, above the seller, was not active on %s.'
                    % (who, day.isoformat()))
            if chain and placement.level >= chain[-1][1]:
                raise ChainError(
                    models.SplitHoldCode.BROKEN_CHAIN,
                    'Member %s is at level %d, not above level %d.'
                    % (member.code, placement.level, chain[-1][1]))
            chain.append((member, placement.level))
            current = placement.parent_id
            first = False
        chain.reverse()
        return chain

    def children_on(self, member_id, day):
        out = []
        for mid, rows in self.placements.items():
            for p in rows:
                if p.parent_id == member_id and _covers(p, day):
                    out.append((self.members[mid], p))
        return out

    def descendants_on(self, member_id, day):
        """Ids of everyone under the member on the day (not the member)."""
        kids = {}
        for mid, rows in self.placements.items():
            for p in rows:
                if _covers(p, day) and p.parent_id is not None:
                    kids.setdefault(p.parent_id, []).append(mid)
        out = []
        stack = list(kids.get(member_id, ()))
        seen = set()
        while stack:
            mid = stack.pop()
            if mid in seen:
                continue
            seen.add(mid)
            out.append(mid)
            stack.extend(kids.get(mid, ()))
        return out


# ---------------------------------------------------------------- setup

def get_setup(partner):
    return models.HierarchySetup.objects.filter(partner=partner).first()


def _setup_dict(setup):
    if setup is None:
        return None
    return {'split_model': setup.split_model,
            'split_model_label': models.SplitModel(setup.split_model).label,
            'default_partner_share_pct': str(setup.default_partner_share_pct),
            'is_active': setup.is_active}


def _clean_pct(value, what):
    try:
        pct = Decimal(str(value))
    except Exception:
        raise TeamError('%s must be a number.' % what)
    if not pct.is_finite() or pct < 0 or pct > 100:
        raise TeamError('%s must be between 0 and 100.' % what)
    if pct != pct.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP):
        raise TeamError('%s takes at most four decimals.' % what)
    return pct.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)


@transaction.atomic
def set_model(partner, split_model, actor, default_partner_share_pct=None,
              is_active=True):
    """Assign (or change) the partner's split model. Admin only (FR-001)."""
    if not can_admin(actor):
        raise PermissionError(
            'Only a BeyondSure Admin assigns a partner\'s split model.')
    if split_model not in models.SplitModel.values:
        raise TeamError('Unknown split model %r - one of: %s.'
                        % (split_model, ', '.join(models.SplitModel.values)))
    if not isinstance(is_active, bool):
        raise TeamError('is_active must be true or false.')
    setup = (models.HierarchySetup.objects.select_for_update()
             .filter(partner=partner).first())
    before = _setup_dict(setup)
    if default_partner_share_pct is None:
        share = (setup.default_partner_share_pct if setup is not None
                 else DEFAULT_PARTNER_SHARE_PCT)
    else:
        share = _clean_pct(default_partner_share_pct,
                           'The partner\'s starting share')
    if setup is None:
        setup = models.HierarchySetup.objects.create(
            partner=partner, split_model=split_model,
            default_partner_share_pct=share, is_active=is_active,
            created_by=actor)
    else:
        setup.split_model = split_model
        setup.default_partner_share_pct = share
        setup.is_active = is_active
        setup.save()
    after = _setup_dict(setup)
    if before != after:
        models.AuditLog.objects.create(
            actor=actor, action=MODEL_SET, entity_type='HierarchySetup',
            entity_id=str(setup.pk),
            before_values=before,
            after_values=dict(after, partner=partner.name))
    return setup


# ---------------------------------------------------------------- one member

def _position_problems(index, member_id, parent, level, day):
    """Reasons the position (parent, level) cannot start on `day` for the
    member (member_id None = a new member). Empty list = fine."""
    problems = []
    if parent is not None:
        if member_id is not None and parent.pk == member_id:
            return ['A member cannot report to themself.']
        parent_place = index.on(parent.pk, day)
        if parent_place is None:
            problems.append('Parent %s is not active on %s.'
                            % (parent.code, day.isoformat()))
        else:
            if parent_place.level >= level:
                problems.append(
                    'Level %d is not below the parent %s (level %d).'
                    % (level, parent.code, parent_place.level))
            # no loop: walking up from the parent must not reach the member
            seen = set()
            current = parent.pk
            while current is not None and current not in seen:
                if member_id is not None and current == member_id:
                    problems.append(
                        '%s reports up to this member already: that would '
                        'make a loop.' % parent.code)
                    break
                seen.add(current)
                place = index.on(current, day)
                current = place.parent_id if place is not None else None
    if member_id is not None:
        for child, child_place in index.children_on(member_id, day):
            if child_place.level <= level:
                problems.append(
                    '%s reports to this member at level %d: move them '
                    'first, a child must sit at a higher number.'
                    % (child.code, child_place.level))
    return problems


def _parent_from_code(index, parent_code):
    key = code_key(parent_code)
    if not key:
        return None
    parent = index.by_key.get(key)
    if parent is None:
        raise TeamError('Parent code %r is not on the team list.'
                        % ' '.join(str(parent_code).split()))
    return parent


def _placement_dict(placement):
    if placement is None:
        return None
    return {'parent': placement.parent.code if placement.parent_id else None,
            'level': placement.level,
            'effective_from': placement.effective_from.isoformat(),
            'effective_to': (placement.effective_to.isoformat()
                             if placement.effective_to else None)}


def _start_placement(index, member, parent, level, day, actor):
    """Open (parent, level) for the member from `day`. Returns
    (before, after) placements. A same-day correction rewrites the
    placement that started that day; anything earlier than the current
    placement is refused."""
    current = index.latest(member.pk)
    before = current
    if current is not None:
        if day < current.effective_from:
            raise TeamError(
                '%s already has a change dated %s. A change cannot start '
                'before it.' % (member.code,
                                current.effective_from.isoformat()))
        if day == current.effective_from:
            before_dict = _placement_dict(current)
            current.parent = parent
            current.level = level
            current.effective_to = None
            current.save()
            return before_dict, current
        if current.effective_to is None or current.effective_to > day:
            current.effective_to = day
            current.save()
    placement = models.MemberPlacement.objects.create(
        member=member, parent=parent, level=level, effective_from=day,
        created_by=actor)
    index.placements.setdefault(member.pk, []).append(placement)
    return _placement_dict(before), placement


@transaction.atomic
def add_member(partner, actor, code, name, parent_code, level,
               effective_from, designation='', email='', mobile=''):
    _require_manage(actor, partner)
    code = _clean_code(code)
    name = _clean_name(name)
    level = _clean_level(level)
    day = _clean_day(effective_from, 'The start date')
    index = PlacementIndex(partner)
    if code_key(code) in index.by_key:
        raise TeamError('Member code %s is already on this team.' % code)
    parent = _parent_from_code(index, parent_code)
    problems = _position_problems(index, None, parent, level, day)
    if problems:
        raise TeamError(' '.join(problems))
    member = models.HierarchyMember.objects.create(
        partner=partner, code=code, code_key=code_key(code), name=name,
        designation=_clean_text(designation, 100),
        email=_clean_text(email, 254), mobile=_clean_text(mobile, 20))
    index.members[member.pk] = member
    index.by_key[member.code_key] = member
    _before, placement = _start_placement(
        index, member, parent, level, day, actor)
    models.AuditLog.objects.create(
        actor=actor, action=MEMBER_ADDED, entity_type='HierarchyMember',
        entity_id=str(member.pk), before_values=None,
        after_values={'partner': partner.name, 'code': member.code,
                      'name': member.name,
                      'placement': _placement_dict(placement)})
    return member


@transaction.atomic
def edit_member(member, actor, name=None, designation=None, email=None,
                mobile=None):
    """Change a member's details. The code never changes: it is the key
    policies carry."""
    _require_manage(actor, member.partner)
    before = {'name': member.name, 'designation': member.designation,
              'email': member.email, 'mobile': member.mobile}
    if name is not None:
        member.name = _clean_name(name)
    if designation is not None:
        member.designation = _clean_text(designation, 100)
    if email is not None:
        member.email = _clean_text(email, 254)
    if mobile is not None:
        member.mobile = _clean_text(mobile, 20)
    after = {'name': member.name, 'designation': member.designation,
             'email': member.email, 'mobile': member.mobile}
    if after == before:
        return member
    member.save()
    models.AuditLog.objects.create(
        actor=actor, action=MEMBER_EDITED, entity_type='HierarchyMember',
        entity_id=str(member.pk),
        before_values=dict(before, code=member.code),
        after_values=dict(after, code=member.code))
    return member


@transaction.atomic
def move_member(member, actor, parent_code, level, effective_from):
    """A new parent and / or level from a date. Also how a switched-off
    member comes back."""
    _require_manage(actor, member.partner)
    level = _clean_level(level)
    day = _clean_day(effective_from, 'The start date')
    index = PlacementIndex(member.partner)
    parent = _parent_from_code(index, parent_code)
    latest = index.latest(member.pk)
    if latest is not None and day < latest.effective_from:
        raise TeamError(
            '%s already has a change dated %s. A change cannot start '
            'before it.' % (member.code, latest.effective_from.isoformat()))
    problems = _position_problems(index, member.pk, parent, level, day)
    if problems:
        raise TeamError(' '.join(problems))
    current = index.on(member.pk, day)
    if (current is not None and current.parent_id == (parent.pk if parent
                                                      else None)
            and current.level == level):
        return current                       # nothing changes
    before, placement = _start_placement(
        index, member, parent, level, day, actor)
    models.AuditLog.objects.create(
        actor=actor, action=MEMBER_MOVED, entity_type='HierarchyMember',
        entity_id=str(member.pk),
        before_values={'code': member.code, 'placement': before},
        after_values={'code': member.code,
                      'placement': _placement_dict(placement)})
    return placement


@transaction.atomic
def deactivate_member(member, actor, effective_from):
    """Switch a member off from a date. Refused while anyone still reports
    to them on that date."""
    _require_manage(actor, member.partner)
    day = _clean_day(effective_from, 'The end date')
    index = PlacementIndex(member.partner)
    current = index.latest(member.pk)
    if current is None or (current.effective_to is not None
                           and current.effective_to <= day):
        raise TeamError('%s is not active on %s.'
                        % (member.code, day.isoformat()))
    if day <= current.effective_from:
        raise TeamError(
            'The end date must be after %s, when the current placement '
            'started.' % current.effective_from.isoformat())
    children = index.children_on(member.pk, day)
    if children:
        raise TeamError(
            '%d member(s) still report to %s on %s (%s). Move them first.'
            % (len(children), member.code, day.isoformat(),
               ', '.join(sorted(c.code for c, _p in children)[:5])))
    before = _placement_dict(current)
    current.effective_to = day
    current.save()
    models.AuditLog.objects.create(
        actor=actor, action=MEMBER_DEACTIVATED,
        entity_type='HierarchyMember', entity_id=str(member.pk),
        before_values={'code': member.code, 'placement': before},
        after_values={'code': member.code,
                      'placement': _placement_dict(current)})
    return current


# ---------------------------------------------------------------- reading

def team_rows(partner, day=None):
    """The team as it stands on `day` (today by default), top down."""
    day = day or datetime.date.today()
    index = PlacementIndex(partner)
    logins = set(models.User.objects
                 .filter(member__partner=partner, is_active=True)
                 .values_list('member_id', flat=True))
    rows = []
    for member in index.members.values():
        place = index.on(member.pk, day)
        latest = index.latest(member.pk)
        rows.append({
            'id': member.pk,
            'code': member.code,
            'name': member.name,
            'designation': member.designation,
            'email': member.email,
            'mobile': member.mobile,
            'active': place is not None,
            'level': place.level if place is not None else None,
            'parent_code': (index.members[place.parent_id].code
                            if place is not None and place.parent_id
                            else None),
            'parent_name': (index.members[place.parent_id].name
                            if place is not None and place.parent_id
                            else None),
            'since': (place.effective_from.isoformat()
                      if place is not None else None),
            'ended': (latest.effective_to.isoformat()
                      if place is None and latest is not None
                      and latest.effective_to else None),
            'reports': len(index.children_on(member.pk, day)),
            'has_login': member.pk in logins,
        })
    rows.sort(key=lambda r: (not r['active'],
                             r['level'] if r['level'] is not None else 999,
                             r['code'].upper()))
    return rows


def member_history(member):
    return [_placement_dict(p) for p in
            member.placements.select_related('parent')
            .order_by('effective_from', 'pk')]


# ---------------------------------------------------------------- upload

HEADER_ALIASES = {
    'code': ('code', 'member code', 'posp code', 'employee code', 'emp code',
             'member id', 'user code', 'agent code'),
    'name': ('name', 'member name', 'posp name', 'employee name',
             'agent name'),
    'parent_code': ('parent code', 'parent', 'reports to', 'reporting to',
                    'parent member code', 'manager code', 'upline code',
                    'upline', 'reporting code'),
    'level': ('level', 'hierarchy level', 'level no'),
    'designation': ('designation', 'role', 'type'),
    'email': ('email', 'email id', 'e-mail', 'mail'),
    'mobile': ('mobile', 'mobile no', 'phone', 'contact', 'contact no'),
}
TEMPLATE_HEADERS = ('Code', 'Name', 'Parent Code', 'Level', 'Designation',
                    'Email', 'Mobile')


def _header_key(value):
    return ' '.join(str(value if value is not None else '')
                    .replace('_', ' ').replace('.', ' ').split()).lower()


def _level_from_cell(value):
    """(level or None, problem or None). Blank = work it out from the
    parent. 'L3' and 'Level 3' read as 3."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, None
    if isinstance(value, bool):
        return None, 'The level is not a number.'
    if isinstance(value, float):
        if value != int(value):
            return None, 'The level is not a whole number.'
        value = int(value)
    if isinstance(value, int):
        number = value
    else:
        text = str(value).strip().lower()
        for prefix in ('level', 'l'):
            if text.startswith(prefix):
                text = text[len(prefix):].strip(' -:')
                break
        if not text.isdigit():
            return None, 'The level %r is not a number.' % str(value).strip()
        number = int(text)
    if number < 1 or number > MAX_LEVEL:
        return None, 'The level must be between 1 and %d.' % MAX_LEVEL
    return number, None


def parse_team_workbook(fileobj):
    """Read the team Excel: the first sheet, the first row within the top
    ten that names a code and a name column. Returns {'sheet', 'columns',
    'rows'}; each row is the cells as read, nothing judged yet."""
    import openpyxl
    try:
        book = openpyxl.load_workbook(fileobj, read_only=True, data_only=True)
    except Exception:
        raise TeamError('This file does not open as an Excel workbook '
                        '(.xlsx).')
    try:
        sheet = book.worksheets[0]
        header_at = None
        columns = {}
        buffered = []
        for row_no, cells in enumerate(sheet.iter_rows(values_only=True),
                                       start=1):
            buffered.append((row_no, cells))
            if header_at is None and row_no <= 10:
                found = {}
                for pos, cell in enumerate(cells):
                    key = _header_key(cell)
                    for field, names in HEADER_ALIASES.items():
                        if key in names and field not in found:
                            found[field] = pos
                if 'code' in found and 'name' in found:
                    header_at = row_no
                    columns = found
            if len(buffered) > MAX_UPLOAD_ROWS + 11:
                raise TeamError('The sheet has more than %d rows.'
                                % MAX_UPLOAD_ROWS)
        title = sheet.title
    finally:
        book.close()
    if header_at is None:
        raise TeamError(
            'No header row found. The sheet needs a "Code" and a "Name" '
            'column in its first ten rows, and a "Parent Code" column.')
    if 'parent_code' not in columns:
        raise TeamError('The sheet has no "Parent Code" column.')
    rows = []
    for row_no, cells in buffered:
        if row_no <= header_at:
            continue

        def cell(field):
            pos = columns.get(field)
            return cells[pos] if pos is not None and pos < len(cells) else None
        if all(c is None or (isinstance(c, str) and not c.strip())
               for c in cells):
            continue
        rows.append({'row_no': row_no, 'code': cell('code'),
                     'name': cell('name'), 'parent_code': cell('parent_code'),
                     'level': cell('level'),
                     'designation': cell('designation'),
                     'email': cell('email'), 'mobile': cell('mobile')})
    return {'sheet': title, 'columns': sorted(columns), 'rows': rows}


def check_upload(partner, rows, effective_from):
    """Judge an upload against the team as it stands. Nothing is saved.
    Returns {'ok', 'rows', 'counts', 'not_in_file', 'effective_from'}.
    A member already on the team and missing from the file is left as it
    is - never switched off by an upload."""
    day = _clean_day(effective_from, 'The start date')
    index = PlacementIndex(partner)
    out = []
    target = {}                # code_key -> row dict (first sighting)
    for raw in rows:
        row = {'row_no': raw.get('row_no'), 'errors': [], 'action': ''}
        key = code_key(raw.get('code'))
        row['code'] = (_clean_text(raw.get('code'), 60)
                       if not isinstance(raw.get('code'), float)
                       else code_key(raw.get('code')))
        row['name'] = _clean_text(raw.get('name'), 200)
        row['parent_code'] = (code_key(raw.get('parent_code')) or None)
        row['designation'] = _clean_text(raw.get('designation'), 100)
        row['email'] = _clean_text(raw.get('email'), 254)
        row['mobile'] = (code_key(raw.get('mobile'))[:20]
                         if raw.get('mobile') is not None else '')
        row['key'] = key
        level, problem = _level_from_cell(raw.get('level'))
        row['level'] = level
        if problem:
            row['errors'].append(problem)
        if not key:
            row['errors'].append('No member code.')
        elif len(key) > 60:
            row['errors'].append('The code is longer than 60 characters.')
        if not row['name']:
            row['errors'].append('No name.')
        if key and row['parent_code'] == key:
            row['errors'].append('The member reports to themself.')
        if key:
            if key in target:
                row['errors'].append(
                    'Code %s is also on row %s.'
                    % (row['code'], target[key]['row_no']))
            else:
                target[key] = row
        out.append(row)

    def parent_level(key, trail):
        """The level the member `key` will sit at on `day`, or None."""
        if key in target:
            return resolve_level(target[key], trail)
        member = index.by_key.get(key)
        if member is None:
            return None
        place = index.on(member.pk, day)
        return place.level if place is not None else None

    def resolve_level(row, trail):
        if row.get('_level_done'):
            return row['level']
        if row['key'] in trail:
            row['errors'].append('The reporting line loops: %s.'
                                 % ' > '.join(trail + (row['key'],)))
            row['_level_done'] = True
            row['_loop'] = True
            return None
        parent_key = row['parent_code']
        if parent_key is None:
            if row['level'] is None:
                row['level'] = 1
            row['_level_done'] = True
            return row['level']
        if parent_key not in target and parent_key not in index.by_key:
            row['errors'].append(
                'Parent code %s is not in this file and not on the team.'
                % parent_key)
            row['_level_done'] = True
            return row['level']
        above = parent_level(parent_key, trail + (row['key'],))
        row['_level_done'] = True
        if above is None:
            if parent_key not in target:
                row['errors'].append('Parent %s is not active on %s.'
                                     % (parent_key, day.isoformat()))
            elif not target[parent_key].get('_loop'):
                row['errors'].append(
                    'Parent %s has a problem of its own.' % parent_key)
            return row['level']
        if row['level'] is None:
            row['level'] = above + 1
            if row['level'] > MAX_LEVEL:
                row['errors'].append('The level works out above %d.'
                                     % MAX_LEVEL)
        elif row['level'] <= above:
            row['errors'].append(
                'Level %d is not below the parent %s (level %d).'
                % (row['level'], parent_key, above))
        return row['level']

    for row in out:
        if row['key'] and target.get(row['key']) is row:
            resolve_level(row, ())

    # a member already on the team: is it a change, and may it start then?
    for row in out:
        key = row['key']
        if not key or target.get(key) is not row:
            continue
        member = index.by_key.get(key)
        if member is None:
            row['action'] = 'NEW'
            continue
        latest = index.latest(member.pk)
        place = index.on(member.pk, day)
        current_parent = (index.members[place.parent_id].code_key
                          if place is not None and place.parent_id else None)
        same_place = (place is not None and row['level'] == place.level
                      and current_parent == row['parent_code'])
        details_same = (member.name == row['name']
                        and (not row['designation']
                             or member.designation == row['designation'])
                        and (not row['email'] or member.email == row['email'])
                        and (not row['mobile']
                             or member.mobile == row['mobile']))
        if latest is not None and day < latest.effective_from:
            row['errors'].append(
                'Already has a change dated %s; this one cannot start '
                'before it.' % latest.effective_from.isoformat())
            continue
        if same_place:
            row['action'] = 'SAME' if details_same else 'DETAILS'
            continue
        row['action'] = 'MOVED' if place is not None else 'BACK'
        row['was'] = _placement_dict(place)
        if row['level'] is not None:
            for child, child_place in index.children_on(member.pk, day):
                if child.code_key in target:
                    continue           # the file places that child itself
                if child_place.level <= row['level']:
                    row['errors'].append(
                        '%s (not in this file) reports here at level %d: '
                        'a child must sit at a higher number.'
                        % (child.code, child_place.level))

    counts = {'NEW': 0, 'MOVED': 0, 'BACK': 0, 'DETAILS': 0, 'SAME': 0,
              'ERROR': 0}
    for row in out:
        row.pop('_level_done', None)
        row.pop('_loop', None)
        if row['errors']:
            counts['ERROR'] += 1
        elif row['action']:
            counts[row['action']] += 1
    not_in_file = sum(1 for m in index.members.values()
                      if m.code_key not in target
                      and index.on(m.pk, day) is not None)
    return {'ok': counts['ERROR'] == 0 and bool(out), 'rows': out,
            'counts': counts, 'not_in_file': not_in_file,
            'effective_from': day.isoformat()}


@transaction.atomic
def apply_upload(partner, actor, rows, effective_from, file_name=''):
    """Save an upload. Re-checked here; one bad row saves nothing."""
    _require_manage(actor, partner)
    day = _clean_day(effective_from, 'The start date')
    # lock the partner's setup row so two uploads cannot interleave
    models.Partner.objects.select_for_update().filter(pk=partner.pk).first()
    result = check_upload(partner, rows, day)
    if not result['rows']:
        raise TeamError('The file has no member rows.')
    if not result['ok']:
        raise TeamError(
            '%d row(s) have problems. Nothing was saved.'
            % result['counts']['ERROR'])
    index = PlacementIndex(partner)
    ordered = sorted(result['rows'], key=lambda r: (r['level'], r['row_no']))
    moved_audit = []
    for row in ordered:
        action = row['action']
        if action == 'SAME':
            continue
        member = index.by_key.get(row['key'])
        if member is None:
            member = models.HierarchyMember.objects.create(
                partner=partner, code=row['code'], code_key=row['key'],
                name=row['name'], designation=row['designation'],
                email=row['email'], mobile=row['mobile'])
            index.members[member.pk] = member
            index.by_key[member.code_key] = member
        else:
            changed = False
            for field in ('name', 'designation', 'email', 'mobile'):
                value = row[field]
                if value and getattr(member, field) != value:
                    setattr(member, field, value)
                    changed = True
            if changed:
                member.save()
        if action in ('NEW', 'MOVED', 'BACK'):
            parent = (index.by_key[row['parent_code']]
                      if row['parent_code'] else None)
            before, placement = _start_placement(
                index, member, parent, row['level'], day, actor)
            if action != 'NEW':
                moved_audit.append(models.AuditLog(
                    actor=actor, action=MEMBER_MOVED,
                    entity_type='HierarchyMember', entity_id=str(member.pk),
                    before_values={'code': member.code, 'placement': before},
                    after_values={'code': member.code, 'by': 'upload',
                                  'placement': _placement_dict(placement)}))
    for entry in moved_audit:
        entry.save()
    models.AuditLog.objects.create(
        actor=actor, action=TEAM_UPLOADED, entity_type='Partner',
        entity_id=str(partner.pk), before_values=None,
        after_values={'partner': partner.name,
                      'file': _clean_text(file_name, 200),
                      'effective_from': day.isoformat(),
                      'counts': result['counts'],
                      'not_in_file': result['not_in_file']})
    return result


def template_workbook_bytes():
    """An EMPTY team sheet with the column names an upload reads (sheet
    one: uploading it unfilled adds nobody), and a second sheet showing two
    filled rows. An upload reads the first sheet only."""
    import io
    import openpyxl
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = 'Team'
    sheet.append(list(TEMPLATE_HEADERS))
    example = book.create_sheet('Example')
    example.append(list(TEMPLATE_HEADERS))
    example.append(['M001', 'First Member', '', 1, 'Sub-broker', '', ''])
    example.append(['M002', 'Second Member', 'M001', 2, 'POSP', '', ''])
    notes = book.create_sheet('How to fill')
    for line in (
            'Fill the first sheet (Team). One row per person.',
            'Code: what the policy file carries for a sale by this person.',
            'Parent Code: who they report to. Empty for the top person.',
            'Level: 1 is the top. Leave empty to have it worked out.',
            'The Example sheet shows two filled rows.'):
        notes.append([line])
    notes.column_dimensions['A'].width = 70
    for letter, width in (('A', 14), ('B', 28), ('C', 14), ('D', 8),
                          ('E', 18), ('F', 28), ('G', 16)):
        sheet.column_dimensions[letter].width = width
        example.column_dimensions[letter].width = width
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
