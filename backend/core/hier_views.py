"""HIER-1: the API of the team split. Three surfaces, one set of services.

  * /api/hierarchy/...    BeyondSure staff (the project default fence). Any
                          internal role reads; each write is gated by its
                          service (Operations / Admin; Admin approves).
  * /api/portal/team/...  the partner's own login, for its own team only -
                          the partner is the login's, never a parameter.
  * /api/member/...       a team member's own login: their lines and the
                          lines below them, nothing else.

The views hold no rule. Every refusal comes from the service as words.
"""
import datetime

from django.http import HttpResponse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core import (hier_reports, hier_rules, hier_split, hier_team, models,
                  permissions as core_permissions)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def _month(value):
    """'2026-07' or '2026-07-01' -> the first of that month, else None."""
    text = str(value or '').strip()
    try:
        parts = text.split('-')
        return datetime.date(int(parts[0]), int(parts[1]), 1)
    except (ValueError, IndexError):
        return None


def _day(value):
    try:
        return datetime.date.fromisoformat(str(value or '').strip())
    except ValueError:
        return None


def _answer(fn, created=False):
    """Run a service call; turn its refusals into the matching response."""
    try:
        body = fn()
    except PermissionError as exc:
        return Response({'detail': str(exc)},
                        status=status.HTTP_403_FORBIDDEN)
    except KeyError:
        return Response({'detail': 'Not found.'},
                        status=status.HTTP_404_NOT_FOUND)
    except ValueError as exc:
        return Response({'detail': str(exc)},
                        status=status.HTTP_400_BAD_REQUEST)
    return Response(body, status=(status.HTTP_201_CREATED if created
                                  else status.HTTP_200_OK))


def _xlsx(data, filename):
    resp = HttpResponse(data, content_type=hier_reports.XLSX)
    resp['Content-Disposition'] = 'attachment; filename="%s"' % filename
    return resp


def _int_or_none(value):
    if value in (None, ''):
        return None
    if isinstance(value, bool):
        raise ValueError('Not a whole number.')
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError('Not a whole number.')


# ---------------------------------------------------------------- scopes

class StaffScope(APIView):
    """Internal surface (the project default). The partner is named in the
    URL."""

    def partner_of(self, request, partner_id=None, **_kw):
        partner = models.Partner.objects.filter(pk=partner_id).first()
        if partner is None:
            raise KeyError(partner_id)
        return partner


class PortalScope(APIView):
    """The partner's own login. The partner is the login's."""
    permission_classes = [core_permissions.PortalSurface]

    def partner_of(self, request, **_kw):
        return request.user.partner


def _flags(user, partner):
    return {
        'can_manage': hier_team.may_manage(user, partner),
        'can_admin': hier_team.can_admin(user),
        'can_approve': hier_rules.can_approve(user),
        'can_run': hier_split.can_run(user),
    }


def _overview(user, partner):
    setup = hier_team.get_setup(partner)
    team = hier_team.team_rows(partner)
    rules = hier_rules.list_rules(partner)
    return {
        'partner': {'id': partner.pk, 'name': partner.name,
                    'partner_code': partner.partner_code},
        'setup': hier_team._setup_dict(setup),
        'models': [{'value': v, 'label': l}
                   for v, l in models.SplitModel.choices],
        'unfilled_choices': [{'value': v, 'label': l}
                             for v, l in models.SplitUnfilledTo.choices],
        'products': [{'value': v, 'label': l}
                     for v, l in models.ProductLine.choices],
        'insurers': [{'id': i.pk, 'name': i.canonical_name} for i in
                     models.Insurer.objects.order_by('canonical_name')],
        'team_count': sum(1 for r in team if r['active']),
        'team_levels': sorted({r['level'] for r in team if r['active']}),
        'rules_waiting': sum(1 for r in rules
                             if r['status'] == models.SplitRuleStatus.SUBMITTED),
        'rules_approved': sum(1 for r in rules
                              if r['status'] == models.SplitRuleStatus.APPROVED),
        'starting_lines': hier_rules.starting_lines(partner),
        'cycles': hier_split.cycles_for(partner),
        'max_level': hier_team.MAX_LEVEL,
        'flags': _flags(user, partner),
    }


# ---------------------------------------------------------------- staff only

class HierarchyIndexView(StaffScope):
    """GET -> every partner with a split model, plus the partners that
    could be given one; the rules waiting for approval."""

    def get(self, request):
        setups = {s.partner_id: s for s in
                  models.HierarchySetup.objects.select_related('partner')}
        members = {}
        for pid in (models.HierarchyMember.objects
                    .values_list('partner_id', flat=True)):
            members[pid] = members.get(pid, 0) + 1
        waiting = {}
        approved = {}
        for pid, st in models.SplitRule.objects.values_list('partner_id',
                                                            'status'):
            if st == models.SplitRuleStatus.SUBMITTED:
                waiting[pid] = waiting.get(pid, 0) + 1
            elif st == models.SplitRuleStatus.APPROVED:
                approved[pid] = approved.get(pid, 0) + 1
        rows = []
        for pid, setup in setups.items():
            rows.append({
                'partner_id': pid, 'partner': setup.partner.name,
                'partner_code': setup.partner.partner_code,
                'split_model': setup.split_model,
                'split_model_label':
                    models.SplitModel(setup.split_model).label,
                'is_active': setup.is_active,
                'members': members.get(pid, 0),
                'rules_approved': approved.get(pid, 0),
                'rules_waiting': waiting.get(pid, 0),
            })
        rows.sort(key=lambda r: r['partner'].upper())
        others = [{'id': p.pk, 'name': p.name, 'partner_code': p.partner_code}
                  for p in models.Partner.objects
                  .exclude(pk__in=list(setups)).order_by('name')]
        return Response({
            'partners': rows, 'other_partners': others,
            'waiting': hier_rules.waiting_for_approval(),
            'models': [{'value': v, 'label': l}
                       for v, l in models.SplitModel.choices],
            'default_partner_share_pct':
                str(hier_team.DEFAULT_PARTNER_SHARE_PCT),
            'flags': {'can_admin': hier_team.can_admin(request.user),
                      'can_edit': hier_team.can_edit(request.user),
                      'can_approve': hier_rules.can_approve(request.user)},
        })


class HierarchyModelView(StaffScope):
    """POST {split_model, default_partner_share_pct?, is_active?} -> assign
    the partner's model. Admin only."""

    def post(self, request, partner_id):
        def act():
            partner = self.partner_of(request, partner_id)
            hier_team.set_model(
                partner, request.data.get('split_model'), request.user,
                default_partner_share_pct=request.data.get(
                    'default_partner_share_pct'),
                is_active=request.data.get('is_active', True))
            return _overview(request.user, partner)
        return _answer(act)


class HierarchyRunView(StaffScope):
    """POST {cycle, reread_team?} -> work out the cycle's splits."""

    def post(self, request, partner_id):
        def act():
            partner = self.partner_of(request, partner_id)
            cycle = _month(request.data.get('cycle'))
            if cycle is None:
                raise ValueError('Pass the cycle as YYYY-MM.')
            counts = hier_split.run(
                partner, cycle, request.user,
                reread_team=request.data.get('reread_team', False))
            return {'counts': counts,
                    'summary': hier_split.cycle_summary(partner, cycle)}
        return _answer(act)


class HierarchyLoginsView(StaffScope):
    """GET -> each member and their login. POST {action: make |
    new_password | switch, ...}. Admin only. A password is in the response
    of the call that made it and nowhere else."""

    def get(self, request, partner_id):
        return _answer(lambda: {
            'rows': hier_reports.login_rows(
                self.partner_of(request, partner_id)),
            'can_admin': hier_team.can_admin(request.user)})

    def post(self, request, partner_id):
        def act():
            partner = self.partner_of(request, partner_id)
            d = request.data
            action = d.get('action') or 'make'
            if action == 'make':
                result = hier_reports.make_logins(
                    partner, request.user, d.get('member_ids'))
            elif action == 'new_password':
                result = {'made': [hier_reports.new_password(
                    partner, request.user,
                    _int_or_none(d.get('member_id')))], 'skipped': []}
            elif action == 'switch':
                hier_reports.set_login_active(
                    partner, request.user, _int_or_none(d.get('member_id')),
                    d.get('is_active'))
                result = {'made': [], 'skipped': []}
            else:
                raise ValueError(
                    'action must be make, new_password or switch.')
            result['rows'] = hier_reports.login_rows(partner)
            return result
        return _answer(act)


class HierarchyRuleDecideView(StaffScope):
    """POST {approve, note?} -> approve or reject a submitted rule."""

    def post(self, request, rule_id):
        def act():
            rule = hier_rules.decide(
                rule_id, request.user, request.data.get('approve'),
                request.data.get('note') or '')
            return hier_rules.rule_dict(rule)
        return _answer(act)


class HierarchyTemplateView(StaffScope):
    """GET -> the empty team sheet an upload reads."""

    def get(self, request):
        return _xlsx(hier_team.template_workbook_bytes(),
                     'team-list-template.xlsx')


class PortalTemplateView(PortalScope):
    def get(self, request):
        return _xlsx(hier_team.template_workbook_bytes(),
                     'team-list-template.xlsx')


# ---------------------------------------------------------------- shared

class _Overview(object):
    def get(self, request, **kw):
        return _answer(lambda: _overview(
            request.user, self.partner_of(request, **kw)))


class _Team(object):
    """GET ?on=YYYY-MM-DD -> the team. POST -> add one member."""

    def get(self, request, **kw):
        def act():
            partner = self.partner_of(request, **kw)
            raw = request.query_params.get('on')
            day = _day(raw) if raw else None
            if raw and day is None:
                raise ValueError('Pass ?on=YYYY-MM-DD.')
            return {'rows': hier_team.team_rows(partner, day),
                    'on': (day or datetime.date.today()).isoformat()}
        return _answer(act)

    def post(self, request, **kw):
        def act():
            partner = self.partner_of(request, **kw)
            d = request.data
            hier_team.add_member(
                partner, request.user, d.get('code'), d.get('name'),
                d.get('parent_code'), _int_or_none(d.get('level')),
                d.get('effective_from'), d.get('designation') or '',
                d.get('email') or '', d.get('mobile') or '')
            return {'rows': hier_team.team_rows(partner)}
        return _answer(act, created=True)


class _Member(object):
    """One member: GET history; POST {action: move|deactivate|edit, ...}."""

    def _member(self, request, member_id, **kw):
        partner = self.partner_of(request, **kw)
        member = (models.HierarchyMember.objects.select_related('partner')
                  .filter(pk=member_id, partner=partner).first())
        if member is None:
            raise KeyError(member_id)
        return partner, member

    def get(self, request, member_id, **kw):
        def act():
            _partner, member = self._member(request, member_id, **kw)
            return {'member': {'id': member.pk, 'code': member.code,
                               'name': member.name},
                    'history': hier_team.member_history(member)}
        return _answer(act)

    def post(self, request, member_id, **kw):
        def act():
            partner, member = self._member(request, member_id, **kw)
            d = request.data
            action = d.get('action')
            if action == 'move':
                hier_team.move_member(
                    member, request.user, d.get('parent_code'),
                    _int_or_none(d.get('level')), d.get('effective_from'))
            elif action == 'deactivate':
                hier_team.deactivate_member(member, request.user,
                                            d.get('effective_from'))
            elif action == 'edit':
                hier_team.edit_member(
                    member, request.user, name=d.get('name'),
                    designation=d.get('designation'), email=d.get('email'),
                    mobile=d.get('mobile'))
            else:
                raise ValueError('action must be move, deactivate or edit.')
            return {'rows': hier_team.team_rows(partner)}
        return _answer(act)


class _Upload(object):
    """POST multipart {file, effective_from, apply?} -> check the sheet, and
    save it when apply=1 and every row is clean."""

    def post(self, request, **kw):
        def act():
            partner = self.partner_of(request, **kw)
            if not hier_team.may_manage(request.user, partner):
                raise PermissionError('You may not change this team.')
            upload = request.FILES.get('file')
            if upload is None:
                raise ValueError('Attach the team Excel as "file".')
            if upload.size > MAX_UPLOAD_BYTES:
                raise ValueError('The file is larger than 10 MB.')
            day = _day(request.data.get('effective_from'))
            if day is None:
                raise ValueError('Give the start date as YYYY-MM-DD.')
            parsed = hier_team.parse_team_workbook(upload)
            wants_apply = str(request.data.get('apply') or '') in ('1', 'true')
            if wants_apply:
                result = hier_team.apply_upload(
                    partner, request.user, parsed['rows'], day,
                    getattr(upload, 'name', ''))
                result['applied'] = True
            else:
                result = hier_team.check_upload(partner, parsed['rows'], day)
                result['applied'] = False
            result['sheet'] = parsed['sheet']
            result['columns'] = parsed['columns']
            for row in result['rows']:
                row.pop('key', None)
            return result
        return _answer(act)


class _Rules(object):
    """GET -> the partner's rules. POST -> a new draft."""

    def get(self, request, **kw):
        return _answer(lambda: {'rules': hier_rules.list_rules(
            self.partner_of(request, **kw))})

    def post(self, request, **kw):
        def act():
            partner = self.partner_of(request, **kw)
            d = request.data
            rule = hier_rules.create_draft(
                partner, request.user, d.get('effective_from'),
                d.get('lines'), d.get('unfilled_to'),
                insurer_id=_int_or_none(d.get('insurer_id')),
                product=d.get('product') or '', note=d.get('note') or '')
            return hier_rules.rule_dict(rule)
        return _answer(act, created=True)


class _Rule(object):
    """POST {action: save|submit|discard|copy, ...} on one rule."""

    def _rule(self, request, rule_id):
        rule = (models.SplitRule.objects.select_related('partner')
                .filter(pk=rule_id).first())
        if rule is None:
            raise KeyError(rule_id)
        return rule

    def post(self, request, rule_id, **kw):
        def act():
            rule = self._rule(request, rule_id)
            if not self.rule_in_scope(request, rule):
                raise KeyError(rule_id)
            d = request.data
            action = d.get('action')
            if action == 'save':
                rule = hier_rules.update_draft(
                    rule.pk, request.user,
                    effective_from=d.get('effective_from'),
                    lines=d.get('lines'), unfilled_to=d.get('unfilled_to'),
                    note=d.get('note'))
            elif action == 'submit':
                rule = hier_rules.submit(rule.pk, request.user)
            elif action == 'discard':
                hier_rules.discard(rule.pk, request.user)
                return {'discarded': True}
            elif action == 'copy':
                rule = hier_rules.clone(
                    rule.pk, request.user,
                    effective_from=d.get('effective_from'),
                    insurer_id=_int_or_none(d.get('insurer_id')),
                    product=d.get('product') or None)
            else:
                raise ValueError(
                    'action must be save, submit, discard or copy.')
            return hier_rules.rule_dict(rule)
        return _answer(act)


class _Splits(object):
    """GET ?cycle=YYYY-MM&status= -> the cycle's summary and policy rows."""

    def get(self, request, **kw):
        def act():
            partner = self.partner_of(request, **kw)
            cycle = _month(request.query_params.get('cycle'))
            if cycle is None:
                raise ValueError('Pass ?cycle=YYYY-MM.')
            return {
                'summary': hier_split.cycle_summary(partner, cycle),
                'rows': hier_split.cycle_rows(
                    partner, cycle,
                    request.query_params.get('status') or None),
                'statement': hier_split.partner_statement(partner, cycle),
                'can_run': hier_split.can_run(request.user),
            }
        return _answer(act)


class _History(object):
    def get(self, request, **kw):
        return _answer(lambda: {'rows': hier_reports.history(
            self.partner_of(request, **kw))})


class _Export(object):
    """GET <slug>/?cycle=YYYY-MM -> an Excel: splits | statement | team |
    changes."""

    def get(self, request, slug, **kw):
        try:
            partner = self.partner_of(request, **kw)
        except KeyError:
            return Response({'detail': 'Not found.'},
                            status=status.HTTP_404_NOT_FOUND)
        if slug in ('splits', 'statement'):
            cycle = _month(request.query_params.get('cycle'))
            if cycle is None:
                return Response({'detail': 'Pass ?cycle=YYYY-MM.'},
                                status=status.HTTP_400_BAD_REQUEST)
            build = (hier_reports.splits_workbook if slug == 'splits'
                     else hier_reports.statement_workbook)
            data, name = build(partner, cycle)
        elif slug == 'team':
            data, name = hier_reports.team_workbook(partner)
        elif slug == 'changes':
            data, name = hier_reports.history_workbook(partner)
        else:
            return Response(
                {'detail': 'Unknown download. One of: splits, statement, '
                           'team, changes.'},
                status=status.HTTP_404_NOT_FOUND)
        return _xlsx(data, name)


# ----- staff bindings

class StaffOverviewView(_Overview, StaffScope):
    pass


class StaffTeamView(_Team, StaffScope):
    pass


class StaffMemberView(_Member, StaffScope):
    pass


class StaffUploadView(_Upload, StaffScope):
    pass


class StaffRulesView(_Rules, StaffScope):
    pass


class StaffRuleView(_Rule, StaffScope):
    def rule_in_scope(self, request, rule):
        return True


class StaffSplitsView(_Splits, StaffScope):
    pass


class StaffHistoryView(_History, StaffScope):
    pass


class StaffExportView(_Export, StaffScope):
    pass


# ----- partner-login bindings

class PortalOverviewView(_Overview, PortalScope):
    pass


class PortalTeamView(_Team, PortalScope):
    pass


class PortalMemberView(_Member, PortalScope):
    pass


class PortalUploadView(_Upload, PortalScope):
    pass


class PortalRulesView(_Rules, PortalScope):
    pass


class PortalRuleView(_Rule, PortalScope):
    def rule_in_scope(self, request, rule):
        return rule.partner_id == request.user.partner_id


class PortalSplitsView(_Splits, PortalScope):
    pass


class PortalHistoryView(_History, PortalScope):
    pass


class PortalExportView(_Export, PortalScope):
    pass


# ---------------------------------------------------------------- member

class MemberScope(APIView):
    permission_classes = [core_permissions.MemberSurface]


def _member_cycle(request):
    raw = request.query_params.get('cycle')
    if not raw:
        return None
    cycle = _month(raw)
    if cycle is None:
        raise ValueError('Pass ?cycle=YYYY-MM.')
    return cycle


class MemberOverviewView(MemberScope):
    """GET -> who I am, where I sit, my totals, the people under me."""

    def get(self, request):
        member = request.user.member
        partner = member.partner
        today = datetime.date.today()
        index = hier_team.PlacementIndex(partner)
        place = index.on(member.pk, today)
        below = []
        for mid in index.descendants_on(member.pk, today):
            m = index.members[mid]
            p = index.on(mid, today)
            below.append({'code': m.code, 'name': m.name, 'level': p.level,
                          'parent_code': index.members[p.parent_id].code})
        below.sort(key=lambda r: (r['level'], r['code'].upper()))
        own = hier_split.member_statement(member, scope='own')
        team = hier_split.member_statement(member, scope='team')
        return Response({
            'member': {'code': member.code, 'name': member.name,
                       'designation': member.designation,
                       'level': place.level if place else None,
                       'active': place is not None,
                       'reports_to': (
                           index.members[place.parent_id].name
                           if place is not None and place.parent_id
                           else (partner.name if place is not None
                                 else None))},
            'partner': partner.name,
            'own_totals': own['totals'],
            'team_totals': team['totals'],
            'cycles': hier_split.member_cycles(member),
            'team': below,
        })


class MemberStatementView(MemberScope):
    """GET ?cycle=YYYY-MM&scope=own|team -> my lines, or my team's."""

    def get(self, request):
        return _answer(lambda: hier_split.member_statement(
            request.user.member, cycle=_member_cycle(request),
            scope=request.query_params.get('scope') or 'own'))


class MemberExportView(MemberScope):
    """GET ?cycle=YYYY-MM&scope=own|team -> the same lines as an Excel."""

    def get(self, request):
        try:
            data, name = hier_reports.member_statement_workbook(
                request.user.member, cycle=_member_cycle(request),
                scope=request.query_params.get('scope') or 'own')
        except ValueError as exc:
            return Response({'detail': str(exc)},
                            status=status.HTTP_400_BAD_REQUEST)
        return _xlsx(data, name)
